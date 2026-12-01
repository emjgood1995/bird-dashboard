#!/usr/bin/env python3
"""Upload BirdNET-Pi detection clips to Cloudflare R2, with automatic clean-up.

Runs on the Pi (nightly via cron, after upload_birds_db_to_r2.sh). Uses only
the Python standard library plus curl (>= 7.75, for --aws-sigv4), so nothing
extra needs installing.

BirdNET-Pi saves a clip for nearly every detection (thousands a day in spring),
so not everything is kept. A clip is kept in R2 if it is:
  - one of the PER_DAY most confident clips of its species on its day, within
    the last KEEP_DAYS days, or
  - one of the LOW_PER_DAY least confident clips of its species on its day,
    within the last LOW_DAYS days (for reviewing doubtful identifications), or
  - one of the BEST_PER_SPECIES most confident clips of its species ever, or
  - any clip of a rarer species (fewer than RARE_DETECTIONS detections).

Each run it:
  1. Uploads new MP3 clips that qualify (spectrogram PNGs are skipped).
     Key: clips/<YYYY-MM-DD>/<safe file name>.
  2. Deletes clips in R2 that no longer qualify (e.g. aged out, or beaten by a
     more confident clip of the same species on the same day).
  3. Uploads clips/manifest.json listing every clip in R2, which the dashboard
     reads to know which detections can be played.
  4. Adds to a random calibration sample (calib/), kept separately and never
     cleaned up: from yesterday's clips (which the Pi still holds in full at
     this time of night, so every detection has the same chance), up to
     CALIB_PER_DAY random clips per species per confidence band, until each
     band has CALIB_PER_BAND. These are for working out how often each
     species' detections are right (after Singer et al. 2024), so they must
     be a random sample, not the best or worst clips.

It remembers what it has uploaded in ~/.config/birdmic/clips_manifest.json, so
each night it only sends new clips. Credentials come from the same r2.env file
as the database upload (see upload_db_to_r2.sh).

Usage:
  python3 upload_clips_to_r2.py            # normal run
  python3 upload_clips_to_r2.py --dry-run  # show what would happen, change nothing
"""

import argparse
import concurrent.futures
import datetime as dt
import fcntl
import json
import os
import pathlib
import random
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse

HOME = pathlib.Path.home()
ENV_FILE = pathlib.Path(os.environ.get("R2_ENV_FILE", HOME / ".config/birdmic/r2.env"))
STATE_FILE = pathlib.Path(os.environ.get("CLIPS_STATE_FILE", HOME / ".config/birdmic/clips_manifest.json"))
CLIPS_DIR = pathlib.Path(os.environ.get("CLIPS_DIR", HOME / "BirdSongs/Extracted/By_Date"))
DB_PATH = pathlib.Path(os.environ.get("BIRDS_DB", HOME / "BirdNET-Pi/scripts/birds.db"))
PREFIX = os.environ.get("CLIPS_PREFIX", "clips").strip("/")

KEEP_DAYS = int(os.environ.get("CLIPS_KEEP_DAYS", 183))      # ~6 months
BEST_PER_SPECIES = int(os.environ.get("CLIPS_BEST_PER_SPECIES", 3))
PER_DAY = int(os.environ.get("CLIPS_PER_DAY", 5))
LOW_PER_DAY = int(os.environ.get("CLIPS_LOW_PER_DAY", 2))
LOW_DAYS = int(os.environ.get("CLIPS_LOW_DAYS", 30))
RARE_DETECTIONS = int(os.environ.get("CLIPS_RARE_DETECTIONS", 200))
WORKERS = int(os.environ.get("CLIPS_WORKERS", 6))

# Random calibration sample (step 4)
CALIB_PREFIX = os.environ.get("CALIB_PREFIX", "calib").strip("/")
CALIB_STATE_FILE = pathlib.Path(os.environ.get("CALIB_STATE_FILE", HOME / ".config/birdmic/calib_manifest.json"))
CALIB_PER_BAND = int(os.environ.get("CALIB_PER_BAND", 25))
CALIB_PER_DAY = int(os.environ.get("CALIB_PER_DAY", 2))
# Confidence bands, in BirdNET percent; BirdNET-Pi only saves detections >= 70.
CALIB_BANDS = [(70, 75), (75, 80), (80, 85), (85, 90), (90, 95), (95, 101)]
CALIB_BAND_LABELS = ["0.70-0.75", "0.75-0.80", "0.80-0.85", "0.85-0.90", "0.90-0.95", "0.95-1.00"]


def calib_band(conf):
    for i, (low, high) in enumerate(CALIB_BANDS):
        if low <= conf < high:
            return i
    return None

# "European_Robin-90-2026-11-30-birdnet-15:56:28.mp3"
CLIP_RE = re.compile(r"^(?P<species>.+)-(?P<conf>\d+)-(?P<date>\d{4}-\d{2}-\d{2})-birdnet-.+\.mp3$")


def safe_name(file_name):
    """Make a clip file name safe for a URL. Must match safe_clip_name() in app.py."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", file_name)


def log(msg):
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def load_env():
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))
    missing = [k for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
               if not os.environ.get(k)]
    if missing:
        sys.exit(f"ERROR: missing {', '.join(missing)} (expected in {ENV_FILE})")


def r2_request(method, key, upload_file=None, content_type=None):
    """Signed request to R2 via curl. Returns (http_status, response_text)."""
    url = (f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com/"
           f"{os.environ['R2_BUCKET']}/{urllib.parse.quote(key)}")
    with tempfile.NamedTemporaryFile() as out:
        cmd = ["curl", "--silent", "--show-error", "--retry", "3", "--retry-delay", "5",
               "--output", out.name, "--write-out", "%{http_code}",
               "--aws-sigv4", "aws:amz:auto:s3",
               "--user", f"{os.environ['R2_ACCESS_KEY_ID']}:{os.environ['R2_SECRET_ACCESS_KEY']}",
               "-X", method]
        if upload_file:
            cmd += ["--upload-file", str(upload_file)]
        if content_type:
            cmd += ["--header", f"Content-Type: {content_type}"]
        cmd.append(url)
        result = subprocess.run(cmd, capture_output=True, text=True)
        body = pathlib.Path(out.name).read_text(errors="replace")
    status = int(result.stdout.strip() or 0)
    return status, body or result.stderr


def species_detection_counts():
    """Detections per species (keyed like clip file names), from the BirdNET-Pi database."""
    if not DB_PATH.exists():
        log(f"WARNING: database not found at {DB_PATH}; treating no species as rare")
        return {}
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    counts = {}
    for (file_name,) in con.execute("SELECT File_Name FROM detections"):
        m = CLIP_RE.match(file_name or "")
        if m:
            counts[m["species"]] = counts.get(m["species"], 0) + 1
    con.close()
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="show what would happen without changing anything")
    args = parser.parse_args()

    load_env()
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    lock = open(STATE_FILE.with_suffix(".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Another clip upload is already running.")

    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    today = dt.date.today()
    cutoff = today - dt.timedelta(days=KEEP_DAYS)

    def save_state():
        if not args.dry_run:
            tmp = STATE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(state))
            tmp.replace(STATE_FILE)

    # ── 1. Find clips on the Pi that aren't in R2 yet ──
    candidates = {}
    if CLIPS_DIR.exists():
        for day_dir in sorted(p for p in CLIPS_DIR.iterdir() if p.is_dir()):
            try:
                dt.date.fromisoformat(day_dir.name)
            except ValueError:
                continue
            for mp3 in day_dir.rglob("*.mp3"):
                m = CLIP_RE.match(mp3.name)
                if not m:
                    continue
                key = f"{PREFIX}/{m['date']}/{safe_name(mp3.name)}"
                if key not in state:
                    candidates[key] = (mp3, [m["date"], m["species"], int(m["conf"]), mp3.stat().st_size])
    else:
        log(f"WARNING: clips folder not found: {CLIPS_DIR}")

    # ── 2. Decide which clips to keep, across R2 and the new candidates ──
    records = {k: v for k, v in state.items()}
    records.update({k: info for k, (_, info) in candidates.items()})
    counts = species_detection_counts()
    by_species, by_day = {}, {}
    for key, (date, species, conf, size) in records.items():
        by_species.setdefault(species, []).append((conf, date, key))
        by_day.setdefault((date, species), []).append((conf, key))
    keep = set()
    for species, clips in by_species.items():
        if counts.get(species, 0) < RARE_DETECTIONS:
            keep.update(k for _, _, k in clips)                        # rarer species: everything
        else:
            keep.update(k for _, _, k in sorted(clips, reverse=True)[:BEST_PER_SPECIES])  # best ever
    low_cutoff = today - dt.timedelta(days=LOW_DAYS)
    for (date, species), clips in by_day.items():
        day = dt.date.fromisoformat(date)
        if day >= cutoff:
            keep.update(k for _, k in sorted(clips, reverse=True)[:PER_DAY])  # best few each day
        if day >= low_cutoff:
            keep.update(k for _, k in sorted(clips)[:LOW_PER_DAY])  # least confident, for review

    to_upload = [(k, path, info) for k, (path, info) in candidates.items() if k in keep]
    to_delete = [k for k in state if k not in keep]
    log(f"{len(candidates)} new clips on the Pi; {len(to_upload)} qualify for upload "
        f"({len(state)} already in R2, {len(to_delete)} to remove)")

    uploaded = failed = removed = 0

    def upload(item):
        key, path, info = item
        status, body = r2_request("PUT", key, upload_file=path, content_type="audio/mpeg")
        return item, status, body

    if to_upload and not args.dry_run:
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for n, ((key, path, info), status, body) in enumerate(pool.map(upload, to_upload), 1):
                if status == 200:
                    state[key] = info
                    uploaded += 1
                else:
                    failed += 1
                    if failed <= 5:
                        log(f"Upload failed ({status}) for {path.name}: {body[:200]}")
                if n % 500 == 0:
                    save_state()
                    log(f"  {n}/{len(to_upload)} uploaded")
        save_state()

    if to_delete and not args.dry_run:
        def delete(key):
            return key, r2_request("DELETE", key)[0]
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for key, status in pool.map(delete, to_delete):
                if status in (200, 204, 404):
                    state.pop(key, None)
                    removed += 1
        save_state()

    # ── 3. Publish the manifest the dashboard reads ──
    total_mb = sum(v[3] for v in state.values()) / 1e6
    if not args.dry_run:
        manifest = {"updated": dt.datetime.now().isoformat(timespec="seconds"),
                    "clips": sorted(state)}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(manifest, f)
        status, body = r2_request("PUT", f"{PREFIX}/manifest.json", upload_file=f.name,
                                  content_type="application/json")
        os.unlink(f.name)
        if status != 200:
            sys.exit(f"ERROR: manifest upload failed ({status}): {body[:300]}")

    log(f"{'[dry run] ' if args.dry_run else ''}Uploaded {uploaded}, failed {failed}, removed {removed}. "
        f"R2 now holds {len(state)} clips, {total_mb:,.0f} MB.")

    # ── 4. Random calibration sample ──
    calib_failed = sample_for_calibration(today, args.dry_run)
    if failed or calib_failed:
        sys.exit(1)


def sample_for_calibration(today, dry_run):
    """Add yesterday's random picks to the calibration sample. Returns the number of failed uploads."""
    calib = json.loads(CALIB_STATE_FILE.read_text()) if CALIB_STATE_FILE.exists() else {}
    sample_day = (today - dt.timedelta(days=1)).isoformat()
    day_dir = CLIPS_DIR / sample_day
    pool = {}
    if day_dir.exists():
        for mp3 in day_dir.rglob("*.mp3"):
            m = CLIP_RE.match(mp3.name)
            if not m or m["date"] != sample_day:
                continue
            band = calib_band(int(m["conf"]))
            if band is None:
                continue
            key = f"{CALIB_PREFIX}/{m['date']}/{safe_name(mp3.name)}"
            if key not in calib:
                pool.setdefault((m["species"], band), []).append((key, mp3, int(m["conf"])))
    else:
        log(f"Calibration: no clips folder for {sample_day} (was last night's run missed?)")

    totals, taken_that_day = {}, {}
    for date, species, conf, band, size in calib.values():
        totals[(species, band)] = totals.get((species, band), 0) + 1
        if date == sample_day:
            taken_that_day[(species, band)] = taken_that_day.get((species, band), 0) + 1

    rng = random.SystemRandom()
    picks = []
    for (species, band), clips in pool.items():
        room = min(CALIB_PER_DAY - taken_that_day.get((species, band), 0),
                   CALIB_PER_BAND - totals.get((species, band), 0))
        if room > 0:
            picks += [(species, band, c) for c in rng.sample(clips, min(room, len(clips)))]

    uploaded = failed = 0
    if picks and not dry_run:
        def upload(pick):
            species, band, (key, path, conf) = pick
            return pick, r2_request("PUT", key, upload_file=path, content_type="audio/mpeg")[0]
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool_ex:
            for (species, band, (key, path, conf)), status in pool_ex.map(upload, picks):
                if status == 200:
                    calib[key] = [sample_day, species, conf, band, path.stat().st_size]
                    uploaded += 1
                else:
                    failed += 1
        tmp = CALIB_STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(calib))
        tmp.replace(CALIB_STATE_FILE)
        manifest = {
            "updated": dt.datetime.now().isoformat(timespec="seconds"),
            "bands": CALIB_BAND_LABELS,
            "target_per_band": CALIB_PER_BAND,
            "clips": {k: v[:4] for k, v in sorted(calib.items())},  # key -> [date, species, conf, band]
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(manifest, f)
        status, body = r2_request("PUT", f"{CALIB_PREFIX}/manifest.json", upload_file=f.name,
                                  content_type="application/json")
        os.unlink(f.name)
        if status != 200:
            log(f"ERROR: calibration manifest upload failed ({status}): {body[:300]}")
            failed += 1

    after = {}
    for date, species, conf, band, size in calib.values():
        after[(species, band)] = after.get((species, band), 0) + 1
    full = sum(1 for n in after.values() if n >= CALIB_PER_BAND)
    mb = sum(v[4] for v in calib.values()) / 1e6
    log(f"{'[dry run] ' if dry_run else ''}Calibration sample from {sample_day}: "
        f"{len(picks) if dry_run else uploaded} new random clips"
        f"{f', {failed} failed' if failed else ''}. Sample now {len(calib)} clips ({mb:,.0f} MB) "
        f"across {len({s for s, _ in after})} species; {full} species-bands complete.")
    return failed


if __name__ == "__main__":
    main()

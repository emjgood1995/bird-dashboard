#!/usr/bin/env python3
"""Upload BirdNET-Pi detection clips to Cloudflare R2, with automatic clean-up.

Runs on the Pi (nightly via cron, after upload_birds_db_to_r2.sh). Uses only
the Python standard library plus curl (>= 7.75, for --aws-sigv4), so nothing
extra needs installing.

What it does each run:
  1. Uploads every MP3 clip from the last KEEP_DAYS days that isn't already in R2
     (spectrogram PNGs are skipped). Key: clips/<YYYY-MM-DD>/<safe file name>.
  2. Deletes clips older than KEEP_DAYS, except it keeps forever:
       - the BEST_PER_SPECIES highest-confidence clips of every species, and
       - every clip of rarer species (fewer than RARE_DETECTIONS detections).
  3. Uploads clips/manifest.json listing every clip in R2, which the dashboard
     reads to know which detections can be played.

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
RARE_DETECTIONS = int(os.environ.get("CLIPS_RARE_DETECTIONS", 200))
WORKERS = int(os.environ.get("CLIPS_WORKERS", 6))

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

    # ── 1. Upload new clips from the retention window ──
    to_upload = []
    if CLIPS_DIR.exists():
        for day_dir in sorted(p for p in CLIPS_DIR.iterdir() if p.is_dir()):
            try:
                day = dt.date.fromisoformat(day_dir.name)
            except ValueError:
                continue
            if day < cutoff:
                continue
            for mp3 in day_dir.rglob("*.mp3"):
                m = CLIP_RE.match(mp3.name)
                if not m:
                    continue
                key = f"{PREFIX}/{m['date']}/{safe_name(mp3.name)}"
                if key not in state:
                    to_upload.append((key, mp3, m))
    else:
        log(f"WARNING: clips folder not found: {CLIPS_DIR}")

    log(f"{len(to_upload)} new clips to upload ({len(state)} already in R2)")
    uploaded = failed = 0

    def upload(item):
        key, path, m = item
        status, body = r2_request("PUT", key, upload_file=path, content_type="audio/mpeg")
        return item, status, body

    if to_upload and not args.dry_run:
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for n, ((key, path, m), status, body) in enumerate(pool.map(upload, to_upload), 1):
                if status == 200:
                    state[key] = [m["date"], m["species"], int(m["conf"]), path.stat().st_size]
                    uploaded += 1
                else:
                    failed += 1
                    if failed <= 5:
                        log(f"Upload failed ({status}) for {path.name}: {body[:200]}")
                if n % 500 == 0:
                    save_state()
                    log(f"  {n}/{len(to_upload)} done")
        save_state()

    # ── 2. Remove clips past the retention window (keeping best + rare) ──
    counts = species_detection_counts()
    by_species = {}
    for key, (date, species, conf, size) in state.items():
        by_species.setdefault(species, []).append((conf, date, key))
    keep_forever = set()
    for species, clips in by_species.items():
        if counts.get(species, 0) < RARE_DETECTIONS:
            keep_forever.update(k for _, _, k in clips)
        else:
            keep_forever.update(k for _, _, k in sorted(clips, reverse=True)[:BEST_PER_SPECIES])
    expired = [k for k, (date, *_rest) in state.items()
               if dt.date.fromisoformat(date) < cutoff and k not in keep_forever]
    log(f"{len(expired)} clips older than {KEEP_DAYS} days to remove "
        f"({len(keep_forever)} kept permanently as best or rare)")
    removed = 0
    if expired and not args.dry_run:
        def delete(key):
            return key, r2_request("DELETE", key)[0]
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for key, status in pool.map(delete, expired):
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
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

# BirdMic / BirdNET-Pi Helper Scripts

These scripts are standalone operational tools for running on the Raspberry Pi.
They are not imported by `app.py`.

## Files

- `scripts/birdmic_sync_to_repo.sh`
  - Detects or accepts the source BirdNET-Pi database path.
  - Calls `scripts/push_birds_db.sh` to update `birds_lfs.db`, commit, and push.

- `scripts/birdmic_cleanup_wavs.sh`
  - Finds old `.wav` files in `BirdSongs` and optionally deletes them.
  - Default mode is dry-run.

- `scripts/install_birdmic_cron.sh`
  - Installs two cron jobs:
    - DB sync/push
    - WAV cleanup

## Quick Start

1. Make sure SSH auth to GitHub works on the Pi:

```bash
ssh -T git@github.com
```

2. Test DB sync manually:

```bash
cd /path/to/bird-dashboard
./scripts/birdmic_sync_to_repo.sh /home/birdnet/BirdNET-Pi/birds.db
```

3. Test WAV cleanup (dry-run first):

```bash
cd /path/to/bird-dashboard
./scripts/birdmic_cleanup_wavs.sh /home/birdnet/BirdNET-Pi/BirdSongs 14
```

4. Install cron jobs:

```bash
cd /path/to/bird-dashboard
./scripts/install_birdmic_cron.sh /home/birdnet/BirdNET-Pi/birds.db
```

## Cron defaults

- DB sync: `15 2 * * *`
- WAV cleanup: `45 2 * * *`
- Cleanup threshold: files older than 14 days

You can override schedules/env vars when running `install_birdmic_cron.sh`.

## Cloudflare R2 storage (replaces the git/LFS database push)

The database is no longer stored in git. The Pi uploads it to a Cloudflare R2
bucket, and the dashboard downloads it from there (checking hourly for changes).

- `scripts/upload_db_to_r2.sh`
  - Snapshots the BirdNET-Pi database, gzips it (~133 MB → ~19 MB) and
    overwrites `birds.db.gz` in the bucket. Only one copy is ever kept.
  - Reads credentials from `~/.config/birdmic/r2.env` (see the script header).

Cron example (replaces the old `birdmic_sync_to_repo.sh` job):

```
30 3 * * * /path/to/bird-dashboard/scripts/upload_db_to_r2.sh >> ~/r2_upload.log 2>&1
```

Streamlit secrets needed by the dashboard (`.streamlit/secrets.toml` locally,
or the app's Secrets settings on Streamlit Community Cloud):

```toml
[r2]
account_id = "..."
access_key_id = "..."
secret_access_key = "..."
bucket = "bird-dashboard"
```

## Detection recordings (clips) in R2

- `scripts/upload_clips_to_r2.py` (Python standard library + curl, nothing to install)
  - Uploads each night's MP3 clips to `clips/<date>/` in the same R2 bucket
    (spectrogram PNGs are skipped), using the same `~/.config/birdmic/r2.env`.
  - BirdNET-Pi saves a clip for nearly every detection (up to ~3,000 a day), so
    only these are kept: the 5 most confident clips per species per day for the
    last 6 months, the 2 least confident clips per species per day for the last
    30 days (for reviewing doubtful identifications), plus the 3 most
    confident clips of every species ever and every clip of species with
    fewer than 200 detections.
  - Writes `clips/manifest.json`, which the dashboard reads to offer playback.
  - Builds a separate random calibration sample in `calib/` (never cleaned up):
    from yesterday's clips, up to 2 random clips per species per confidence band
    (0.70-0.75 ... 0.95-1.00) per day, until each band has 25. Used to measure how
    often each species' detections are right (Singer et al. 2024 method).
  - `--dry-run` shows what it would do. Settings can be changed with env vars
    (`CLIPS_PER_DAY`, `CLIPS_LOW_PER_DAY`, `CLIPS_LOW_DAYS`, `CLIPS_KEEP_DAYS`, `CLIPS_BEST_PER_SPECIES`, `CLIPS_RARE_DETECTIONS`).

Cron example (after the database upload):

```
45 3 * * * birdmic python3 /home/birdmic/BirdNET-Pi/scripts/upload_clips_to_r2.py >> /home/birdmic/BirdSongs/clips_upload.log 2>&1
```

Expected storage: ~90 KB per clip; about 2–3 GB in total once 6 months have built up.

#!/usr/bin/env bash
set -euo pipefail

# Upload the BirdNET-Pi database to Cloudflare R2 (replaces the old git/LFS push).
#
# Takes a consistent snapshot of the live SQLite database, gzips it, and
# overwrites a single object in the bucket. Only one copy is ever stored,
# so storage does not grow with each upload.
#
# Usage:
#   scripts/upload_db_to_r2.sh [SOURCE_DB]
#
# Credentials are read from ~/.config/birdmic/r2.env (chmod 600), containing:
#   R2_ACCOUNT_ID=...
#   R2_ACCESS_KEY_ID=...
#   R2_SECRET_ACCESS_KEY=...
#   R2_BUCKET=...
#   R2_OBJECT_KEY=birds.db.gz        # optional
#
# Requires: curl >= 7.75 (for --aws-sigv4), gzip. Uses sqlite3 if present.

ENV_FILE="${R2_ENV_FILE:-${HOME}/.config/birdmic/r2.env}"
if [[ -f "${ENV_FILE}" ]]; then
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
fi

: "${R2_ACCOUNT_ID:?R2_ACCOUNT_ID not set (see ${ENV_FILE})}"
: "${R2_ACCESS_KEY_ID:?R2_ACCESS_KEY_ID not set}"
: "${R2_SECRET_ACCESS_KEY:?R2_SECRET_ACCESS_KEY not set}"
: "${R2_BUCKET:?R2_BUCKET not set}"
R2_OBJECT_KEY="${R2_OBJECT_KEY:-birds.db.gz}"

SOURCE_DB="${1:-}"
if [[ -z "${SOURCE_DB}" ]]; then
  for p in \
    "${HOME}/BirdNET-Pi/scripts/birds.db" \
    "/home/birdmic/BirdNET-Pi/scripts/birds.db" \
    "/home/birdnet/BirdNET-Pi/scripts/birds.db" \
    "/home/pi/BirdNET-Pi/scripts/birds.db"; do
    if [[ -f "${p}" ]]; then SOURCE_DB="${p}"; break; fi
  done
fi
if [[ -z "${SOURCE_DB}" || ! -f "${SOURCE_DB}" ]]; then
  echo "ERROR: source database not found. Pass its path as the first argument." >&2
  exit 1
fi

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "${WORK_DIR}"' EXIT
SNAPSHOT="${WORK_DIR}/birds.db"

# Snapshot safely while BirdNET-Pi may be writing to the database.
if command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "${SOURCE_DB}" ".backup '${SNAPSHOT}'"
  QUICK_CHECK="$(sqlite3 "${SNAPSHOT}" "PRAGMA quick_check;")"
  if [[ "${QUICK_CHECK}" != "ok" ]]; then
    echo "ERROR: snapshot failed SQLite quick_check: ${QUICK_CHECK}" >&2
    exit 1
  fi
  ROWS="$(sqlite3 "${SNAPSHOT}" "SELECT COUNT(*) FROM detections;" 2>/dev/null || echo unknown)"
else
  cp "${SOURCE_DB}" "${SNAPSHOT}"
fi

gzip -6 "${SNAPSHOT}"
ARCHIVE="${SNAPSHOT}.gz"

URL="https://${R2_ACCOUNT_ID}.r2.cloudflarestorage.com/${R2_BUCKET}/${R2_OBJECT_KEY}"
HTTP_CODE="$(curl --silent --show-error --output "${WORK_DIR}/response.txt" \
  --write-out '%{http_code}' \
  --retry 3 --retry-delay 10 \
  --aws-sigv4 "aws:amz:auto:s3" \
  --user "${R2_ACCESS_KEY_ID}:${R2_SECRET_ACCESS_KEY}" \
  --header "Content-Type: application/gzip" \
  --upload-file "${ARCHIVE}" \
  "${URL}")"

if [[ "${HTTP_CODE}" != "200" ]]; then
  echo "ERROR: upload failed (HTTP ${HTTP_CODE}):" >&2
  cat "${WORK_DIR}/response.txt" >&2
  exit 1
fi

SIZE="$(du -h "${ARCHIVE}" | cut -f1)"
echo "$(date -u +'%Y-%m-%d %H:%M:%S UTC') Uploaded ${SOURCE_DB} (${ROWS:-unknown} rows, ${SIZE} gzipped) to r2://${R2_BUCKET}/${R2_OBJECT_KEY}"

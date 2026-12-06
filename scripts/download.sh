#!/usr/bin/env bash
# Download the NYC TLC taxi-zone lookup CSV and one month of Yellow Taxi trips.
#
# Usage:   scripts/download.sh [YEAR] [MONTH]
# Example: scripts/download.sh 2026 09
# Env:     DATA_DIR  where to store data (default: <repo>/data)
#
# Safe to rerun: files that already exist are skipped, and every download goes
# to a temp file first and is renamed only after it passes checks.

set -euo pipefail

# ---- settings ---------------------------------------------------------------
YEAR="${1:-2026}"       # TLC publishes ~2 months late; 2026-09 was the latest
MONTH="${2:-09}"        # published month when this was written (HTTP 200)
BASE_URL="https://d37ci6vzurychx.cloudfront.net"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="${DATA_DIR:-$REPO_ROOT/data}"

DOWNLOADED=0
SKIPPED=0
TMP_FILE=""             # path of the in-progress download, so the trap can clean it

# ---- helpers ----------------------------------------------------------------
# Same log shape as the Python code will use later:
#   2026-12-06T14:03:12Z | INFO  | download | message
# Goes to stderr so stdout stays free for data.
log() {
  printf '%s | %-5s | download | %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" >&2
}

die() {
  log ERROR "$1"
  exit 1
}

# Runs on ANY exit (success, error, Ctrl-C): remove a half-written temp file.
cleanup() {
  if [[ -n "$TMP_FILE" ]]; then
    rm -f "$TMP_FILE"
  fi
}
trap cleanup EXIT

# ---- validate arguments -----------------------------------------------------
[[ "$YEAR" =~ ^[0-9]{4}$ ]]    || die "YEAR must be 4 digits, got '$YEAR'"
[[ "$MONTH" =~ ^[0-9]{1,2}$ ]] || die "MONTH must be 1-12, got '$MONTH'"
# 10# forces base 10: bash would otherwise read "09" as an invalid octal number.
MONTH=$((10#$MONTH))
(( MONTH >= 1 && MONTH <= 12 )) || die "MONTH must be 1-12, got '$MONTH'"
printf -v MONTH '%02d' "$MONTH"   # zero-pad: 9 -> 09

# ---- download one file ------------------------------------------------------
# download <label> <url> <dest> <kind: parquet|csv>
download() {
  local label=$1 url=$2 dest=$3 kind=$4 code size

  if [[ -s "$dest" ]]; then                     # -s: exists AND is not empty
    log INFO "SKIP $label (already exists: $dest)"
    SKIPPED=$((SKIPPED + 1))
    return 0
  fi

  # Stage the download in data/.tmp: it is on the SAME filesystem as the final
  # location, so the closing mv is an atomic rename (never a slow copy that
  # could be cut short). The destination folder is created only at the very
  # end, so a failed run never leaves an empty year=/month= partition behind.
  mkdir -p "$DATA_DIR/.tmp"
  TMP_FILE="$(mktemp "$DATA_DIR/.tmp/download.XXXXXX")"

  log INFO "GET  $label <- $url"
  # -sS quiet but show errors | -L follow redirects | -w prints the HTTP status
  # --retry 3 retries network failures (not HTTP 4xx) | -o writes body to temp file
  code="$(curl -sS -L --retry 3 --connect-timeout 15 --max-time 900 \
               -o "$TMP_FILE" -w '%{http_code}' "$url")" \
    || die "network error while downloading $label"

  case "$code" in
    200) ;;
    403|404) die "$label is not published yet (HTTP $code): $url" ;;
    *)       die "$label failed with HTTP $code: $url" ;;
  esac

  # Sanity-check the content: a "200" can still be an error page or a cut file.
  case "$kind" in
    parquet)  # valid Parquet starts AND ends with the 4 magic bytes "PAR1"
      [[ "$(head -c 4 "$TMP_FILE")" == "PAR1" && "$(tail -c 4 "$TMP_FILE")" == "PAR1" ]] \
        || die "$label is not a complete Parquet file (missing PAR1 markers)"
      ;;
    csv)
      [[ "$(head -n 1 "$TMP_FILE")" == *LocationID* ]] \
        || die "$label does not look like the zone CSV (no LocationID header)"
      ;;
  esac

  chmod 644 "$TMP_FILE"           # mktemp creates files as 600 (owner only)
  mkdir -p "$(dirname "$dest")"
  mv "$TMP_FILE" "$dest"          # the atomic "publish" step
  TMP_FILE=""                     # nothing left for the trap to delete

  size="$(numfmt --to=iec --suffix=B "$(stat -c %s "$dest")")"
  log INFO "OK   $label ($size) -> $dest"
  DOWNLOADED=$((DOWNLOADED + 1))
}

# ---- main -------------------------------------------------------------------
log INFO "start: year=$YEAR month=$MONTH data_dir=$DATA_DIR"

download "zone lookup" \
  "$BASE_URL/misc/taxi_zone_lookup.csv" \
  "$DATA_DIR/raw/zones/taxi_zone_lookup.csv" \
  csv

download "yellow trips $YEAR-$MONTH" \
  "$BASE_URL/trip-data/yellow_tripdata_$YEAR-$MONTH.parquet" \
  "$DATA_DIR/raw/yellow/year=$YEAR/month=$MONTH/yellow_tripdata_$YEAR-$MONTH.parquet" \
  parquet

log INFO "done: downloaded=$DOWNLOADED skipped=$SKIPPED"

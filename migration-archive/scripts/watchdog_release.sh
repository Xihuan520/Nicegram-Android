#!/usr/bin/env bash
set -u

ROOT="/home/user/Doubao/chats/38413026754538533/nicegram-migration"
DST="Xihuan520/Nicegram-Android"
STATE_DIR="$ROOT/state"
LOG="$ROOT/logs/watchdog.log"
MAX_STARTS=30

mkdir -p "$STATE_DIR" "$ROOT/logs"
log() {
  printf '[%s] %s\n' "$(date -Is)" "$*" >> "$LOG"
}

complete_count="$(gh api "repos/$DST/releases?per_page=100" \
  --jq '[.[] | select((.assets | length) == 1 and .assets[0].size > 0)] | length' \
  2>/dev/null || true)"
complete_count="${complete_count:-0}"

if [[ "$complete_count" == "70" ]]; then
  log "All 70 release assets are complete; watchdog exits"
  exit 0
fi

if [[ -f "$ROOT/reports/release-final-status.txt" ]]; then
  log "Final status exists and GitHub count=$complete_count; watchdog exits"
  exit 0
fi

supervisor_pid=""
if [[ -f "$STATE_DIR/release-migration.pid" ]]; then
  supervisor_pid="$(cat "$STATE_DIR/release-migration.pid" 2>/dev/null || true)"
fi

if [[ -n "$supervisor_pid" ]] && kill -0 "$supervisor_pid" 2>/dev/null; then
  exit 0
fi

start_count=0
if [[ -f "$STATE_DIR/watchdog-starts" ]]; then
  start_count="$(cat "$STATE_DIR/watchdog-starts" 2>/dev/null || echo 0)"
fi
if [[ "$start_count" -ge "$MAX_STARTS" ]]; then
  log "ERROR: reached maximum watchdog restarts ($MAX_STARTS), manual inspection required"
  exit 1
fi

start_count=$((start_count + 1))
echo "$start_count" > "$STATE_DIR/watchdog-starts"
log "Migration inactive at GitHub count=$complete_count; starting supervisor #$start_count"

nohup bash "$ROOT/supervise_releases.sh" >/dev/null 2>&1 &
spid=$!
echo "$spid" > "$STATE_DIR/release-migration.pid"

nohup bash "$ROOT/finalize_archive_after_releases.sh" >/dev/null 2>&1 &
fpid=$!
echo "$fpid" > "$STATE_DIR/finalizer.pid"

log "Started supervisor=$spid finalizer=$fpid"

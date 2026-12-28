#!/usr/bin/env bash
set -u

ROOT="/home/user/Doubao/chats/38413026754538533/nicegram-migration"
DST="Xihuan520/Nicegram-Android"
TOTAL=70
MAX_ROUNDS=8
SUPERVISOR_LOG="$ROOT/logs/release-supervisor.log"

log() {
  printf '[%s] %s\n' "$(date -Is)" "$*" | tee -a "$SUPERVISOR_LOG"
}

complete_count() {
  gh api "repos/$DST/releases?per_page=100" \
    --jq '[.[] | select((.assets | length) == 1 and .assets[0].size > 0)] | length' \
    2>/dev/null || true
}

mkdir -p "$ROOT/logs"
log "Supervisor started; target is $TOTAL complete release assets"

for round in $(seq 1 "$MAX_ROUNDS"); do
  log "Migration round $round/$MAX_ROUNDS starting"
  log_file="$ROOT/logs/release-migration-$(date +%Y%m%d-%H%M%S).log"

  bash "$ROOT/migrate_releases.sh" > "$log_file" 2>&1
  exit_code=$?
  log "Migration round $round exited with code $exit_code; log=$log_file"

  count="$(complete_count)"
  count="${count:-0}"
  log "GitHub reports $count/$TOTAL releases with a non-empty asset"

  if [[ "$count" == "$TOTAL" ]]; then
    log "All $TOTAL releases are complete"
    exit 0
  fi

  if [[ "$round" -lt "$MAX_ROUNDS" ]]; then
    log "Retrying after 30s"
    sleep 30
  fi
done

log "Supervisor reached maximum rounds; manual inspection may be needed"
exit 1

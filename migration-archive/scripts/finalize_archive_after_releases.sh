#!/usr/bin/env bash
set -u

ROOT="/home/user/Doubao/chats/38413026754538533/nicegram-migration"
DST="Xihuan520/Nicegram-Android"
PID_FILE="$ROOT/state/release-migration.pid"
FINAL_LOG="$ROOT/logs/finalize-archive.log"

log() {
  echo "[$(date -Is)] $*" | tee -a "$FINAL_LOG"
}

extract_token() {
  python3 - <<'PY'
import re
from pathlib import Path
text = (Path.home() / ".config" / "gh" / "hosts.yml").read_text(encoding="utf-8", errors="replace")
m = re.search(r"^\s*oauth_token:\s*[\"']?([^\"'\s#]+)", text, re.M)
print(m.group(1) if m else "")
PY
}

log "Finalizer started"
if [[ -f "$PID_FILE" ]]; then
  release_pid="$(cat "$PID_FILE")"
  log "Waiting for release migration PID $release_pid"
  while kill -0 "$release_pid" 2>/dev/null; do
    sleep 60
  done
fi

log "Release migration process finished"
cd "$ROOT" || exit 1

latest_release_log="$(ls -t "$ROOT/logs"/release-migration-*.log 2>/dev/null | head -1 || true)"
{
  echo "finalized_at=$(date -Is)"
  echo "release_pid=${release_pid:-unknown}"
  echo "latest_log=${latest_release_log:-}"
  echo
  echo "=== local CSV status counts ==="
  if [[ -f "$ROOT/reports/release-manifest.csv" ]]; then
    awk -F, 'NR>1 {print $7}' "$ROOT/reports/release-manifest.csv" | sort | uniq -c
    echo
    echo "=== failed/error rows ==="
    awk -F, 'NR==1 || $7=="error" || $7=="failed" || $8!="" {print}' "$ROOT/reports/release-manifest.csv"
  else
    echo "release manifest not found"
  fi
  echo
  echo "=== GitHub target releases ==="
  gh api "repos/$DST/releases?per_page=100" \
    --jq '.[] | [.tag_name, (.assets[0].size // 0), (.assets[0].state // "no-asset"), .html_url] | @tsv' \
    2>&1 || true
  echo
  echo "=== latest migration log tail ==="
  if [[ -n "$latest_release_log" ]]; then
    tail -n 120 "$latest_release_log"
  fi
} > "$ROOT/reports/release-final-status.txt" 2>&1

python3 "$ROOT/build_archive.py" >> "$FINAL_LOG" 2>&1

cd "$ROOT/archive-git" || exit 1
cp -a "$ROOT/migration-archive/." ./migration-archive/
git add -A

if git diff --cached --quiet; then
  log "Archive branch already up to date"
else
  git -c user.name='Xihuan520' -c user.email='624015796@qq.com' \
    commit -m "chore: finalize release migration report" >> "$FINAL_LOG" 2>&1

  token="$(extract_token)"
  if [[ -z "$token" ]]; then
    log "ERROR: GitHub token unavailable; local commit remains unpushed"
    exit 2
  fi

  git remote set-url origin "https://x-access-token:${token}@github.com/$DST.git"
  if git push origin migration-archive >> "$FINAL_LOG" 2>&1; then
    log "Archive branch pushed"
  else
    log "ERROR: archive branch push failed; see $FINAL_LOG"
    git remote set-url origin "https://github.com/$DST.git" || true
    exit 3
  fi
  git remote set-url origin "https://github.com/$DST.git" || true
fi

zip -qr "$ROOT/nicegram-migration-archive.zip" "$ROOT/migration-archive"
log "Archive zip: $ROOT/nicegram-migration-archive.zip"
log "Finalizer completed"

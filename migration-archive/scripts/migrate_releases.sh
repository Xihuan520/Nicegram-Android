#!/usr/bin/env bash
set -euo pipefail

SRC="${SRC_REPO:-nicegram/Nicegram-Android}"
DST="${DST_REPO:-Xihuan520/Nicegram-Android}"
ROOT="${MIGRATION_ROOT:-/home/user/Doubao/chats/38413026754538533/nicegram-migration}"
ASSET_ROOT="$ROOT/assets"
STATE_DIR="$ROOT/state"
LOG_DIR="$ROOT/logs"
REPORT_DIR="$ROOT/reports"
RELEASES_JSONL="$STATE_DIR/releases-source.jsonl"
CSV="$REPORT_DIR/release-manifest.csv"

mkdir -p "$ASSET_ROOT" "$STATE_DIR" "$LOG_DIR" "$REPORT_DIR"

log() {
  printf '[%s] %s\n' "$(date -Is)" "$*"
}

retry() {
  local desc="$1"; shift
  local attempt
  for attempt in 1 2 3 4; do
    if "$@"; then
      return 0
    fi
    log "RETRY $attempt/4: $desc"
    sleep $((attempt * 5))
  done
  log "FAILED: $desc"
  return 1
}

if [[ ! -s "$CSV" ]]; then
  printf 'tag,release_name,asset_name,expected_bytes,local_bytes,remote_bytes,status,error\n' > "$CSV"
fi

append_csv() {
  local tag="$1" name="$2" asset="$3" expected="$4" local_size="$5" remote_size="$6" status="$7" error="${8:-}"
  local line
  line="$(jq -n \
    --arg tag "$tag" \
    --arg name "$name" \
    --arg asset "$asset" \
    --arg expected "$expected" \
    --arg local "$local_size" \
    --arg remote "$remote_size" \
    --arg status "$status" \
    --arg error "$error" \
    -r '[$tag,$name,$asset,$expected,$local,$remote,$status,$error] | @csv')"

  # Successful rows are idempotent across resume runs; failed attempts remain recorded.
  if [[ "$status" == "uploaded" || "$status" == "already_uploaded" ]] && [[ -z "$error" ]]; then
    if grep -Fq "$line" "$CSV" 2>/dev/null; then
      return 0
    fi
  fi
  printf '%s\n' "$line" >> "$CSV"
}

log "Fetching release list from $SRC"
: > "$RELEASES_JSONL"
page=1
while true; do
  raw="$(retry "list releases page $page" gh api "repos/$SRC/releases?per_page=100&page=$page")"
  count="$(printf '%s' "$raw" | jq 'length')"
  if [[ "$count" -eq 0 ]]; then
    break
  fi
  printf '%s' "$raw" | jq -c '.[]' >> "$RELEASES_JSONL"
  if [[ "$count" -lt 100 ]]; then
    break
  fi
  page=$((page + 1))
done

release_total="$(wc -l < "$RELEASES_JSONL")"
log "Found $release_total releases"

processed=0
while IFS= read -r release; do
  processed=$((processed + 1))
  tag="$(printf '%s' "$release" | jq -r '.tag_name')"
  title="$(printf '%s' "$release" | jq -r '.name // .tag_name')"
  draft="$(printf '%s' "$release" | jq -r '.draft')"
  prerelease="$(printf '%s' "$release" | jq -r '.prerelease')"
  body_file="$(mktemp "$STATE_DIR/body.XXXXXX.md")"
  printf '%s' "$release" | jq -r '.body // ""' > "$body_file"

  log "[$processed/$release_total] Release $tag ($title)"

  if [[ "$draft" == "true" ]]; then
    log "Skip draft release $tag; draft releases are not publicly migratable without a target draft."
    append_csv "$tag" "$title" "__release__" "0" "0" "0" "skipped_draft" ""
    rm -f "$body_file"
    continue
  fi

  payload_file="$(mktemp "$STATE_DIR/payload.XXXXXX.json")"
  jq -n \
    --arg tag "$tag" \
    --arg name "$title" \
    --rawfile body "$body_file" \
    --argjson prerelease "$prerelease" \
    '{tag_name:$tag,name:$name,body:$body,prerelease:$prerelease}' > "$payload_file"

  if ! gh release view "$tag" -R "$DST" >/dev/null 2>&1; then
    if ! retry "create release $tag" gh api -X POST "repos/$DST/releases" --input "$payload_file" >/dev/null; then
      append_csv "$tag" "$title" "__release__" "0" "0" "0" "release_create_failed" "create release failed after retries"
      rm -f "$payload_file" "$body_file"
      continue
    fi
  else
    if ! release_id="$(retry "get release id $tag" gh api "repos/$DST/releases/tags/$tag" --jq '.id')"; then
      append_csv "$tag" "$title" "__release__" "0" "0" "0" "release_lookup_failed" "get release id failed after retries"
      rm -f "$payload_file" "$body_file"
      continue
    fi
    if ! retry "update release metadata $tag" gh api -X PATCH "repos/$DST/releases/$release_id" --input "$payload_file" >/dev/null; then
      append_csv "$tag" "$title" "__release__" "0" "0" "0" "release_update_failed" "update release metadata failed after retries"
      rm -f "$payload_file" "$body_file"
      continue
    fi
  fi
  rm -f "$payload_file" "$body_file"

  asset_count="$(printf '%s' "$release" | jq '.assets | length')"
  if [[ "$asset_count" -eq 0 ]]; then
    append_csv "$tag" "$title" "__no_assets__" "0" "0" "0" "release_only" ""
    continue
  fi

  asset_dir="$ASSET_ROOT/$tag"
  mkdir -p "$asset_dir"

  asset_index=0
  while IFS= read -r asset_json; do
    asset_index=$((asset_index + 1))
    asset_name="$(printf '%s' "$asset_json" | jq -r '.name')"
    expected_size="$(printf '%s' "$asset_json" | jq -r '.size // 0')"
    asset_path="$asset_dir/$asset_name"
    local_size="0"
    remote_size=""
    status="unknown"
    error_msg=""

    if [[ -f "$asset_path" ]]; then
      local_size="$(stat -c %s "$asset_path")"
    fi

    if [[ "$local_size" != "$expected_size" ]]; then
      log "Downloading $tag/$asset_name ($expected_size bytes)"
      rm -f "$asset_path"
      if ! retry "download $asset_name" gh release download "$tag" \
        --repo "$SRC" --dir "$asset_dir" --pattern "$asset_name"; then
        status="download_failed"
        error_msg="gh release download failed"
        append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "$remote_size" "$status" "$error_msg"
        continue
      fi
      local_size="$(stat -c %s "$asset_path")"
      if [[ "$local_size" != "$expected_size" ]]; then
        status="size_mismatch"
        error_msg="local size $local_size != expected $expected_size"
        append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "$remote_size" "$status" "$error_msg"
        continue
      fi
    else
      log "Local asset already complete: $asset_name"
    fi

    if ! remote_assets_json="$(retry "read target assets $tag" gh release view "$tag" -R "$DST" --json assets --jq '.assets')"; then
      status="remote_read_failed"
      error_msg="read target assets failed after retries"
      append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "0" "$status" "$error_msg"
      continue
    fi
    remote_size="$(printf '%s' "$remote_assets_json" | jq -r --arg n "$asset_name" '.[]? | select(.name==$n) | .size' | head -n1)"
    remote_size="${remote_size:-0}"

    if [[ "$remote_size" == "$expected_size" ]]; then
      status="already_uploaded"
      log "Target asset already complete: $asset_name"
    else
      log "Uploading $tag/$asset_name ($local_size bytes)"
      if ! retry "upload $asset_name" gh release upload "$tag" "$asset_path" -R "$DST" --clobber; then
        status="upload_failed"
        error_msg="gh release upload failed"
        append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "$remote_size" "$status" "$error_msg"
        continue
      fi

      if ! remote_assets_json="$(retry "verify uploaded asset $tag" gh release view "$tag" -R "$DST" --json assets --jq '.assets')"; then
        status="upload_verify_read_failed"
        error_msg="upload succeeded but target verification read failed after retries"
        append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "0" "$status" "$error_msg"
        continue
      fi
      remote_size="$(printf '%s' "$remote_assets_json" | jq -r --arg n "$asset_name" '.[]? | select(.name==$n) | .size' | head -n1)"
      remote_size="${remote_size:-0}"
      if [[ "$remote_size" != "$expected_size" ]]; then
        status="upload_verify_failed"
        error_msg="remote size $remote_size != expected $expected_size"
        append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "$remote_size" "$status" "$error_msg"
        continue
      fi
      status="uploaded"
    fi

    append_csv "$tag" "$title" "$asset_name" "$expected_size" "$local_size" "$remote_size" "$status" ""
  done < <(printf '%s' "$release" | jq -c '.assets[]?')
done < "$RELEASES_JSONL"

log "Release migration finished: $processed releases"
log "Manifest: $CSV"

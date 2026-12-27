#!/usr/bin/env python3
"""Export and archive Nicegram issues/PRs into the fork.

GitHub does not support converting an original PR into a native PR in another
repository. PRs are therefore imported as traceable target issues with all
available comments, reviews, review comments, metadata, and patch references.
Full raw JSON and patches are always saved locally.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SRC = os.environ.get("SRC_REPO", "nicegram/Nicegram-Android")
DST = os.environ.get("DST_REPO", "Xihuan520/Nicegram-Android")
ROOT = Path(os.environ.get(
    "MIGRATION_ROOT",
    "/home/user/Doubao/chats/38413026754538533/nicegram-migration",
))
RAW_ROOT = ROOT / "raw"
PATCH_ROOT = ROOT / "patches"
STATE_PATH = ROOT / "state" / "issues-prs-state.json"
REPORT_PATH = ROOT / "reports" / "issues-prs-migration.csv"

MAX_BODY_CHARS = 58000
MAX_COMMENT_CHARS = 58000


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(message: str) -> None:
    print(f"[{now_iso()}] {message}", flush=True)


def gh_token() -> str:
    env_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if env_token and env_token.strip():
        return env_token.strip()

    config_path = Path.home() / ".config" / "gh" / "hosts.yml"
    if config_path.exists():
        config_text = config_path.read_text(encoding="utf-8", errors="replace")
        match = re.search(
            r"^\s*oauth_token:\s*[\"']?([^\"'\s#]+)",
            config_text,
            re.MULTILINE,
        )
        if match:
            return match.group(1)

    result = subprocess.run(
        ["gh", "auth", "token"],
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


class GitHubClient:
    def __init__(self, token: str):
        self.token = token
        self.base = "https://api.github.com"

    def request_raw(
        self,
        method: str,
        path_or_url: str,
        body: dict[str, Any] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> tuple[Any, dict[str, str]]:
        if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
            url = path_or_url
        else:
            url = f"{self.base}/{path_or_url.lstrip('/')}"

        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": accept,
            "User-Agent": "nicegram-migration-script",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        req = urllib.request.Request(url, data=data, headers=headers, method=method)

        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=60) as response:
                    raw = response.read()
                    parsed = json.loads(raw.decode("utf-8")) if raw else None
                    return parsed, dict(response.headers)
            except urllib.error.HTTPError as exc:
                error_body = exc.read().decode("utf-8", "replace")
                reset = exc.headers.get("X-RateLimit-Reset") if exc.headers else None
                if exc.code in (403, 429) and attempt < 5:
                    wait = 30
                    if reset and reset.isdigit():
                        wait = max(10, int(reset) - int(time.time()) + 3)
                    log(f"Rate limited or temporary API error {exc.code}; wait {wait}s")
                    time.sleep(wait)
                    continue
                raise RuntimeError(
                    f"{method} {url} failed: {exc.code} {error_body[:1000]}"
                ) from exc
            except (TimeoutError, urllib.error.URLError) as exc:
                if attempt == 5:
                    raise
                wait = 5 * (attempt + 1)
                log(f"Network error: {exc}; retry in {wait}s")
                time.sleep(wait)

        raise RuntimeError("unreachable retry loop")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data, _ = self.request_raw(method, path, body)
        return data

    def get_all(self, path: str) -> list[Any]:
        url: str | None = path if path.startswith("http") else f"{self.base}/{path.lstrip('/')}"
        items: list[Any] = []
        while url:
            data, headers = self.request_raw("GET", url)
            if isinstance(data, list):
                items.extend(data)
            else:
                items.append(data)
            link = headers.get("Link", "")
            match = re.search(r'<([^>]+)>;\s*rel="next"', link)
            url = match.group(1) if match else None
        return items

    def download_text(self, url: str) -> str:
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "text/plain",
                "User-Agent": "nicegram-migration-script",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as response:
            return response.read().decode("utf-8", "replace")


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)[:120]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"items": {}}


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_PATH)


def append_csv(row: dict[str, Any]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "source_number", "kind", "target_number", "status",
        "comments", "reviews", "review_comments", "error", "updated_at",
    ]
    exists = REPORT_PATH.exists()
    with REPORT_PATH.open("a", encoding="utf-8", newline="") as fh:
        import csv
        writer = csv.DictWriter(fh, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in fields})


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 200] + "\n\n...[完整原文已保存在 raw/ 和 patches/ 目录]..."


def chunk_text(text: str, limit: int = MAX_COMMENT_CHARS) -> list[str]:
    if not text:
        return []
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    for paragraph in text.splitlines(keepends=True):
        if len(paragraph) > limit:
            if current:
                chunks.append(current)
                current = ""
            for i in range(0, len(paragraph), limit):
                chunks.append(paragraph[i : i + limit])
            continue
        if len(current) + len(paragraph) > limit:
            chunks.append(current)
            current = paragraph
        else:
            current += paragraph
    if current:
        chunks.append(current)
    return chunks


def user_login(user: Any) -> str:
    if isinstance(user, dict) and user.get("login"):
        return f"@{user['login']}"
    return "@unknown"


def issue_metadata(item: dict[str, Any], is_pr: bool) -> str:
    labels = ", ".join(f"`{x['name']}`" for x in item.get("labels", [])) or "无"
    assignees = ", ".join(user_login(x) for x in item.get("assignees", [])) or "无"
    milestone = item.get("milestone") or {}
    lines = [
        f"<!-- xy-migrated-from: {SRC}#{item['number']} -->",
        "",
        f"**迁移来源：** [{SRC}#{item['number']}]({item['html_url']})",
        f"**原始类型：** {'Pull Request' if is_pr else 'Issue'}",
        f"**原作者：** {user_login(item.get('user'))}",
        f"**创建时间：** {item.get('created_at', '')}",
        f"**更新时间：** {item.get('updated_at', '')}",
        f"**关闭时间：** {item.get('closed_at') or '未关闭'}",
        f"**状态：** {item.get('state')}" + (f"（{item.get('state_reason')}）" if item.get("state_reason") else ""),
        f"**标签：** {labels}",
        f"**负责人：** {assignees}",
        f"**里程碑：** {milestone.get('title', '无')}",
    ]
    if is_pr:
        head = item.get("head") or {}
        base = item.get("base") or {}
        lines.extend([
            f"**PR 分支：** `{base.get('ref', '')}` ← `{head.get('label') or head.get('ref', '')}`",
            f"**合并提交：** `{item.get('merge_commit_sha') or '无'}`",
            f"**草稿 PR：** {'是' if item.get('draft') else '否'}",
            f"**补丁文件：** `patches/{item['number']}.patch`（如已导出）",
        ])
    lines.extend(["", "---", "", "## 原始描述", "", item.get("body") or ""])
    return truncate("\n".join(lines), MAX_BODY_CHARS)


def comment_body(comment: dict[str, Any], kind: str = "评论") -> str:
    return (
        f"> **原{kind} by {user_login(comment.get('user'))} "
        f"at {comment.get('created_at', '')}**\n\n"
        f"{comment.get('body') or ''}"
    )


def review_body(review: dict[str, Any]) -> str:
    state = review.get("state", "")
    return (
        f"> **原 PR Review by {user_login(review.get('user'))} "
        f"at {review.get('submitted_at', '')}（状态：{state}）**\n\n"
        f"{review.get('body') or ''}"
    )


def recover_existing_issues(client: GitHubClient, state: dict[str, Any]) -> None:
    """Map source numbers to already-created target issues after an interruption."""
    try:
        existing = client.get_all(
            f"repos/{DST}/issues?state=all&per_page=100"
        )
    except Exception as exc:
        log(f"Could not scan existing target issues for resume: {exc}")
        return

    pattern = re.compile(
        rf"xy-migrated-from:\s*{re.escape(SRC)}#(\d+)"
    )
    changed = False
    for issue in existing:
        match = pattern.search(issue.get("body") or "")
        if not match:
            continue
        source_number = match.group(1)
        item_state = state["items"].setdefault(source_number, {
            "target_number": None,
            "comments_done": 0,
            "reviews_done": 0,
            "review_comments_done": 0,
            "status": "new",
        })
        if not item_state.get("target_number"):
            item_state["target_number"] = issue["number"]
            item_state["status"] = "created"
            changed = True

    if changed:
        save_state(state)
        log(f"Recovered {sum(1 for x in state['items'].values() if x.get('target_number'))} existing target issues")


def ensure_labels(client: GitHubClient, source_labels: list[dict[str, Any]]) -> dict[str, str]:
    target = client.get_all(f"repos/{DST}/labels?per_page=100")
    by_name = {x["name"].lower(): x["name"] for x in target}
    result: dict[str, str] = {}
    for label in source_labels:
        name = label.get("name")
        if not name:
            continue
        result[name] = by_name.get(name.lower(), name)
        if name.lower() not in by_name:
            try:
                created = client.request("POST", f"repos/{DST}/labels", {
                    "name": name,
                    "color": label.get("color") or "ededed",
                    "description": label.get("description") or "",
                })
                result[name] = created["name"]
            except Exception as exc:
                log(f"Label create failed {name}: {exc}")
    return result


def ensure_milestones(client: GitHubClient, items: list[dict[str, Any]]) -> dict[str, int]:
    titles = sorted({
        (x.get("milestone") or {}).get("title")
        for x in items
        if (x.get("milestone") or {}).get("title")
    })
    existing = client.get_all(f"repos/{DST}/milestones?state=all&per_page=100")
    by_title = {x["title"]: x["number"] for x in existing}
    result: dict[str, int] = {}
    for title in titles:
        if title in by_title:
            result[title] = by_title[title]
            continue
        source = next(
            (x.get("milestone") for x in items if (x.get("milestone") or {}).get("title") == title),
            None,
        )
        try:
            created = client.request("POST", f"repos/{DST}/milestones", {
                "title": title,
                "description": (source or {}).get("description") or "",
                "due_on": (source or {}).get("due_on"),
                "state": (source or {}).get("state", "open"),
            })
            result[title] = created["number"]
        except Exception as exc:
            log(f"Milestone create failed {title}: {exc}")
    return result


def post_chunks(client: GitHubClient, number: int, text: str, prefix: str) -> int:
    chunks = chunk_text(text)
    for idx, chunk in enumerate(chunks, 1):
        if len(chunks) > 1:
            chunk = f"{chunk}\n\n<!-- {prefix} part {idx}/{len(chunks)} -->"
        client.request("POST", f"repos/{DST}/issues/{number}/comments", {"body": chunk})
    return len(chunks)


def export_item(client: GitHubClient, item: dict[str, Any], is_pr: bool) -> dict[str, Any]:
    number = item["number"]
    base = RAW_ROOT / ("pulls" if is_pr else "issues")
    write_json(base / f"{number}.json", item)

    comments = client.get_all(f"repos/{SRC}/issues/{number}/comments?per_page=100")
    write_json(base / f"{number}.comments.json", comments)

    extra: dict[str, Any] = {"comments": comments}

    if is_pr:
        reviews = client.get_all(f"repos/{SRC}/pulls/{number}/reviews?per_page=100")
        review_comments = client.get_all(f"repos/{SRC}/pulls/{number}/comments?per_page=100")
        files = client.get_all(f"repos/{SRC}/pulls/{number}/files?per_page=100")
        write_json(base / f"{number}.reviews.json", reviews)
        write_json(base / f"{number}.review-comments.json", review_comments)
        write_json(base / f"{number}.files.json", files)
        extra.update({
            "reviews": reviews,
            "review_comments": review_comments,
            "files": files,
        })

        patch_url = item.get("patch_url") or (item.get("pull_request") or {}).get("patch_url")
        if patch_url:
            try:
                patch = client.download_text(patch_url)
                PATCH_ROOT.mkdir(parents=True, exist_ok=True)
                (PATCH_ROOT / f"{number}.patch").write_text(patch, encoding="utf-8")
            except Exception as exc:
                log(f"Patch export failed for #{number}: {exc}")

    return extra


def migrate_item(
    client: GitHubClient,
    item: dict[str, Any],
    extra: dict[str, Any],
    labels_map: dict[str, str],
    milestones_map: dict[str, int],
    state: dict[str, Any],
    dry_run: bool,
) -> dict[str, Any]:
    number = str(item["number"])
    is_pr = "pull_request" in item
    st = state["items"].setdefault(number, {
        "target_number": None,
        "comments_done": 0,
        "reviews_done": 0,
        "review_comments_done": 0,
        "status": "new",
    })

    target_number = st.get("target_number")
    if not target_number:
        body = issue_metadata(item, is_pr)
        labels = [labels_map.get(x["name"], x["name"]) for x in item.get("labels", [])]
        milestone = None
        title = item.get("title") or f"#{number}"
        create_body: dict[str, Any] = {"title": title, "body": body, "labels": labels}
        milestone_title = (item.get("milestone") or {}).get("title")
        if milestone_title and milestone_title in milestones_map:
            create_body["milestone"] = milestones_map[milestone_title]

        if dry_run:
            target_number = f"DRY-{number}"
            status = "dry_run_created"
        else:
            created = client.request("POST", f"repos/{DST}/issues", create_body)
            target_number = created["number"]
            status = "created"
        st["target_number"] = target_number
        st["status"] = status
        save_state(state)
        append_csv({
            "source_number": number,
            "kind": "pr" if is_pr else "issue",
            "target_number": target_number,
            "status": status,
            "comments": 0,
            "reviews": 0,
            "review_comments": 0,
            "error": "",
            "updated_at": now_iso(),
        })
        log(f"Created target {'PR-archive' if is_pr else 'issue'} #{target_number} from source #{number}")

    if not dry_run:
        comments = extra.get("comments", [])
        start = int(st.get("comments_done", 0))
        for idx, comment in enumerate(comments[start:], start):
            post_chunks(client, int(target_number), comment_body(comment), f"source-comment-{idx+1}")
            st["comments_done"] = idx + 1
            save_state(state)

        if is_pr:
            reviews = extra.get("reviews", [])
            start = int(st.get("reviews_done", 0))
            for idx, review in enumerate(reviews[start:], start):
                post_chunks(client, int(target_number), review_body(review), f"source-review-{idx+1}")
                st["reviews_done"] = idx + 1
                save_state(state)

            review_comments = extra.get("review_comments", [])
            start = int(st.get("review_comments_done", 0))
            for idx, rc in enumerate(review_comments[start:], start):
                path = rc.get("path", "")
                line = rc.get("line") or rc.get("original_line") or ""
                diff = rc.get("diff_hunk") or ""
                text = (
                    f"> **原 PR 行内评论 by {user_login(rc.get('user'))} "
                    f"at {rc.get('created_at', '')}；文件 `{path}` 行 {line}**\n\n"
                    f"{rc.get('body') or ''}\n\n"
                    f"<details><summary>原始代码差异</summary>\n\n```diff\n{diff}\n```\n\n</details>"
                )
                post_chunks(client, int(target_number), text, f"source-review-comment-{idx+1}")
                st["review_comments_done"] = idx + 1
                save_state(state)

    st["status"] = "completed"
    save_state(state)
    append_csv({
        "source_number": number,
        "kind": "pr" if is_pr else "issue",
        "target_number": target_number,
        "status": "completed",
        "comments": st.get("comments_done", 0),
        "reviews": st.get("reviews_done", 0),
        "review_comments": st.get("review_comments_done", 0),
        "error": "",
        "updated_at": now_iso(),
    })
    return st


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--kind", choices=["all", "issue", "pr"], default="all")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    PATCH_ROOT.mkdir(parents=True, exist_ok=True)
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    token = gh_token()
    client = GitHubClient(token)
    state = load_state()
    recover_existing_issues(client, state)

    log(f"Listing issues/PRs from {SRC}")
    all_items = client.get_all(f"repos/{SRC}/issues?state=all&per_page=100")
    if args.kind == "issue":
        all_items = [x for x in all_items if "pull_request" not in x]
    elif args.kind == "pr":
        all_items = [x for x in all_items if "pull_request" in x]
    if args.limit > 0:
        all_items = all_items[: args.limit]

    log(f"Found {len(all_items)} items for kind={args.kind}")

    labels = client.get_all(f"repos/{SRC}/labels?per_page=100") if not args.export_only else []
    milestones = [] if args.export_only else all_items
    labels_map = ensure_labels(client, labels) if not args.export_only else {}
    milestones_map = ensure_milestones(client, milestones) if not args.export_only else {}

    for index, item in enumerate(all_items, 1):
        number = item["number"]
        is_pr = "pull_request" in item
        log(f"[{index}/{len(all_items)}] Export #{number} ({'PR' if is_pr else 'issue'})")
        try:
            extra = export_item(client, item, is_pr)
            if not args.export_only:
                migrate_item(
                    client, item, extra, labels_map, milestones_map,
                    state, args.dry_run,
                )
        except Exception as exc:
            log(f"ERROR on #{number}: {exc}")
            append_csv({
                "source_number": number,
                "kind": "pr" if is_pr else "issue",
                "target_number": state.get("items", {}).get(str(number), {}).get("target_number", ""),
                "status": "error",
                "comments": "",
                "reviews": "",
                "review_comments": "",
                "error": str(exc)[:1000],
                "updated_at": now_iso(),
            })
            save_state(state)
            # Continue with next item; rerun is resumable.
            time.sleep(2)

    log(f"Done. Raw export: {RAW_ROOT}; patches: {PATCH_ROOT}; report: {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

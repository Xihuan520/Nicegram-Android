#!/usr/bin/env python3
"""Build a deterministic collaboration-record archive tree."""

from __future__ import annotations

import csv
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "migration-archive"
SRC = "nicegram/Nicegram-Android"
DST = "Xihuan520/Nicegram-Android"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def copy_tree(name: str) -> None:
    src = ROOT / name
    if src.exists():
        dst = OUT / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)


def read_state() -> dict:
    path = ROOT / "state" / "issues-prs-state.json"
    if not path.exists():
        return {"items": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def item_kind(number: str) -> str:
    if (ROOT / "raw" / "pulls" / f"{number}.json").exists():
        return "PR"
    return "Issue"


def dedupe_release_csv() -> Path | None:
    source = OUT / "reports" / "release-manifest.csv"
    if not source.exists():
        return None

    with source.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = reader.fieldnames or []
        latest: dict[tuple[str, str], dict[str, str]] = {}
        order: list[tuple[str, str]] = []
        for row in reader:
            key = (row.get("tag", ""), row.get("asset_name", ""))
            if key not in latest:
                order.append(key)
            latest[key] = row

    deduped = OUT / "reports" / "release-manifest-deduped.csv"
    with deduped.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for key in order:
            writer.writerow(latest[key])
    return deduped


def release_summary() -> dict:
    path = OUT / "reports" / "release-manifest-deduped.csv"
    if not path.exists():
        path = ROOT / "reports" / "release-manifest.csv"
    if not path.exists():
        return {"total": 0, "statuses": {}, "bytes": 0}
    statuses: Counter[str] = Counter()
    total_bytes = 0
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            statuses[row.get("status", "unknown")] += 1
            try:
                total_bytes += int(row.get("expected_bytes") or 0)
            except ValueError:
                pass
    return {"total": sum(statuses.values()), "statuses": dict(statuses), "bytes": total_bytes}


def write_readme(state: dict) -> None:
    items = state.get("items", {})
    rows = []
    issue_count = pr_count = 0
    comments = reviews = review_comments = 0
    for number in sorted(items, key=int):
        st = items[number]
        kind = item_kind(number)
        if kind == "PR":
            pr_count += 1
        else:
            issue_count += 1
        comments += int(st.get("comments_done", 0) or 0)
        reviews += int(st.get("reviews_done", 0) or 0)
        review_comments += int(st.get("review_comments_done", 0) or 0)
        target = st.get("target_number") or "-"
        rows.append(
            f"| {number} | {kind} | #{target} | "
            f"{st.get('comments_done', 0)} | {st.get('reviews_done', 0)} | "
            f"{st.get('review_comments_done', 0)} | {st.get('status', '')} | "
            f"[{SRC}#{number}](https://github.com/{SRC}/issues/{number}) |"
        )

    patches = sorted((ROOT / "patches").glob("*.patch"))
    patch_lines = [
        f"- `{p.name}`：{p.stat().st_size:,} bytes"
        for p in patches
    ] or ["- 暂无成功导出的补丁文件"]

    release = release_summary()
    release_status = ", ".join(f"{k}={v}" for k, v in sorted(release["statuses"].items())) or "无"

    readme = f"""# Nicegram Android 协作记录迁移归档

生成时间：`{now()}`

- 源仓库：[{SRC}](https://github.com/{SRC})
- 目标仓库：[{DST}](https://github.com/{DST})
- 归档范围：Issue、Pull Request 元数据、正文、评论、PR Review、行内评论、文件清单、补丁（可获取时）、Release 迁移清单。

## 重要说明

GitHub 不支持把一个仓库的 Pull Request 原生复制为另一个仓库中的新 PR，也不会保留原 PR 的合并状态、Reviewer、分支关系和评论线程。因此本归档将原 PR 转换为目标仓库中的 Issue 归档项，并保留：

- 原始编号、标题、作者、时间、状态、标签、负责人、里程碑；
- 原始正文、评论、Review、行内评论和代码差异；
- 原始 PR 链接、源分支/目标分支、合并提交、文件清单；
- 可导出的 `.patch` 补丁文件。

目标仓库中的 PR 归档项标题仍使用原标题，正文顶部包含 `xy-migrated-from` 来源标记。

## Issue/PR 统计

- 总数：{len(items)}
- Issue：{issue_count}
- Pull Request：{pr_count}
- 已迁移普通评论：{comments}
- 已迁移 Review：{reviews}
- 已迁移行内评论：{review_comments}

## Release 统计

- 清单记录数：{release['total']}
- 状态：{release_status}
- 已记录资产字节数：{release['bytes']:,}

Release APK 二进制不复制到本归档分支；APK 已按 Release 标签上传到目标仓库。断点重跑产生的重复行已在 `reports/release-manifest-deduped.csv` 去重，原始追加记录保留在 `reports/release-manifest.csv`。

## 补丁文件

{chr(10).join(patch_lines)}

PR #2 的 GitHub 补丁接口曾返回 `422 The patch is taking too long to generate`。其完整 JSON、评论、Review、文件清单和原始链接仍保存在 `raw/pulls/2.*`，可后续通过 Git PR ref 或 GitHub Diff 接口补取。

## 目录说明

- `raw/issues/`：原 Issue 及评论 JSON。
- `raw/pulls/`：原 PR、评论、Review、行内评论和文件清单 JSON。
- `patches/`：可直接应用的 Git 补丁。
- `reports/issues-prs-migration.csv`：Issue/PR 迁移逐项状态。
- `reports/release-manifest.csv`：Release 资产大小、远端大小和状态（追加日志）。
- `reports/release-manifest-deduped.csv`：按“版本+资产名”去重后的最终清单。
- `state/issues-prs-state.json`：断点续跑映射。
- `scripts/`：迁移脚本。

## 编号映射

| 原编号 | 类型 | 目标编号 | 普通评论 | Review | 行内评论 | 状态 | 原始链接 |
|---:|:---:|---:|---:|---:|---:|:---|:---|
{chr(10).join(rows)}
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")

    manifest = {
        "generated_at": now(),
        "source_repo": SRC,
        "target_repo": DST,
        "issue_count": issue_count,
        "pr_count": pr_count,
        "comments": comments,
        "reviews": reviews,
        "review_comments": review_comments,
        "patches": [p.name for p in patches],
        "release": release,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    for name in ("raw", "patches", "reports", "state"):
        copy_tree(name)

    dedupe_release_csv()

    scripts = OUT / "scripts"
    scripts.mkdir()
    for script in (
        "migrate_issues_prs.py",
        "migrate_releases.sh",
        "supervise_releases.sh",
        "watchdog_release.sh",
        "finalize_archive_after_releases.sh",
        "build_archive.py",
    ):
        src = ROOT / script
        if src.exists():
            shutil.copy2(src, scripts / script)

    write_readme(read_state())
    print(f"Built archive tree: {OUT}")
    print(f"Files: {sum(1 for p in OUT.rglob('*') if p.is_file())}")


if __name__ == "__main__":
    main()

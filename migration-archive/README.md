# Nicegram Android 协作记录迁移归档

生成时间：`2026-12-28T01:21:06.628294+00:00`

- 源仓库：[nicegram/Nicegram-Android](https://github.com/nicegram/Nicegram-Android)
- 目标仓库：[Xihuan520/Nicegram-Android](https://github.com/Xihuan520/Nicegram-Android)
- 归档范围：Issue、Pull Request 元数据、正文、评论、PR Review、行内评论、文件清单、补丁（可获取时）、Release 迁移清单。

## 重要说明

GitHub 不支持把一个仓库的 Pull Request 原生复制为另一个仓库中的新 PR，也不会保留原 PR 的合并状态、Reviewer、分支关系和评论线程。因此本归档将原 PR 转换为目标仓库中的 Issue 归档项，并保留：

- 原始编号、标题、作者、时间、状态、标签、负责人、里程碑；
- 原始正文、评论、Review、行内评论和代码差异；
- 原始 PR 链接、源分支/目标分支、合并提交、文件清单；
- 可导出的 `.patch` 补丁文件。

目标仓库中的 PR 归档项标题仍使用原标题，正文顶部包含 `xy-migrated-from` 来源标记。

## Issue/PR 统计

- 总数：29
- Issue：26
- Pull Request：3
- 已迁移普通评论：24
- 已迁移 Review：0
- 已迁移行内评论：0

## Release 统计

- 清单记录数：71
- 状态：already_uploaded=68, release_create_failed=1, uploaded=2
- 已记录资产字节数：20,807,004,720

Release APK 二进制不复制到本归档分支；APK 已按 Release 标签上传到目标仓库。断点重跑产生的重复行已在 `reports/release-manifest-deduped.csv` 去重，原始追加记录保留在 `reports/release-manifest.csv`。

## 补丁文件

- `10.patch`：684 bytes
- `2.patch`：152 bytes
- `30.patch`：6,700 bytes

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
| 1 | Issue | #29 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#1](https://github.com/nicegram/Nicegram-Android/issues/1) |
| 2 | PR | #28 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#2](https://github.com/nicegram/Nicegram-Android/issues/2) |
| 3 | Issue | #27 | 1 | 0 | 0 | completed | [nicegram/Nicegram-Android#3](https://github.com/nicegram/Nicegram-Android/issues/3) |
| 4 | Issue | #26 | 5 | 0 | 0 | completed | [nicegram/Nicegram-Android#4](https://github.com/nicegram/Nicegram-Android/issues/4) |
| 5 | Issue | #25 | 1 | 0 | 0 | completed | [nicegram/Nicegram-Android#5](https://github.com/nicegram/Nicegram-Android/issues/5) |
| 7 | Issue | #24 | 2 | 0 | 0 | completed | [nicegram/Nicegram-Android#7](https://github.com/nicegram/Nicegram-Android/issues/7) |
| 8 | Issue | #23 | 1 | 0 | 0 | completed | [nicegram/Nicegram-Android#8](https://github.com/nicegram/Nicegram-Android/issues/8) |
| 9 | Issue | #22 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#9](https://github.com/nicegram/Nicegram-Android/issues/9) |
| 10 | PR | #21 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#10](https://github.com/nicegram/Nicegram-Android/issues/10) |
| 11 | Issue | #20 | 2 | 0 | 0 | completed | [nicegram/Nicegram-Android#11](https://github.com/nicegram/Nicegram-Android/issues/11) |
| 12 | Issue | #19 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#12](https://github.com/nicegram/Nicegram-Android/issues/12) |
| 13 | Issue | #18 | 2 | 0 | 0 | completed | [nicegram/Nicegram-Android#13](https://github.com/nicegram/Nicegram-Android/issues/13) |
| 14 | Issue | #17 | 1 | 0 | 0 | completed | [nicegram/Nicegram-Android#14](https://github.com/nicegram/Nicegram-Android/issues/14) |
| 16 | Issue | #16 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#16](https://github.com/nicegram/Nicegram-Android/issues/16) |
| 17 | Issue | #15 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#17](https://github.com/nicegram/Nicegram-Android/issues/17) |
| 19 | Issue | #14 | 4 | 0 | 0 | completed | [nicegram/Nicegram-Android#19](https://github.com/nicegram/Nicegram-Android/issues/19) |
| 20 | Issue | #13 | 1 | 0 | 0 | completed | [nicegram/Nicegram-Android#20](https://github.com/nicegram/Nicegram-Android/issues/20) |
| 21 | Issue | #12 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#21](https://github.com/nicegram/Nicegram-Android/issues/21) |
| 22 | Issue | #11 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#22](https://github.com/nicegram/Nicegram-Android/issues/22) |
| 23 | Issue | #10 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#23](https://github.com/nicegram/Nicegram-Android/issues/23) |
| 24 | Issue | #9 | 3 | 0 | 0 | completed | [nicegram/Nicegram-Android#24](https://github.com/nicegram/Nicegram-Android/issues/24) |
| 25 | Issue | #8 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#25](https://github.com/nicegram/Nicegram-Android/issues/25) |
| 26 | Issue | #7 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#26](https://github.com/nicegram/Nicegram-Android/issues/26) |
| 27 | Issue | #6 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#27](https://github.com/nicegram/Nicegram-Android/issues/27) |
| 28 | Issue | #5 | 1 | 0 | 0 | completed | [nicegram/Nicegram-Android#28](https://github.com/nicegram/Nicegram-Android/issues/28) |
| 29 | Issue | #4 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#29](https://github.com/nicegram/Nicegram-Android/issues/29) |
| 30 | PR | #3 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#30](https://github.com/nicegram/Nicegram-Android/issues/30) |
| 31 | Issue | #2 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#31](https://github.com/nicegram/Nicegram-Android/issues/31) |
| 32 | Issue | #1 | 0 | 0 | 0 | completed | [nicegram/Nicegram-Android#32](https://github.com/nicegram/Nicegram-Android/issues/32) |

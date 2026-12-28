# Nicegram Android 迁移最终验收

验收时间：2026-12-28 09:23（UTC+8）

## 总结果

- 源仓库：`nicegram/Nicegram-Android`
- 目标仓库：`Xihuan520/Nicegram-Android`
- Release 数量：**70/70**
- `app.apk` 资产数量：**70/70**
- 已上传资产总字节数：**20,807,004,720 bytes（约 19.38 GiB / 20.81 GB）**
- GitHub API 校验：所有 Release 均有且仅有一个名为 `app.apk` 的已上传资产，资产状态为 `uploaded`，没有缺失或零字节资产。

## Issues / Pull Requests

- 共导出并迁移 **29 条**协作记录。
- 其中包含 Issue、PR 正文、评论、Review、行内评论、文件清单和可导出的补丁。
- GitHub 不支持跨仓库原生复制 PR，因此 PR 以带完整来源信息的归档 Issue 形式迁移；原始 PR 链接、分支、提交、文件清单、Diff/补丁信息均保留。
- 每条目标记录均补充了 `migration-archive` 分支中的原始 JSON、评论和补丁路径。

## 关于 1.24.4 的历史重试记录

追加式清单中存在一条 `1.24.4` 的 `release_create_failed` 元数据重试记录。该记录发生在 GitHub API 短暂异常期间；后续运行已成功创建/定位 Release，并完成 `app.apk` 上传与远端字节数校验。

因此：

- `reports/release-manifest.csv` 保留原始追加日志；
- `reports/release-manifest-deduped.csv` 按“版本 + 资产名”保留最终状态；
- 最终 APK 资产验收以 GitHub API 的 70/70 结果为准。

## 归档位置

- 目标仓库：<https://github.com/Xihuan520/Nicegram-Android>
- 归档分支：<https://github.com/Xihuan520/Nicegram-Android/tree/migration-archive/migration-archive>
- 最终归档提交：`b9a6410`
- 归档 ZIP：`nicegram-migration-archive.zip`

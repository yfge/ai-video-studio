---
id: 2026-12-12T13-28-00Z-studio-provider-browser-regression
date: "2026-12-12T13:28:00Z"
participants: [user, codex]
models: [Codex]
tags: [providers, mysql, docker, browser]
related_paths:
  - ai-pic-backend/app/services/script/provider_readiness.py
  - ai-pic-backend/app/services/providers/codex_image.py
  - ai-pic-frontend/src/hooks/useAvailableModels.ts
  - docker/nginx.dev.conf
  - scripts/harness/bootstrap_worktree.sh
summary: 在剧本入队前核验提供方，并用浏览器验证 Codex 生图与 Seedance 视频。
---

# 生成提供方与浏览器验收

## User Prompt

修复反复出现的剧本任务因缺少提供方而失败的问题。使用 Docker 和 MySQL，以浏览器为基准，配置 Codex 的 GPT Image 2.6 和 Seedance，并留存截图。

## Goals

在创建前报告可识别的文本提供方配置问题，允许原表单重试。验证实际返回的图片和视频可以在浏览器打开，留存剧本任务最终状态。

## Changes

- 单条视频创建、剧本队列和 worker 共用文本能力检查。仅 DeepSeek 可选或指定 DeepSeek 时通过模型列表验证凭据，成功结果缓存 60 秒。已成功创建的幂等请求继续复用原任务。
- lite 回归支持显式的真实提供方模式。Docker 支持将主机 Codex 登录文件以只读 secret 挂载到生成服务。前端显示服务端错误原因。
- 将 Codex 图像工具模型与 Responses 驱动模型分开传递，支持 GPT Image 2.6 Sunburst 和旧版 GPT Image 2。工作台从可用模型中预选 Codex 或 Seedance。单条视频表单支持 15 秒规格。
- 开发和生产网关转发上传的图片、视频和音频文件，使角色图库能够读取 worker 写入的本地图片。

## Validation

- 基线为远端 main 的 cb922169。使用本地独立的 Docker MySQL、Redis 和 Celery 服务。浏览器入口为 http://127.0.0.1:28189 。Chrome DevTools 的 9222 端点返回 404，实际使用 Playwright Chromium。
- 在新建视频表单中关闭真实提供方时提交，返回 HTTP 503，数据库中项目、剧集、任务和创建请求均为零。配置恢复后，同一表单和幂等键返回 HTTP 201。旧密钥由上游返回 401，更换后模型列表返回 200。仓库未记录密钥。
- DeepSeek 在同一项目上生成了真实内容。重试 #5 中的一版 15 秒候选稿获 4.44/5，低于 4.5 的制作门槛。后续修订未通过开场检查，任务最终失败。保留该候选稿供核对。
- 从角色图库选择 GPT Image 2.6 Sunburst 并生成，任务 #4 完成。修复网关前，同一图片在 API 返回 200、网关返回 404。修复后，在图库实际解码 1199 × 1312 的图片；重新打开生成面板，默认选中了该模型。
- 一次 5 秒的 Seedance 2.0 请求由服务自带的 Swagger 浏览器页面提交。火山方舟返回 doubao-seedance-2-0-260128，浏览器实际播放 1280 × 720 的 H.264 视频。此项覆盖接口页面和视频播放，项目编辑器的分镜到成片流程尚未验收。
- 本机保留 artifacts/runs/script-provider-20261212/browser-screenshots.zip（9 张）、Seedance-5s.mp4 和 DeepSeek-15s-draft.md。图片、视频和截图均可在不访问提供方的情况下查看。
- 后端全量 pytest 通过 3807 项，跳过 95 项。随后两条 Codex 凭据回归随提供方专项一起验证，专项 18 项全过。前端共 508 项通过，首次整批运行中一个测试进程被 SIGKILL，分组复跑其余 502 项及流程树的 6 项均通过。lint 为 0 错误、3 个已有警告，生产构建通过，桌面及移动 Playwright 表单测试通过 2 项。
- 仓库文档与差量契约通过，全库契约审计保留历史问题。真实与模拟模式的 Compose 配置均已验证。使用 `BUILD_PUSH=false ./docker/build_prod_images.sh` 在独立源码副本构建。
- 在独立副本执行全库 pre-commit。Ruff 报出 74 个未自动修复的存量问题，isort、Prettier 改动了非本次文件，并使历史 ledger 出现未暂存格式变动。副本中的全库格式修改未带入本次提交。pytest 与前端 lint 使用上述独立运行结果。

## Next Steps

剧本质量门槛仍阻止该项目进入正式分镜。15 秒候选稿可供人工审阅。

## Linked Commits

与本次修复同一提交。

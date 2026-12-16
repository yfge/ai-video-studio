---
id: 2026-12-16T15-57-00Z-mv-import-review
date: "2026-12-16T15:57:00Z"
participants: [user, codex]
models: [Codex]
tags: [timeline, video, privacy, docker]
related_paths:
  - ai-pic-backend/app/api/v1/endpoints/mv_import.py
  - ai-pic-backend/app/services/render/local_sources.py
  - ai-pic-frontend/src/components/features/episode/mv/MvWorkspace.tsx
  - docker/docker-compose.prod.yml
summary: 在剧集时间轴导入本地 MV，按用户隔离源素材、预览图和渲染结果。
---

# 本地 MV 导入与审片

## User Prompt

在现有工作室完成剪辑、导出和页面验收。仓库仅保留通用实现和不涉及用户素材的测试。

## Goals

复用现有剧本、时间轴修订、媒体资产和渲染任务，支持独立配乐、镜头原声及可选字幕。将视频素材保存在受保护的服务端目录。

## Changes

- 增加按剧本归属校验的导入 API。导入失败时回滚元数据并清理已复制的文件。
- 使用工作区导入对话框、审片播放器、波形与时间轴切换。预览与下载校验登录态，只有当前版本的成片可供下载。
- 原生渲染器校验本地输入归属，拒绝混合网络源，输出不经过 OSS。API 和独立 worker 共享私有卷，升级时应同时备份该卷和数据库。
- 生产前端构建在应用目录安装依赖。网关只针对 MV 导入放宽请求上限。

## Validation

- 后端单元、服务、脚本和相关时间轴 API 测试共 3425 项通过、65 项跳过。前端 517 项通过，ESLint 无错误。以离线可用的依赖完成 Next.js Webpack 构建。
- 隔离 SQLite 与进程内 FastAPI、Celery eager、真实 FFmpeg。6 个合成镜头加 WAV 导出 1280×720、24 fps、720 帧。鉴权下载的 SHA-256 与数据库相符，全片可解码。
- Chrome DevTools 和 Playwright 在受限环境无法启动。使用本机 WebKit 离线挂载实际 MV 工作区组件，回放上述合成项目 API 响应，检查桌面、390 像素窄屏、导入弹窗和镜头切换。截图仅保存在本机验收目录。
- 改动文件通过格式检查、文档、仓库约束和工作记录检查。全仓库 pre-commit 在独立副本检查时发现旧文件 Ruff、isort 与 Prettier 问题，格式化旧工作记录后触发了未暂存文件检查。保留这些无关文件原样。
- 当前环境拒绝 Docker socket 访问，未完成容器构建及在线浏览器登录验收。

## Next Steps

部署时使用独立数据库和共享私有卷，核验 MySQL 迁移、独立 worker、登录、原声和失败恢复，再验收存量工作流。

## Linked Commits

同一提交包含代码、测试和本记录。

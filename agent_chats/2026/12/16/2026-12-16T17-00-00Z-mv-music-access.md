---
id: 2026-12-16T17-00-00Z-mv-music-access
date: "2026-12-16T17:00:00Z"
participants: [user, codex]
models: [Codex]
tags: [video, music, docker]
related_paths:
  - ai-pic-backend/app/services/mv_music_access.py
  - ai-pic-backend/app/services/mv_soundtrack.py
  - ai-pic-backend/app/services/mv_pipeline.py
  - ai-pic-backend/app/services/mv_direction.py
  - ai-pic-backend/app/services/providers/minimax_provider/h3.py
  - ai-pic-backend/tests/test_mv_music_key.py
  - ai-pic-frontend/src/components/features/episode/mv/MvCreateForm.tsx
  - docker/docker-compose.mv-music-test.yml
  - docker/start_mv.command
summary: 在工作室内验证单独的音乐密钥，按音轨校验结果启用，区分域名解析失败、明确拒绝和提交状态未知。
---

# MV 独立音乐密钥

## User Prompt

在本机工作室尝试生成歌曲。验证成功才启用独立的音乐配置，保留既有的视频订阅。检查部署和两次请求的网络差异。

## Goals

让首次生成的歌曲直接进入当前项目。受理状态未知时阻止自动重复提交，保护凭据和私人素材。

## Changes

- 仅在显式启用的 Compose 配置中将音乐凭据目录挂载到 Celery worker。订阅和 Codex 登录仍通过分别只读的文件提供。
- 先为当前剧本生成歌曲。校验时长、完整解码音频并确认候选文件未变更后，才将其改名启用。恢复任务时沿用已保存的母带。
- 区分 DNS 失败、连接失败、接口拒绝和可能已提交的超时。启动器单独报告 Docker 套接字权限问题，页面提示独立音乐服务可能计费。

## Validation

- 141 项后端定向测试和 18 项前端定向测试通过。含模拟响应、FFmpeg 解码、恢复任务只生成一次音乐、DNS 失败与超时区分。ESLint 无错误，已有三条警告。
- 通过项目外的虚拟环境直接执行 pytest 的非慢速测试，3959 项通过，84 项跳过，20 项未选中。tsx 命令行的本地管道受限，改用 Node 加载 tsx 并在各套件完成后强制退出，526 项测试通过。
- 三种启动参数通过 Compose 配置与输入检查，核对合并后的六个服务、端口和凭据挂载范围。镜像构建及部署受 Docker 套接字访问限制，无法进行在线浏览器验收。本次 WebKit 离线截屏超时。
- 本机工作室通过隔离 SQLite 和进程内请求执行真实供应商调用。订阅与音乐服务的域名均未能解析，请求未到达服务商，未验证授权或生成歌曲。
- 仅对本次修改运行提交钩子，避免格式化无关文件。后端测试及前端 lint 单独执行。未对仓库全量文件执行格式化。

## Next Steps

在可访问 Docker 和模型服务的环境验收独立 MySQL、外部工作进程及正式音轨。确认第一次生成后恢复任务无需再次请求歌曲。

## Linked Commits

实现、测试、部署说明和本记录随同一提交交付。

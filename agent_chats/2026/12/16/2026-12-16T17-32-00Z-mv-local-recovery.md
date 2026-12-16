---
id: 2026-12-16T17-32-00Z-mv-local-recovery
date: "2026-12-16T17:32:00Z"
participants: [user, codex]
models: [Codex]
tags: [video, music, docker]
related_paths:
  - ai-pic-backend/app/mv_launch.py
  - ai-pic-backend/app/services/mv_delivery.py
  - ai-pic-backend/app/services/mv_soundtrack.py
  - ai-pic-backend/tests/test_mv_delivery.py
  - docker/docker-compose.mv-music-test.yml
  - docker/start_mv.command
summary: 恢复因 DNS 中断的本机制作任务，在核对归属和哈希后交付私有成片。
---

# 本机 MV 恢复与交付

## User Prompt

排查本机工作室的访问问题，恢复生成并交付最终结果。

## Goals

保留既有项目和已生成的素材。只对明确未送达的解析错误重试，交付时校验成片来自当前用户的指定任务。

## Changes

- 音乐请求仅对连接时发生的域名解析错误做两次有限重试。独立音乐模式重新启动时核实旧任务状态，再调用既有恢复接口。
- 通过工作室后端观察同一任务，在独立私有目录写入精简进度。核对渲染、素材、用户和 SHA-256 后原子写入成片。
- 交付目录只挂载到后端。独立音乐凭据只挂载到工作进程。

## Validation

- 使用隔离数据库、模拟供应商和 FFmpeg，检查 DNS 恢复、读超时不重试、多页渲染、跨用户拒绝、校验失败清理、重复启动及成片交付。
- Bash 语法及三种 Compose 配置通过，检查服务数量和挂载隔离。对变更文件运行提交钩子，后端定向测试单独执行，未改动前端。未全仓格式化。
- 本次执行环境禁止访问 Docker 套接字和绑定回环端口，域名解析失败。未完成镜像构建、外部服务、浏览器或真实成片验收。

## Next Steps

在允许访问本机 Docker 和网络的环境验证独立 MySQL、外部工作进程与最终文件。

## Linked Commits

实现、测试、部署说明和本记录随同一提交交付。

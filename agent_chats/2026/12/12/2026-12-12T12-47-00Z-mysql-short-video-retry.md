---
id: "2026-12-12T12-47-00Z-mysql-short-video-retry"
date: "2026-12-12T12:47:00Z"
participants: ["user", "codex"]
models: ["GPT-6"]
tags: ["mysql", "alembic", "celery", "regression"]
related_paths:
  [
    "ai-pic-backend/alembic",
    "ai-pic-backend/app",
    "ai-pic-backend/requirements.txt",
    "ai-pic-backend/tests",
    "ai-pic-frontend/src",
    "ai-pic-frontend/e2e",
    "docs/generated/db-schema.md",
  ]
summary: "修复空 MySQL 库和旧数据迁移、Redis 重连，以及单条视频项目在创建重试时重复落库的问题。"
---

## User Prompt

修复 问题

## Goals

让默认 Docker 栈从空 MySQL 库启动，保留历史剧本数据，并让短片创建在投递中断及重复请求时保持一致。

## Changes

- 历史回填按迁移当时的列读取剧本。多个版本共用同一剧集的大纲，多个剧集共用同一故事的处理稿。视频任务字段扩容显式依赖建表分支。
- 固定 Kombu 5.6.2，保留 Celery 5.3.4 和 redis-py 5.0.1。冷启动和 Redis 重连都纳入验证。
- 单条视频创建在一个事务内写入项目、剧集、角色关系、任务和投递记录。相同用户重放同一请求标识可取回原项目，键相同但内容变化时返回 409。前端对同一表单内容复用标识。
- API 响应后尝试投递，beat 从 MySQL 恢复未被接收的投递。worker 在执行前原子领取任务，重复消息共用同一任务。Lite 模式仍可同步执行。

## Validation

- 使用 MySQL 8.0.40、Redis 7、Nginx、API、前端、Celery worker 和 beat。默认后端入口在空库执行 `alembic upgrade head`，到达 `c7d8e9f0b1a2`。单独的旧库用例从 `7f3d2a1b9c00` 插入两个剧集、三份剧本，升级后保留相应场景与大纲外键，视频提供方任务 ID 列长为 512。
- 通过 Playwright Chromium 访问 `http://127.0.0.1:28189`，登录、创建角色、重新加载、从角色创建视频并进入剧本工作区。Chrome DevTools MCP 访问 9222 的首次连接和重连均返回 404。浏览器主动丢弃第一次真实 HTTP 201 的响应，第二次提交使用同一标识。MySQL 中项目、剧集和任务各一条。Console 出现预期的模拟断连请求错误，未配置外部模型时模型列表返回 503。
- Kombu 5.3.7 可冷启动，Redis 重启后曾出现 worker 已重连但未消费。换用 5.6.2 后，Redis 恢复，同一 worker 接收原任务。测试设定 `AI_FORCE_MOCK=true`，生产剧本模式按预期跳过模拟回退，任务终态为失败。未调用外部提供方。
- 六个并发请求使用同一标识时均返回 201 和相同实体 ID。用相同标识更改内容返回 409。
- 在最终镜像上重新建空库，确认迁移到 head 后项目数为零。Redis 离线期间浏览器重试，两次都返回同一组 ID。重启 Redis 后，worker 容器 ID 和启动时间保持一致。再向 broker 重发同一任务，worker 共收到两条消息，只执行一次生成逻辑。另用六个独立 MySQL 连接在首次查询后同步放行，六个事务均返回相同结果，项目、剧集、任务和请求记录各增加一行。[浏览器记录](../../../../artifacts/runs/mysql-queue-fix-20261212/final-live/browser-stock.json) · [工作区截图](../../../../artifacts/runs/mysql-queue-fix-20261212/final-live/offline-retry-workspace.png) · [worker 投递日志](../../../../artifacts/runs/mysql-queue-fix-20261212/final-live/worker-delivery.txt) · [事务并发结果](../../../../artifacts/runs/mysql-queue-fix-20261212/final-live/mysql-transaction-race.log)
- 最终后端全量 pytest 通过 3803 项，跳过 95 项。另在容器内对独立 MySQL 空库运行历史数据迁移用例，1 项通过。前端测试 508 项通过，lint 有 3 条既有警告，前端构建通过。画布持久化用例首次运行失败，单文件和全量重跑均通过。短片表单的两项 Playwright 验证通过。[后端测试](../../../../artifacts/runs/mysql-queue-fix-20261212/backend-full-final.log) · [MySQL 迁移测试](../../../../artifacts/runs/mysql-queue-fix-20261212/final-live/seeded-mysql.log) · [前端测试](../../../../artifacts/runs/mysql-queue-fix-20261212/frontend-test-final.log)
- 仓库文档、变更范围契约和提交范围 pre-commit 全部通过。全仓 pre-commit 仍报告历史 Ruff 和格式问题，Prettier 改动两份既有日志后触发了 ledger 检查。全仓检查在独立副本中运行。[改动范围检查](../../../../artifacts/runs/mysql-queue-fix-20261212/pre-commit-scoped.log) · [全仓检查](../../../../artifacts/runs/mysql-queue-fix-20261212/pre-commit-all-final.log)

- 使用 `BUILD_PUSH=false ./docker/build_prod_images.sh` 在本地构建生产前后端镜像，后端生产镜像实连 MySQL 8.0.40 并读回新迁移版本。七个回归服务已停止。[生产构建](../../../../artifacts/runs/mysql-queue-fix-20261212/prod-build-final.log)

## Next Steps

外部模型实生成需使用配置了提供方的环境。

## Linked Commits

随本次修复提交。回归基线为 `cb922169b92a`。

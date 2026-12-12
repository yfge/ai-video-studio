---
id: "2026-12-12T12-54-07Z-production-frontend-startup"
date: "2026-12-12T12:54:07Z"
participants: ["user", "codex"]
models: ["GPT-6"]
tags: ["docker", "nextjs", "regression"]
related_paths:
  ["ai-pic-frontend/next.config.mjs", "ai-pic-frontend/tsconfig.build.json"]
summary: "修复生产前端镜像启动时临时安装 TypeScript 的问题。"
---

## User Prompt

修复 问题

## Goals

让生产前端镜像能在无法访问包仓库的环境中启动，并提供登录页面和静态资源。

## Changes

将 Next.js 配置从 TypeScript 改为 Node.js 可直接读取的 ES 模块，保留原有生产编译配置和 JSDoc 类型提示，并更新 TypeScript 构建配置中的文件路径。

## Validation

- 原生产镜像运行 `next start` 时，加载 `next.config.ts` 触发了运行时安装 TypeScript。使用禁网容器复现。[启动日志](../../../../artifacts/runs/mysql-queue-fix-20261212/prod-frontend-offline-before.log)
- 使用 `BUILD_PUSH=false ./docker/build_prod_images.sh` 构建生产前后端镜像。在 `--network none` 容器内启动前端，Next.js 报告 144 毫秒就绪。通过容器内的回环地址请求登录页及其引用的 12 个静态资源，全部返回 HTTP 200，运行目录中没有安装 TypeScript。[生产构建](../../../../artifacts/runs/mysql-queue-fix-20261212/prod-build-offline-fix.log) · [禁网启动日志](../../../../artifacts/runs/mysql-queue-fix-20261212/prod-frontend-offline-after.log) · [HTTP 验证](../../../../artifacts/runs/mysql-queue-fix-20261212/prod-frontend-offline-http.json)
- 前端单元测试 508 项通过，lint 有 3 条既有警告，生产构建通过。变更范围 pre-commit 通过，全仓检查仍报告既有 Ruff、isort 和 Prettier 问题，既有日志被 Prettier 改动后触发 ledger 检查。[前端测试](../../../../artifacts/runs/mysql-queue-fix-20261212/frontend-test-config.log) · [全仓检查](../../../../artifacts/runs/mysql-queue-fix-20261212/pre-commit-config-all.log)

## Next Steps

随本地修复交付。

## Linked Commits

随本次前端镜像修复提交。MySQL 和队列修复为 `70f5ae90`。

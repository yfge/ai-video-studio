---
id: "2026-12-12T07-26-12Z-studio-fixtures"
date: "2026-12-12T07:26:12Z"
participants: ["user", "codex"]
models: ["GPT-6"]
tags: ["studio", "ci"]
summary: "修正工作室布局断言、画布规划测试数据和浏览器运行环境。"
related_paths: [".github/workflows/ci-harness.yml", "ai-pic-frontend/tests"]
---

## User Prompt

先进行整体的 UI 重新排版，让项目可用，然后按照虚拟 IP 工作室重新规范 task ，发 PR

## Goals

根据 PR #3 的实际 CI 结果修复影响工作室验收的问题，保留原有行为约束。

## Changes

修正工作室布局断言、画布规划测试数据和浏览器运行环境。按真实调用传入规划字段，在要求自动执行的场景提供已确认的 brief。使用 Ubuntu 24.04 运行 Chromium。保留未就绪时停止执行的产品逻辑。

## Validation

[CI 48946626719](https://github.com/yfge/ai-video-studio/actions/runs/48946626719) 前端 lint 和构建通过，507 项测试中 495 通过。12 项失败涉及导航顺序、布局样式、缺少规划设置及执行就绪字段。浏览器安装阶段提示 Playwright 不支持 ubuntu26.04-x64，未产生有效页面证据。

本地浏览器、镜像和全仓格式检查限制见同日 studio-checks 与 virtual-ip-studio 记录。

## Next Steps

以安装锁定依赖的 CI 重新执行所有前端测试和两种宽度的 Chromium 走查。

## Linked Commits

- 上一提交 `e302251f3a48a85247e7f1298a3131761daba0ab`
- 本次提交 `test(studio): align canvas fixtures and check responsive editor layouts`

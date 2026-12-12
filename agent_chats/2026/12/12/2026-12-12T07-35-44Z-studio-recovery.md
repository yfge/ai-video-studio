---
id: "2026-12-12T07-35-44Z-studio-recovery"
date: "2026-12-12T07:35:44Z"
participants: ["user", "codex"]
models: ["GPT-6"]
tags: ["studio", "ci"]
summary: "明确处理搜索框的 Escape 按键，保留输入法组合过程。"
related_paths:
  [
    ".github/workflows/ci-harness.yml",
    "ai-pic-frontend/src/components",
    "ai-pic-frontend/tests",
    "ai-pic-frontend/e2e",
  ]
---

## User Prompt

先进行整体的 UI 重新排版，让项目可用，然后按照虚拟 IP 工作室重新规范 task ，发 PR

## Goals

根据 PR #3 的实际 CI 结果修复影响工作室验收的问题，保留原有行为约束。

## Changes

明确处理搜索框的 Escape 按键，保留输入法组合过程。章节草稿按版本和更新时间初始化，避免每次获取同版本数据时重置输入。增加等版本刷新和版本切换的测试。CI 就绪探测读取 bootstrap 实际生成的环境文件，并给服务有限的启动时间。

## Validation

[CI 48947273212](https://github.com/yfge/ai-video-studio/actions/runs/48947273212) 后端快速回归通过，前端 506/507 通过。章节输入断言读到旧值。Playwright Chromium 桌面和手机宽度下操作工作台搜索，输入歌手后按 Escape，仍打开的 dialog 拦截查看全部虚拟角色的点击。两个页面均未走完。Bootstrap 输出 docker/.env.harness.<run_id>，原 doctor 默认检查未随仓库提供的 docker/.env.lite。

本地浏览器、镜像和全仓格式检查限制见同日 studio-checks 与 virtual-ip-studio 记录。

## Next Steps

在同一 PR 复跑单元、两种宽度下的 Chromium 和 mock 服务检查。

## Linked Commits

- 上一提交 `efb8bc57eb6635b8e01b1445cc1fd01bf532bfb6`
- 本次提交 `fix(studio): close search on Escape and preserve chapter edits across refreshes`

---
id: "2026-12-12T06-34-46Z-virtual-ip-studio"
date: "2026-12-12T06:34:46Z"
participants: ["user", "codex"]
models: ["GPT-6"]
tags: ["frontend", "virtual-ip", "workflow", "tasks"]
summary: "统一工作室各入口、角色详情和视频编辑路径，以两条可复用角色的短片作为验收目标。"
related_paths:
  - ai-pic-frontend/src/app
  - ai-pic-frontend/src/components
  - ai-pic-frontend/src/hooks
  - ai-pic-frontend/tests
  - scripts/harness/scenarios.py
  - tasks.md
---

## User Prompt

- 看一下这个项目还能不能救
- 先进行整体的 UI 重新排版，让项目可用，然后按照虚拟 IP 工作室重新规范 task ，发 PR
- 注意 UI 要改完全，不要只改一个入口页面，后面还是一些乱七八糟的东西
- 注意整体 UI 链路的合理性，交互的链续性，不要有冗余的页面 组件 之前很多详情页有好几个不同的入口都不同

## Goals

- 工作台、搜索、项目、角色、任务和画布共享对象地址及返回逻辑。短片优先，系列保留分集路径。
- 以可重复制作和交付为目标，分别记录代码实现、浏览器验收和成片质量。

## Changes

- 更新共享导航、工作台、表单与弹窗，覆盖认证、管理、场景、角色、项目、记忆、画布和任务页面。移除诊断页内置凭据及令牌展示，旧设置入口回到用户管理。
- 角色卡和搜索进入同一角色详情，图片旧址定位形象区。新建和编辑共享音色选择逻辑，取消恢复字段。从角色新建视频带入角色 ID。
- 单条视频直接续作。剧集和剧本旧址转入统一工作区，删除旧剧本详情、重复导航和相应 hooks。标签切换、画布与任务保留可用的剧本和镜头上下文。文本下载使用真实 TXT 格式。
- 增加跨入口回归，更新既有断言及浏览器场景。Next 生产构建检查应用和路由类型，测试代码仍由根 tsconfig 单独检查。更新中英文介绍、前端约定和唯一看板 tasks.md。

## Validation

- 基线 `assessment-20261212T061739Z` 在隔离 SQLite、mock provider 和直接调用渲染服务的条件下复现升级、素材读取和音频问题。后端筛选测试 3789 通过、2 失败，涉及剧本对白回退及故事解析器导出。本次未改后端，未调用付费服务。
- `artifacts/runs/studio-ui-20261212/` 留存本地日志。npm registry 解析失败且离线缓存缺少锁定版本。前端使用 Node 22.20.0、Next 16.3.4 和本机缓存依赖在隔离目录运行，未修改锁文件。
- `npm run lint` 0 错误、3 个既有警告。`npm run build` 默认 Turbopack 在本地端口绑定时 EPERM，`npm run build -- --webpack` 通过应用类型检查及 22 个页面的构建。包含全部旧测试的类型检查仍有遗留问题。
- `npm run test` 被 tsx IPC 管道权限阻断。改用 `node --import tsx --test --test-concurrency=4` 跑全量时 164 项通过，78 个文件因缺少 @testing-library/react 或 jsdom 无法加载。单跑可加载子集 164 项通过，含 8 项跨入口、状态和服务端渲染检查。
- `python -m pytest -q tests/harness` 13 项通过。`python scripts/check_repo_docs.py`、仓库契约 diff 和 audit 已执行，审计仍有 168 个超限文件。
- 隔离副本执行 `scripts/harness/bootstrap_worktree.sh --mode lite --no-start` 成功。doctor 无法连接本地服务。Chrome DevTools 9222 探测返回 404。Playwright 独立启动 Chromium 遇到 Mach 端口权限错误。`browser_flow.py --scenario login_smoke` 在 http://localhost:9297/login 无法启动，驱动缺失依赖，Selenium 也无法绑定端口。没有可用的截图、控制台和网络证据，未通过登录或业务浏览器验收。
- `BUILD_PUSH=false BUILD_PLATFORMS=linux/amd64 ./docker/build_prod_images.sh` 访问 Docker socket 被拒，镜像未构建。
- `pre-commit run --all-files` 在独立副本未通过。Ruff、isort 和 Prettier 触及历史文件，随后触发旧日志未暂存检查及布局文件行数告警。后端 quick gate 3388 通过、65 跳过、2 个同基线的失败。未带入历史自动修改。已简化布局选择逻辑并按仓库版本格式化本次文件，在干净副本对暂存差异执行 `pre-commit run` 全部适用检查通过，含文档、契约、日志、格式及前端 lint。

## Next Steps

- 按 tasks.md 的 IP-01 在桌面与 390px 真浏览器验收角色到新建视频、旧地址、任务与画布返回、编辑和刷新。
- 在副本修复 SQLite 升级与启动回退后，再联调素材、音轨、候选替换及两条短片的交付。保留旧库，未执行有清库风险的启动脚本。

## Linked Commits

- 同一提交 `feat(studio): unify virtual IP editing and prioritize short video delivery`。

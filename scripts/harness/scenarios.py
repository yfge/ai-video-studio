#!/usr/bin/env python3
"""Scenario registry for browser and golden-path harness flows."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class BrowserScenario:
    name: str
    path: str
    requires_auth: bool
    required_text: str
    notes: str


@dataclass(frozen=True)
class GoldenPathScenario:
    name: str
    description: str
    requires_auth: bool
    notes: str
    requires_script_id: bool = False
    requires_virtual_ip_id: bool = False
    legacy_aliases: tuple[str, ...] = field(default_factory=tuple)


BROWSER_SCENARIOS: dict[str, BrowserScenario] = {
    "login_smoke": BrowserScenario(
        name="login_smoke",
        path="/login",
        requires_auth=False,
        required_text="登录",
        notes="Validate the login form renders without blocking console or network errors.",
    ),
    "register_smoke": BrowserScenario(
        name="register_smoke",
        path="/register",
        requires_auth=False,
        required_text="注册",
        notes="Validate the unified operator registration form renders.",
    ),
    "test_auth_smoke": BrowserScenario(
        name="test_auth_smoke",
        path="/test-auth",
        requires_auth=False,
        required_text="认证诊断",
        notes="Open the diagnostic auth page and capture console evidence.",
    ),
    "admin_users_smoke": BrowserScenario(
        name="admin_users_smoke",
        path="/admin/users",
        requires_auth=True,
        required_text="用户管理",
        notes="Open the admin user management console.",
    ),
    "admin_stats_smoke": BrowserScenario(
        name="admin_stats_smoke",
        path="/admin/stats",
        requires_auth=True,
        required_text="统计数据",
        notes="Open the admin statistics console.",
    ),
    "admin_settings_smoke": BrowserScenario(
        name="admin_settings_smoke",
        path="/admin/settings",
        requires_auth=True,
        required_text="用户管理",
        notes="Verify the legacy settings route opens user management.",
    ),
    "virtual_ip_image_generation_smoke": BrowserScenario(
        name="virtual_ip_image_generation_smoke",
        path="/virtual-ip/{virtual_ip_id}/images",
        requires_auth=True,
        required_text="角色形象",
        notes="Open the Virtual IP image workspace and capture the request path evidence.",
    ),
    "virtual_ip_list_smoke": BrowserScenario(
        name="virtual_ip_list_smoke",
        path="/virtual-ip",
        requires_auth=True,
        required_text="角色库",
        notes="Open the IP-centered asset entrypoint and capture migration-state evidence.",
    ),
    "virtual_ip_detail_smoke": BrowserScenario(
        name="virtual_ip_detail_smoke",
        path="/virtual-ip/{virtual_ip_id}",
        requires_auth=True,
        required_text="角色详情",
        notes="Open the IP detail operator workspace and capture readiness evidence.",
    ),
    "environment_asset_smoke": BrowserScenario(
        name="environment_asset_smoke",
        path="/environments",
        requires_auth=True,
        required_text="场景环境",
        notes="Open the environment asset entrypoint and capture IP-link evidence.",
    ),
    "environment_migration_smoke": BrowserScenario(
        name="environment_migration_smoke",
        path="/environments",
        requires_auth=True,
        required_text="场景环境",
        notes="Legacy alias for the environment asset entrypoint.",
    ),
    "environment_detail_smoke": BrowserScenario(
        name="environment_detail_smoke",
        path="/environments/{environment_id}",
        requires_auth=True,
        required_text="环境详情",
        notes="Open the environment detail generation workspace and capture IP-link evidence.",
    ),
    "workbench_smoke": BrowserScenario(
        name="workbench_smoke",
        path="/",
        requires_auth=True,
        required_text="新建视频",
        notes="Open the authenticated operator workbench and capture dashboard readiness.",
    ),
    "canvas_smoke": BrowserScenario(
        name="canvas_smoke",
        path="/canvas",
        requires_auth=True,
        required_text="创作画布",
        notes="Open the infinite production canvas and capture operator readiness.",
    ),
    "story_master_detail_smoke": BrowserScenario(
        name="story_master_detail_smoke",
        path="/stories",
        requires_auth=True,
        required_text="项目列表",
        notes="Open the story master-detail production view and capture list/detail readiness.",
    ),
    "story_novel_v5_consistency_smoke": BrowserScenario(
        name="story_novel_v5_consistency_smoke",
        path="/stories/{story_id}",
        requires_auth=True,
        required_text="一致性模型",
        notes="Open a Story with a V5 Revision and capture its read-only schema and chapter-quality panel.",
    ),
    "episode_timeline_smoke": BrowserScenario(
        name="episode_timeline_smoke",
        path="/episodes/{episode_id}/workspace?tab=timeline",
        requires_auth=True,
        required_text="时间轴",
        notes="Open the canonical episode workspace timeline tab and capture readiness.",
    ),
    "episode_script_generation_form_smoke": BrowserScenario(
        name="episode_script_generation_form_smoke",
        path="/episodes/{episode_id}/workspace?tab=script",
        requires_auth=True,
        required_text="重新生成剧本",
        notes="Open the episode script tab and confirm unified script workspace controls render.",
    ),
    "script_detail_smoke": BrowserScenario(
        name="script_detail_smoke",
        path="/scripts/{script_id}",
        requires_auth=True,
        required_text="重新生成剧本",
        notes="Verify that old script links resolve to the episode script editor.",
    ),
    "episode_workspace_storyboard_smoke": BrowserScenario(
        name="episode_workspace_storyboard_smoke",
        path="/episodes/{episode_id}/workspace?tab=storyboard",
        requires_auth=True,
        required_text="宫格故事板",
        notes="Open the workspace storyboard support view; the legacy direct storyboard route is intentionally not used.",
    ),
    "task_details_trace_smoke": BrowserScenario(
        name="task_details_trace_smoke",
        path="/tasks",
        requires_auth=True,
        required_text="任务",
        notes="Open the task list so run_id/request_id/task_id evidence can be correlated.",
    ),
}


GOLDEN_PATH_SCENARIOS: dict[str, GoldenPathScenario] = {
    "mock_smoke": GoldenPathScenario(
        name="mock_smoke",
        description="Health-check the lite stack and artifact pipeline in mock mode.",
        requires_auth=False,
        notes="Verifies the backend health endpoint and artifact plumbing.",
    ),
    "auth_login_and_me": GoldenPathScenario(
        name="auth_login_and_me",
        description="Authenticate through the API and validate the current operator identity.",
        requires_auth=True,
        notes="Captures request-id and run-id headers across login and /auth/me.",
        legacy_aliases=("operator_smoke",),
    ),
    "task_traceability": GoldenPathScenario(
        name="task_traceability",
        description="List tasks after login and capture headers and task list reachability.",
        requires_auth=True,
        notes="Confirms authenticated task access and request trace headers.",
    ),
    "virtual_ip_image_generation_real_or_mock": GoldenPathScenario(
        name="virtual_ip_image_generation_real_or_mock",
        description="Generate a virtual IP image through the sync API path in real or mock mode.",
        requires_auth=True,
        notes="Uses the configured Virtual IP id and asserts the returned image metadata.",
        requires_virtual_ip_id=True,
    ),
    "episode_timeline_generation": GoldenPathScenario(
        name="episode_timeline_generation",
        description="Queue the timeline pipeline and track the resulting task until completion.",
        requires_auth=True,
        notes="Asserts task creation and completion for the timeline pipeline.",
        requires_script_id=True,
    ),
    "timeline_export_end_to_end": GoldenPathScenario(
        name="timeline_export_end_to_end",
        description="Queue the timeline pipeline, render the latest Timeline, and require output_asset.",
        requires_auth=True,
        notes="Treats missing render output_asset as a contract failure, even if the timeline task completed.",
        requires_script_id=True,
        legacy_aliases=("timeline_export_regression",),
    ),
}


for scenario in list(GOLDEN_PATH_SCENARIOS.values()):
    for alias in scenario.legacy_aliases:
        GOLDEN_PATH_SCENARIOS[alias] = scenario

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { renderToStaticMarkup as render } from "react-dom/server";
import {
  isActivePage,
  studioResults,
} from "../src/components/shared/operator/studioNavigation";
import { taskDestination } from "../src/components/features/tasks/taskDestination";
import { StoryEpisodeProductionRow } from "../src/components/features/stories/StoryEpisodeProductionRow";
import { StoryProjectCard } from "../src/components/features/stories/StoryProjectCard";
import { SingleVideoProjectModal } from "../src/components/features/stories/SingleVideoProjectModal";
import {
  RecentProjects,
  StudioTasks,
} from "../src/components/features/workbench/WorkbenchDashboardParts";
import { CharacterPortrait } from "../src/components/features/virtual-ip/CharacterPortrait";
import { WorkspaceNavigation } from "../src/components/features/episode/WorkspaceNavigation";
import { useEpisodeWorkspaceUrlState } from "../src/hooks/episode/useEpisodeWorkspaceUrlState";
import { scriptWorkspaceHref } from "../src/utils/routes";
import { projectHref } from "../src/utils/singleVideoProject";
import type {
  Episode,
  Story,
  Script,
  VirtualIP,
  WorkbenchSummary,
  WorkbenchTask,
} from "../src/utils/api/types";

const story = {
  id: 1,
  business_id: "s1",
  title: "冬日来信",
  genre: "drama",
  status: "draft",
  updated_at: "2026-12-12T00:00:00Z",
} as Story;
const video = {
  ...story,
  extra_metadata: {
    creation_mode: "single_video",
    episode_id: 12,
    script_task_id: 91,
    brief: { duration_seconds: 30 },
  },
};
const role = {
  id: 5,
  business_id: "ip5",
  name: "北辰",
  tags: ["冬日"],
} as VirtualIP;
const episode = {
  id: 12,
  business_id: "e12",
  title: "初遇",
  episode_number: 2,
} as Episode;
const script = { id: 42, episode_id: 12, episode_business_id: "e12" } as Script;
const task = {
  id: 91,
  business_id: "task-91",
  status: "processing",
  task_type: "script_generation",
} as const;
const urls = (html: string) =>
  Array.from(html.matchAll(/href="([^"]*)"/g), (m) =>
    m[1].replaceAll("&amp;", "&"),
  );

describe("studio routes", () => {
  it("resolves names and tags to the same profile as the portrait", () => {
    assert.deepEqual(urls(render(<CharacterPortrait ip={role} />)), [
      "/virtual-ip/ip5",
    ]);
    for (const query of ["北辰", " 冬日 "])
      assert.equal(studioResults(query, [role], [])[0].href, "/virtual-ip/ip5");
    assert.ok(isActivePage("/virtual-ip/ip5/memories", "/virtual-ip"));
    assert.ok(!isActivePage("/virtual-ips", "/virtual-ip"));
  });
  it("shares exactly one destination between a card and search for every project kind", () => {
    for (const item of [
      story,
      { ...story, workflow_mode: "novel_adaptation_v1" as const },
      video,
    ]) {
      const html = render(
        <StoryProjectCard story={item} onDelete={() => {}} />,
      );
      assert.deepEqual(urls(html), [
        studioResults(item.title, [], [item])[0].href,
      ]);
      if (item === video) assert.match(html, /30 秒/);
    }
    assert.equal(projectHref(story), "/stories/s1");
    assert.equal(
      projectHref({
        ...video,
        extra_metadata: { creation_mode: "single_video" },
      }),
      "/stories/s1",
    );
  });
  it("preserves script focus for legacy script URLs and clip context on task returns", () => {
    assert.equal(
      scriptWorkspaceHref(script, "a/b"),
      "/episodes/e12/workspace?tab=script&scriptId=42&clipId=a%2Fb",
    );
    assert.equal(
      taskDestination({
        ...task,
        task_type: "video_generation",
        result_context: { episode_id: 12, script_id: 42, clip_id: "a/b" },
      }),
      "/episodes/12/workspace?tab=timeline&scriptId=42&clipId=a%2Fb",
    );
    assert.ok(isActivePage("/episodes/12/workspace", "/stories"));
    assert.ok(isActivePage("/scripts/42", "/stories"));
  });
  it("does not replay old tasks on reopening a video that has a script", () => {
    const params = new URL(projectHref(video), "https://example.org")
      .searchParams;
    function Probe({ ready }: { ready: boolean }) {
      const state = useEpisodeWorkspaceUrlState(params, ready);
      return <span>{state.initialTab + "/" + state.initialScriptTaskId}</span>;
    }
    assert.equal(render(<Probe ready={false} />), "<span>script/91</span>");
    assert.equal(render(<Probe ready />), "<span>timeline/null</span>");
    params.delete("resume");
    assert.equal(render(<Probe ready />), "<span>script/91</span>");
  });
  it("uses the same stage and script in the workbench and episode list", () => {
    for (const ready of [true, false]) {
      const recent = [
        {
          episode_id: 12,
          episode_business_id: "e12",
          episode_number: 2,
          script_ready: ready,
          latest_script_id: ready ? 42 : null,
          updated_at: story.updated_at,
        },
      ] as WorkbenchSummary["recent_episodes"];
      const list = render(
        <StoryEpisodeProductionRow
          episode={episode}
          script={ready ? script : undefined}
          timelineReady={false}
          storyboardReady={false}
        />,
      );
      const href = ready
        ? "/episodes/e12/workspace?tab=timeline&scriptId=42"
        : "/episodes/e12/workspace?tab=script";
      assert.deepEqual(urls(list), [href]);
      assert.ok(
        urls(render(<RecentProjects episodes={recent} />)).includes(href),
      );
    }
  });
  it("does not interpret arbitrary task parameters as links", () => {
    assert.equal(
      taskDestination({
        ...task,
        parameters: { episode_id: "-1", url: "https://example.org" },
      }),
      null,
    );
    assert.equal(
      taskDestination({ ...task, parameters: { episode_id: 12 } }),
      "/episodes/12/workspace?tab=script&taskId=91",
    );
    assert.equal(
      taskDestination({
        ...task,
        task_type: "virtual_ip_image_generation",
        parameters: { virtual_ip_id: 5 },
      }),
      "/virtual-ip/5#ip-images",
    );
    assert.equal(
      taskDestination({
        ...task,
        parameters: { kind: "production_canvas_run" },
      }),
      "/canvas?run_id=task-91",
    );
    assert.ok(
      urls(
        render(
          <StudioTasks tasks={[{ ...task, title: "测试" } as WorkbenchTask]} />,
        ),
      ).includes("/tasks?task_id=91"),
    );
  });
  it("preselects the role in one video form and blocks an unavailable role", () => {
    const props = {
      open: true,
      initialRole: "5",
      onClose: () => {},
      onCreated: () => {},
    };
    const html = render(<SingleVideoProjectModal {...props} roles={[role]} />);
    assert.match(html, /value="5" selected="">北辰/);
    assert.equal((html.match(/<form /g) || []).length, 1);
    assert.match(
      render(<SingleVideoProjectModal {...props} />),
      /<button type="submit"[^>]*disabled/,
    );
  });
  it("exposes the active editor and switch targets without a hidden menu", () => {
    const nav = render(
      <WorkspaceNavigation active="script" select={() => {}} back={() => {}} />,
    );
    assert.equal((nav.match(/aria-current="page"/g) || []).length, 1);
    for (const label of ["剧本", "分镜", "选角", "时间轴", "返回"])
      assert.ok(nav.includes(label));
  });
});

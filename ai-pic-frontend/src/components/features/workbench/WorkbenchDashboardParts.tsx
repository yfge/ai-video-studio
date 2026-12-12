import Link from "next/link";
import {
  OperatorPanel,
  ProgressBar,
  StatusPill,
  taskStatusTone,
} from "@/components/shared";
import type { WorkbenchSummary, WorkbenchTask } from "@/utils/api/types";
import { episodeWorkspaceHref } from "@/utils/routes";

const taskLabels = {
  pending: "排队中",
  processing: "生成中",
  completed: "已完成",
  failed: "失败",
  cancelled: "已取消",
};
type Episodes = WorkbenchSummary["recent_episodes"];

export function ViewAll({ href, label }: { href: string; label: string }) {
  return (
    <Link
      href={href}
      aria-label={"查看全部" + label}
      className="inline-flex items-center gap-1 text-sm font-medium text-blue-700 hover:underline"
    >
      查看全部 <span aria-hidden="true">›</span>
    </Link>
  );
}

function PanelHeading({ title, href }: { title: string; href: string }) {
  return (
    <div className="flex items-center justify-between border-b border-gray-200 py-4">
      <h2 className="text-xl font-semibold">{title}</h2>
      <ViewAll href={href} label={title === "继续制作" ? "视频项目" : "任务"} />
    </div>
  );
}

function EpisodeRow({ item }: { item: Episodes[number] }) {
  const tab = item.script_ready || item.timeline_ready ? "timeline" : "script";
  const date = new Date(item.updated_at);
  return (
    <Link
      className="flex min-h-18 items-center gap-3 py-3 hover:bg-blue-50 sm:gap-4"
      href={episodeWorkspaceHref(item.episode_business_id || item.episode_id, {
        tab,
        scriptId: item.latest_script_id,
      })}
    >
      <span
        aria-hidden="true"
        className="hidden items-center gap-1 rounded-md bg-blue-50 px-2 py-2 font-mono text-xs font-medium text-blue-700 sm:flex"
      >
        <svg
          className="size-4"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.4"
        >
          <rect x="1" y="3" width="18" height="14" rx="2" />
          <path d="M5 3v14M15 3v14M1 8h4m10 0h4M1 12h4m10 0h4" />
        </svg>
        E{String(item.episode_number).padStart(2, "0")}
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold">{item.story_title}</div>
        <div className="mt-1 truncate text-xs text-slate-500">
          第 {item.episode_number} 集 · {item.episode_title}
        </div>
      </div>
      <StatusPill tone={item.timeline_ready ? "green" : "blue"}>
        {item.current_stage_label}
      </StatusPill>
      <time
        dateTime={item.updated_at}
        className="hidden text-xs text-slate-500 tabular-nums min-[660px]:inline"
      >
        {date.toLocaleString("zh-CN", {
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
        })}
      </time>
      <span className="text-xl text-slate-500" aria-hidden="true">
        ›
      </span>
    </Link>
  );
}

export function RecentProjects({ episodes }: { episodes: Episodes }) {
  return (
    <OperatorPanel className="px-4">
      <PanelHeading title="继续制作" href="/stories" />
      <div className="divide-y divide-gray-100">
        {episodes.map((item) => (
          <EpisodeRow key={item.episode_id} item={item} />
        ))}
        {!episodes.length && (
          <p className="py-8 text-sm text-slate-500">
            暂无可继续制作的视频。
            <Link className="text-blue-700" href="/stories?create=video">
              创建第一个项目
            </Link>
          </p>
        )}
      </div>
    </OperatorPanel>
  );
}

function TaskRow({ task }: { task: WorkbenchTask }) {
  const progress = Math.max(0, Math.min(100, task.progress || 0));
  const running = task.status === "processing" || task.status === "pending";
  return (
    <Link
      href={"/tasks?task_id=" + task.id}
      className="flex min-h-18 items-center gap-4 py-3 hover:bg-blue-50"
    >
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-medium">{task.title}</div>
        {running ? (
          <div className="mt-1 flex items-center gap-2 text-xs text-slate-500">
            <ProgressBar value={progress} />
            {progress}%
          </div>
        ) : (
          <p className="mt-1 truncate text-xs text-slate-500">
            {task.status === "failed"
              ? "查看失败原因"
              : task.progress_detail || "任务 #" + task.id}
          </p>
        )}
      </div>
      <StatusPill tone={taskStatusTone(task.status)}>
        {taskLabels[task.status] || task.status}
      </StatusPill>
    </Link>
  );
}

export function StudioTasks({ tasks }: { tasks: WorkbenchTask[] }) {
  return (
    <OperatorPanel className="px-4">
      <PanelHeading title="任务队列" href="/tasks" />
      <div className="divide-y divide-gray-100">
        {tasks.map((task) => (
          <TaskRow key={task.id} task={task} />
        ))}
        {!tasks.length && (
          <p className="py-8 text-sm text-slate-500">
            暂无任务，生成进度会显示在这里。
          </p>
        )}
      </div>
    </OperatorPanel>
  );
}

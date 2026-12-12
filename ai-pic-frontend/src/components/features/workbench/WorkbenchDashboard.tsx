"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  OperatorShell,
  OperatorState,
  operatorButtonClass,
} from "@/components/shared";
import { useWorkbenchSummary } from "@/hooks/useWorkbenchSummary";
import { virtualIPAPI } from "@/utils/api/endpoints";
import type { VirtualIP } from "@/utils/api/types";
import { CharacterPortrait } from "../virtual-ip/CharacterPortrait";
import {
  RecentProjects,
  StudioTasks,
  ViewAll,
} from "./WorkbenchDashboardParts";

function CharacterShelf() {
  const [roles, setRoles] = useState<VirtualIP[]>();
  const [error, setError] = useState(false);
  const load = useCallback(async () => {
    setError(false);
    try {
      const res = await virtualIPAPI.getVirtualIPs({ limit: 5 });
      if (!res.success || !res.data) throw new Error();
      setRoles(res.data);
    } catch {
      setError(true);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  if (error)
    return (
      <OperatorState
        title="角色加载失败"
        tone="red"
        action={
          <button className={operatorButtonClass()} onClick={() => void load()}>
            重新加载角色
          </button>
        }
      />
    );
  if (!roles)
    return (
      <div
        aria-label="正在加载角色"
        role="status"
        className="h-48 animate-pulse rounded-xl bg-slate-200"
      />
    );
  if (!roles.length)
    return (
      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-dashed border-blue-200 bg-white p-6">
        <div className="grid size-14 place-items-center rounded-full bg-blue-50 text-blue-600">
          <svg
            viewBox="0 0 24 24"
            className="size-7"
            stroke="currentColor"
            strokeWidth="1.5"
            fill="none"
            aria-hidden="true"
          >
            <circle cx="10" cy="8" r="4" />
            <path d="M3 21a7 7 0 0 1 14 0m3-13v6m-3-3h6" />
          </svg>
        </div>
        <div>
          <h3 className="font-semibold">还没有虚拟角色</h3>
          <p className="mt-1 text-sm text-slate-500">
            创建角色后，可在不同视频中沿用形象与声音。也可以先做一条独立视频。
          </p>
        </div>
      </div>
    );
  return (
    <div className="grid auto-cols-[43%] grid-flow-col gap-3 overflow-x-auto pb-1 sm:auto-cols-[28%] md:grid-flow-row md:grid-cols-5 md:overflow-visible">
      {roles.slice(0, 5).map((ip) => (
        <CharacterPortrait key={ip.business_id} ip={ip} />
      ))}
    </div>
  );
}

function WorkbenchActivity() {
  const { summary, loading, error, refresh } = useWorkbenchSummary();
  if (loading) return <OperatorState title="正在加载项目和任务…" />;
  if (error || !summary)
    return (
      <OperatorState
        title={error || "工作台加载失败"}
        tone="red"
        action={
          <button
            onClick={() => void refresh()}
            className={operatorButtonClass()}
          >
            重试
          </button>
        }
      />
    );
  return (
    <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1.65fr)_minmax(340px,1fr)]">
      <RecentProjects episodes={summary.recent_episodes} />
      <StudioTasks tasks={summary.task_queue} />
    </div>
  );
}

export function WorkbenchDashboard() {
  return (
    <OperatorShell title="工作台">
      <div className="mx-auto max-w-[1440px] space-y-6 py-2 lg:px-1">
        <section aria-label="虚拟角色">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-4">
              <h2 className="text-2xl font-bold tracking-tight">虚拟角色</h2>
              <ViewAll href="/virtual-ip" label="虚拟角色" />
            </div>
            <div className="flex gap-3">
              <Link
                href="/virtual-ip?create=role"
                className={operatorButtonClass(
                  "secondary",
                  "h-10! px-5! text-sm!",
                )}
              >
                新建角色
              </Link>
              <Link
                href="/stories?create=video"
                className={operatorButtonClass(
                  "primary",
                  "h-10! px-5! text-sm!",
                )}
              >
                <span aria-hidden="true" className="text-xl">
                  +
                </span>
                新建视频
              </Link>
            </div>
          </div>
          <CharacterShelf />
        </section>
        <WorkbenchActivity />
      </div>
    </OperatorShell>
  );
}

"use client";

import { useState } from "react";
import Link from "next/link";
import { StatusPill, operatorButtonClass } from "@/components/shared";
import type { Episode, Script } from "@/utils/api/types";
import { episodeWorkspaceHref } from "@/utils/routes";

export function StoryEpisodeProductionRow({
  episode,
  script,
  timelineReady,
  storyboardReady,
}: {
  episode: Episode;
  script?: Script;
  timelineReady: boolean;
  storyboardReady: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const context = episode.memory_snapshot_evidence || {};
  const snapshots = Array.isArray(context.character_snapshots)
    ? (context.character_snapshots as Array<Record<string, unknown>>)
    : [];
  const disclosure = episode.disclosure_policy || {};
  return (
    <article className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">
            <span className="mr-3 text-blue-700">
              第 {episode.episode_number} 集
            </span>
            {episode.title}
          </h3>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {Object.entries({
              剧本: Boolean(script),
              时间轴: timelineReady,
              分镜: storyboardReady,
            }).map(([name, ready]) => (
              <StatusPill key={name} tone={ready ? "green" : "gray"}>
                {name}
                {ready ? "已就绪" : "待制作"}
              </StatusPill>
            ))}
            <button
              type="button"
              aria-expanded={expanded}
              onClick={() => setExpanded((value) => !value)}
              className="text-xs font-medium text-blue-700 hover:underline"
            >
              {expanded ? "收起依据" : "叙事依据"}
            </button>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {episode.memory_snapshot_stale ? (
            <StatusPill tone="red">记忆已过期</StatusPill>
          ) : null}
          <Link
            href={episodeWorkspaceHref(episode.business_id || episode.id, {
              tab: script ? "timeline" : "script",
              scriptId: script?.id,
            })}
            className={operatorButtonClass("primary", "whitespace-nowrap")}
          >
            {script ? "进入时间轴" : "编写剧本"}
          </Link>
        </div>
      </div>
      {expanded ? (
        <div className="mt-3 rounded-lg bg-gray-50 p-4 [overflow-wrap:anywhere]">
          <div className="grid gap-4 text-xs md:grid-cols-4">
            <Evidence title="起点记忆">
              {snapshots.length
                ? snapshots
                    .map((item) =>
                      String(item.snapshot_hash || "").slice(0, 10),
                    )
                    .join(" · ")
                : "尚未冻结"}
            </Evidence>
            <Evidence title="来源章节锚点">
              {(episode.source_chapter_refs || [])
                .map((item) => String(item.business_id || "").slice(0, 8))
                .join(" · ") || "无"}
            </Evidence>
            <Evidence title="允许 / 隐藏 / 推进">
              {count(disclosure.allowed_reveal)} / {count(disclosure.must_hide)}{" "}
              / {count(disclosure.must_advance)}
            </Evidence>
            <Evidence title="本集结束角色状态">
              {episode.character_arcs
                ? JSON.stringify(episode.character_arcs)
                : "待剧本推进"}
            </Evidence>
          </div>
          {episode.memory_snapshot_stale ? (
            <p className="mt-3 text-xs text-red-700">
              上游来源或公共记忆基线已变化；现有生产内容不会自动替换，进入
              时间轴前请复核。
            </p>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

function Evidence({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="font-semibold text-gray-700">{title}</div>
      <div className="mt-1 break-words text-gray-600">{children}</div>
    </div>
  );
}

function count(value: unknown): number {
  return Array.isArray(value) ? value.length : 0;
}

"use client";

import { useState } from "react";
import type { MvDirectionPlan, MvProduction } from "@/utils/api/endpoints";
import MvCreateAssets from "./MvCreateAssets";

const control =
  "rounded-md border border-white/10 px-2.5 py-1.5 text-xs text-zinc-200 enabled:hover:bg-white/10 disabled:opacity-40";
const copy = "text-[13px] leading-[1.7] whitespace-pre-wrap text-zinc-300";

function SettingGroup({
  title,
  items,
}: {
  title: string;
  items: MvDirectionPlan["characters"];
}) {
  return (
    <section aria-label={title}>
      <h3 className="mb-1 text-xs text-[#9eefd1]">
        {title} · {items.length}
      </h3>
      <dl className="divide-y divide-white/10">
        {items.map(({ name, prompt }) => (
          <div
            key={name}
            className="grid gap-x-3 gap-y-1 py-2 sm:grid-cols-[6rem_1fr]"
          >
            <dt className="text-[13px] leading-[1.7] font-semibold">{name}</dt>
            <dd className={copy}>{prompt}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Settings({ plan }: { plan: MvDirectionPlan }) {
  return (
    <div className="space-y-3">
      <div className="rounded-lg bg-white/5 p-3">
        <h3 className="mb-1 text-xs text-[#9eefd1]">全片视觉风格</h3>
        <p className={copy}>{plan.reference_prompt}</p>
      </div>
      <SettingGroup title="角色设定" items={plan.characters} />
      <SettingGroup title="场景设定" items={plan.scenes} />
    </div>
  );
}

function Shot({ plan, index }: { plan: MvDirectionPlan; index: number }) {
  const shot = plan.shots[index];
  const cast = shot.cast.map((i) => plan.characters[i]?.name).join("、");
  return (
    <li className="min-w-0 space-y-1.5 rounded-xl border border-white/10 bg-white/[.035] p-3">
      <h4 className="flex items-baseline gap-2 text-sm font-semibold">
        <span className="font-mono text-[13px] text-[#9eefd1]">
          {String(index + 1).padStart(2, "0")}
        </span>
        {shot.name}
      </h4>
      <p className="text-xs leading-5 text-[#9fc8bb]">
        {plan.scenes[shot.scene]?.name} · {cast || "空镜"}
      </p>
      <p className={copy}>{shot.prompt}</p>
    </li>
  );
}

function Sheets({
  plan,
  page,
  go,
}: {
  plan: MvDirectionPlan;
  page: number;
  go: (page: number) => void;
}) {
  const total = plan.shots.length;
  const start = page * 4;
  const end = Math.min(total, start + 4);
  return (
    <section aria-label="文字分镜" className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3
          aria-live="polite"
          className="text-[13px] text-zinc-300 tabular-nums"
        >
          镜头 {start + 1}–{end} / {total}
        </h3>
        <div className="flex items-center gap-2 text-xs text-zinc-400 tabular-nums">
          <button
            type="button"
            className={control}
            disabled={!page}
            onClick={() => go(page - 1)}
          >
            上一页
          </button>
          <span>
            {page + 1} / {Math.ceil(total / 4)}
          </span>
          <button
            type="button"
            className={control}
            disabled={end === total}
            onClick={() => go(page + 1)}
          >
            下一页
          </button>
        </div>
      </div>
      <ol start={start + 1} className="grid gap-2.5 sm:grid-cols-2">
        {plan.shots.slice(start, end).map((_, i) => (
          <Shot key={start + i} plan={plan} index={start + i} />
        ))}
      </ol>
    </section>
  );
}

export default function MvDirection({ task }: { task: MvProduction }) {
  const [section, select] = useState("文字分镜");
  const [page, go] = useState(0);
  const { plan } = task;
  if (!plan?.shots.length) return <MvCreateAssets task={task} />;
  const images = task.assets?.length || Number(!!task.reference_url);
  return (
    <div className="space-y-3 border-t border-white/10 pt-4">
      <div
        role="group"
        aria-label="查看制作内容"
        className="grid grid-cols-3 gap-1 rounded-xl bg-black/25 p-1"
      >
        {["文字分镜", "角色与场景", "已生成图片"].map((name) => (
          <button
            type="button"
            key={name}
            aria-pressed={section === name}
            onClick={() => select(name)}
            className="rounded-lg px-1 py-2 text-xs font-medium text-zinc-400 hover:text-white aria-pressed:bg-[#28483e] aria-pressed:text-[#a4f6d3] sm:text-[13px]"
          >
            {name}
            {name === "已生成图片" && (
              <span className="ml-1 tabular-nums">{images}</span>
            )}
          </button>
        ))}
      </div>
      {section === "文字分镜" && (
        <Sheets
          plan={plan}
          page={Math.min(page, Math.ceil(plan.shots.length / 4) - 1)}
          go={go}
        />
      )}
      {section === "角色与场景" && <Settings plan={plan} />}
      {section === "已生成图片" &&
        (images ? (
          <MvCreateAssets task={task} />
        ) : (
          <p className="py-6 text-center text-sm text-zinc-400">
            暂无图片，可先查看文字分镜和角色、场景设定。
          </p>
        ))}
    </div>
  );
}

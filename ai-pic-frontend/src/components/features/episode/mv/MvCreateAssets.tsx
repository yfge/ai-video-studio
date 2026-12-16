import { useEffect, useRef, useState } from "react";
import { useMvReference } from "@/components/shared/MvReferenceImage";
import type { MvProduction } from "@/utils/api/endpoints";

type Asset = NonNullable<MvProduction["assets"]>[number];

function Enlargement({
  url,
  name,
  close,
}: {
  url: string;
  name: string;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={name}
      className="m-auto w-[min(94vw,1450px)] overflow-hidden rounded-xl border border-white/15 bg-[#0d1113] text-white shadow-2xl backdrop:bg-black/85"
      onClose={(event) => {
        event.stopPropagation();
        close();
      }}
    >
      <div className="flex items-center justify-between gap-3 px-4 py-2">
        <strong className="truncate text-sm">{name}</strong>
        <button
          type="button"
          className="size-8 shrink-0 rounded-lg text-xl text-zinc-300 hover:bg-white/10"
          aria-label="关闭大图"
          onClick={() => ref.current?.close()}
        >
          ×
        </button>
      </div>
      <div
        role="img"
        aria-label={name}
        className="h-[min(77dvh,75vw)] min-h-[42dvh] bg-black bg-contain bg-center bg-no-repeat"
        style={{ backgroundImage: `url("${url}")` }}
      />
    </dialog>
  );
}

function Thumbnail({ name, path }: { name: string; path: string }) {
  const { url, retry } = useMvReference(path);
  const [full, show] = useState(false);
  const failed = url === "";
  return (
    <div className="min-w-0">
      <button
        type="button"
        aria-label={(failed ? "重新加载" : "放大") + name}
        disabled={url === undefined}
        aria-haspopup={failed ? undefined : "dialog"}
        onClick={() => {
          if (failed) retry();
          else show(true);
        }}
        className="block w-full rounded-lg border border-white/10 bg-black/25 text-left hover:border-[#91edc8] enabled:cursor-zoom-in"
      >
        <span
          className="grid aspect-video w-full place-items-center rounded-t-lg bg-black/50 bg-contain bg-center bg-no-repeat text-xs text-zinc-400"
          style={url ? { backgroundImage: `url("${url}")` } : undefined}
        >
          {!url && (failed ? "重新加载" : "加载中…")}
        </span>
        <span
          className="block truncate px-2 py-1.5 text-xs text-zinc-300"
          title={name}
        >
          {name}
        </span>
      </button>
      {full && url && (
        <Enlargement name={name} url={url} close={() => show(false)} />
      )}
    </div>
  );
}

function Group({ title, items }: { title: string; items: Asset[] }) {
  const [expanded, setExpanded] = useState(false);
  if (!items.length) return null;
  return (
    <section aria-label={title} className="space-y-2">
      <div className="flex items-center gap-2">
        <h3 className="text-[13px] font-medium">{title}</h3>
        <span className="text-xs text-zinc-400">{items.length}</span>
        {items.length > 6 && (
          <button
            type="button"
            className="ml-auto text-xs text-[#98ebcd]"
            aria-expanded={expanded}
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? "收起" : "查看全部"}
          </button>
        )}
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {(expanded ? items : items.slice(0, 6)).map((item) => (
          <Thumbnail key={item.url} path={item.url} name={item.name} />
        ))}
      </div>
    </section>
  );
}

export default function MvCreateAssets({ task }: { task: MvProduction }) {
  if (!task.assets?.length)
    return task.reference_url ? (
      <Thumbnail
        key={task.reference_url}
        name="分镜参考图"
        path={task.reference_url}
      />
    ) : null;
  const byKind = (kind: Asset["kind"]) =>
    task.assets!.filter((item) => item.kind === kind);
  return (
    <div className="space-y-4 border-t border-white/10 pt-4">
      <Group title="角色" items={byKind("character")} />
      <Group title="场景" items={byKind("scene")} />
      <Group title="分镜宫格" items={byKind("grid")} />
    </div>
  );
}

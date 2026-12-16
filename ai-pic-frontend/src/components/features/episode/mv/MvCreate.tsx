"use client";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import MvCreateForm, { secondary } from "./MvCreateForm";
import MvCreateProgress, { progressLabel } from "./MvCreateProgress";
import {
  useMvCreateTask,
  type MvCreateProps,
  type MvCreateState,
} from "./MvCreateTask";

type Mode = "new" | "progress";
const blank = { title: "", lyrics: "", brief: "", music_prompt: "" };

function Entry({
  state,
  current,
  scriptId,
  open,
}: {
  state: MvCreateState;
  current?: number;
  scriptId: number | null;
  open: (mode: Mode) => void;
}) {
  const { task, syncError, active } = state;
  const reviewing =
    task?.status === "completed" && task.timeline_id === current;
  const showStatus =
    task && (!reviewing || task.assets?.length || task.reference_url);
  return (
    <>
      {(syncError || showStatus) && (
        <button
          type="button"
          aria-haspopup="dialog"
          className="max-w-full truncate rounded-lg bg-[#213933] px-2.5 py-1.5 text-xs text-[#9ee9cc] hover:bg-[#28443b]"
          onClick={() => open("progress")}
        >
          <span aria-live="polite">
            {syncError
              ? "状态未同步"
              : reviewing
              ? "制作素材"
              : task && progressLabel(task)}
          </span>
        </button>
      )}
      <button
        type="button"
        className="inline-flex h-[34px] shrink-0 items-center gap-1.5 rounded-lg border border-[#83d6ba75] bg-[#17362e] px-3 text-[13px] font-semibold text-[#a4f6d3] hover:bg-[#24493e] disabled:opacity-50"
        aria-haspopup="dialog"
        disabled={!scriptId}
        title={
          !scriptId ? "请先选择剧本" : "使用歌词、创意与音乐风格生成新作品"
        }
        onClick={() => open(active ? "progress" : "new")}
      >
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M9 17V6l12-3v11M9 10l12-3" />
          <ellipse cx="5.5" cy="17" rx="3.5" ry="3" />
          <ellipse cx="17.5" cy="14" rx="3.5" ry="3" />
        </svg>
        从歌词生成 MV
      </button>
    </>
  );
}

function Dialog({
  children,
  state,
  progress,
  close,
}: {
  children: ReactNode;
  state: MvCreateState;
  progress: boolean;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const title = useId();
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  const saving = state.request === "saving";
  return (
    <dialog
      ref={ref}
      aria-labelledby={title}
      onCancel={(event) => {
        if (saving) event.preventDefault();
      }}
      onClose={close}
      className="m-auto max-h-[92dvh] w-[min(660px,94vw)] space-y-4 overflow-y-auto rounded-2xl border border-white/10 bg-[#111918] p-4 text-white shadow-2xl backdrop:bg-black/65 sm:p-6 [color-scheme:dark] [overflow-wrap:anywhere]"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h2 id={title} className="mr-auto text-xl font-semibold">
          {progress ? "MV 生成进度" : "从歌词生成 MV"}
        </h2>
        {(progress || state.syncError) && (
          <button
            type="button"
            className={secondary}
            onClick={() => void state.refresh()}
            disabled={state.request !== "idle" || state.opening}
          >
            {state.request === "reading" ? "同步中…" : "刷新状态"}
          </button>
        )}
        <button
          type="button"
          aria-label="关闭"
          disabled={saving}
          className="size-8 rounded-lg text-xl text-zinc-400 hover:bg-white/10"
          onClick={() => ref.current?.close()}
        >
          ×
        </button>
      </div>
      {state.syncError && (
        <p className="text-sm text-rose-300" role="alert">
          {state.syncError}
        </p>
      )}
      {children}
    </dialog>
  );
}

export default function MvCreate(props: MvCreateProps) {
  const [mode, open] = useState<Mode>();
  const [draft, update] = useState(blank);
  const close = () => open(undefined);
  const state = useMvCreateTask({
    ...props,
    onSelect: (timeline) => {
      close();
      props.onSelect(timeline);
    },
  });
  const progress = !!state.task && (mode === "progress" || state.active);
  async function create() {
    if (await state.submit(draft)) {
      update(blank);
      open("progress");
    }
  }
  return (
    <>
      <Entry
        state={state}
        current={props.selectedId}
        scriptId={props.scriptId}
        open={open}
      />
      {mode && (
        <Dialog state={state} progress={progress} close={close}>
          {progress ? (
            <MvCreateProgress
              state={state}
              current={props.selectedId}
              compose={() => {
                update(blank);
                open("new");
              }}
              close={close}
            />
          ) : (
            <MvCreateForm
              draft={draft}
              update={update}
              submit={create}
              cancel={close}
              error={state.writeError}
              saving={state.request === "saving"}
              disabled={
                state.request !== "idle" || state.opening || !!state.syncError
              }
            />
          )}
        </Dialog>
      )}
    </>
  );
}

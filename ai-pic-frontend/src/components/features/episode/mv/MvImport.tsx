"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { timelineAPI } from "@/utils/api/endpoints";
import type { TimelineResponse } from "@/utils/api/types";
import {
  field,
  formats,
  importError,
  Picker,
  selectionError,
  ShotList,
  type Shot,
} from "./MvImportFiles";

interface Props {
  episodeId: number;
  scriptId: number | null;
  onImported: (timeline: TimelineResponse) => void;
}

const action =
  "inline-flex h-[34px] shrink-0 items-center justify-center gap-1.5 rounded-lg bg-[#8ef0c6] px-3 text-[13px] font-semibold text-[#0b241b] hover:bg-[#acffdd] disabled:opacity-50";

export default function MvImport(props: Props) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        className={action}
        aria-haspopup="dialog"
        disabled={!props.scriptId}
        title={!props.scriptId ? "请先选择剧本" : "用本地视频创建新时间轴"}
        onClick={() => setOpen(true)}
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
          <path d="M12 15V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4" />
        </svg>
        导入 MV
      </button>
      {open && props.scriptId && (
        <ImportDialog
          key={`${props.episodeId}-${props.scriptId}`}
          {...props}
          dismiss={() => setOpen(false)}
        />
      )}
    </>
  );
}

function ImportDialog({
  episodeId,
  scriptId,
  onImported,
  dismiss,
}: Props & { dismiss: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const counter = useRef(0);
  const [title, setTitle] = useState("MV 初剪");
  const [resolution, setResolution] = useState("1920x1080");
  const [fps, setFps] = useState(24);
  const [shots, setShots] = useState<Shot[]>([]);
  const [music, setMusic] = useState<File>();
  const [captions, setCaptions] = useState<File>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  function choose(kind: keyof typeof formats, files: File[]) {
    const message = selectionError(kind, files, shots.length);
    if (message) return setError(message);
    setError("");
    if (kind === "music") return setMusic(files[0]);
    if (kind === "captions") return setCaptions(files[0]);
    const added = files.map((file) => {
      const id = ++counter.current;
      return { file, id, name: `镜头 ${String(id).padStart(2, "0")}` };
    });
    setShots([...shots, ...added]);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!scriptId || busy || !shots.length || !title.trim()) return;
    setError("");
    setBusy(true);
    try {
      const response = await timelineAPI.importMv(episodeId, scriptId, {
        title,
        fps,
        resolution,
        shots,
        music,
        captions,
      });
      if (!dialog.current) return;
      if (response.success && response.data) {
        dialog.current.close();
        onImported(response.data);
        return;
      }
      setError(importError(response.status, response.error));
    } catch {
      setError("无法导入，请检查工作室连接后重试。");
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      onCancel={(e) => {
        if (busy) e.preventDefault();
      }}
      onClose={dismiss}
      className="m-auto max-h-[92dvh] w-[min(660px,94vw)] rounded-2xl border border-white/10 bg-[#111918] text-white shadow-2xl backdrop:bg-black/65 [color-scheme:dark]"
    >
      <form onSubmit={submit}>
        <fieldset disabled={busy} className="min-w-0 space-y-4 p-4 sm:p-6">
          <div className="flex items-center justify-between">
            <h2 id={titleId} className="text-xl font-semibold">
              导入 MV
            </h2>
            <button
              type="button"
              aria-label="关闭"
              className="size-8 rounded-lg text-xl text-zinc-400 hover:bg-white/10"
              onClick={() => dialog.current?.close()}
            >
              ×
            </button>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs leading-7 text-zinc-300 sm:grid-cols-[1fr_140px_98px]">
            <label className="col-span-2 sm:col-span-1">
              时间轴名称
              <input
                required
                value={title}
                maxLength={255}
                onChange={(e) => setTitle(e.target.value)}
                className={field}
              />
            </label>
            <label>
              画幅
              <select
                className={field}
                value={resolution}
                onChange={(e) => setResolution(e.target.value)}
              >
                <option value="1920x1080">横屏 16∶9</option>
                <option value="1080x1920">竖屏 9∶16</option>
                <option value="1080x1080">方形 1∶1</option>
              </select>
            </label>
            <label>
              帧率
              <select
                className={field}
                value={fps}
                onChange={(e) => setFps(Number(e.target.value))}
              >
                {[24, 25, 30, 50, 60].map((n) => (
                  <option key={n} value={n}>
                    {n} fps
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="flex justify-between text-sm">
            <span>视频镜头 · {shots.length}</span>
            <span className="text-xs text-zinc-400">按列表顺序保留原时长</span>
          </div>
          {!!shots.length && <ShotList shots={shots} update={setShots} />}
          <Picker
            multiple
            label="添加视频"
            accept={formats.clips}
            onChange={(f) => choose("clips", f)}
          />
          <div className="grid gap-2 sm:grid-cols-2">
            <Picker
              label="音乐母带"
              file={music}
              accept={formats.music}
              onChange={(f) => choose("music", f)}
            />
            <Picker
              label="字幕 SRT"
              file={captions}
              accept={formats.captions}
              onChange={(f) => choose("captions", f)}
            />
          </div>
          <p className="text-xs leading-5 text-zinc-400">
            确认后将素材上传至当前工作室。文件自动改名，原视频和音频中的内容及元数据仍会保留。
          </p>
          {error && (
            <p className="text-sm text-rose-300" role="alert">
              {error}
            </p>
          )}
          <div className="flex items-center justify-end gap-4">
            <button
              type="button"
              className="text-sm text-zinc-300 hover:text-white"
              onClick={() => dialog.current?.close()}
            >
              取消
            </button>
            <button
              type="submit"
              className={action}
              disabled={!shots.length || !title.trim() || busy}
            >
              {busy ? "正在导入…" : "创建新时间轴"}
            </button>
          </div>
        </fieldset>
      </form>
    </dialog>
  );
}

import { useEffect, useRef, useState } from "react";

export interface Shot {
  id: number;
  file: File;
  name: string;
}

export const field =
  "h-9 w-full min-w-0 rounded-lg border border-white/15 bg-[#151e1d] px-2.5 text-sm text-white focus:border-[#82ebc3] focus:outline-none";

const control =
  "grid size-8 shrink-0 place-items-center rounded-lg text-base text-zinc-200 hover:bg-white/10 disabled:opacity-25";

export function Picker({
  label,
  accept,
  file,
  multiple = false,
  onChange,
}: {
  label: string;
  accept: string;
  file?: File;
  multiple?: boolean;
  onChange: (files: File[]) => void;
}) {
  return (
    <div className="flex min-w-0 items-center gap-1">
      <label className="flex min-h-12 flex-1 cursor-pointer flex-wrap items-center justify-center gap-x-3 rounded-xl border border-dashed border-[#9deac54d] bg-[#76eabc08] px-3 py-2 text-sm text-[#a0f3d0] hover:bg-[#76eabc14] focus-within:outline-2">
        <input
          className="sr-only"
          aria-label={label}
          type="file"
          multiple={multiple}
          accept={accept}
          onChange={(e) => {
            const files = Array.from(e.currentTarget.files ?? []);
            e.currentTarget.value = "";
            if (files.length) onChange(files);
          }}
        />
        <span>
          {file ? "更换" : "＋ "}
          {label}
        </span>
        <span className="text-xs text-zinc-400">
          {file ? size(file) : multiple ? "MP4 / MOV / M4V · 可多选" : "可选"}
        </span>
      </label>
      {file && (
        <button
          type="button"
          aria-label={`移除${label}`}
          className={control}
          onClick={() => onChange([])}
        >
          ×
        </button>
      )}
    </div>
  );
}

function size(file: File) {
  return file.size < 1048576
    ? `${Math.ceil(file.size / 1024)} KB`
    : `${(file.size / 1048576).toFixed(1)} MB`;
}

function Preview({ file }: { file: File }) {
  const element = useRef<HTMLVideoElement>(null);
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const url = URL.createObjectURL(file);
    if (element.current) element.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return (
    <div className="relative w-[72px] shrink-0 overflow-hidden rounded-md bg-black">
      <video
        className="aspect-video w-full object-contain"
        preload="metadata"
        muted
        playsInline
        ref={element}
        onLoadedMetadata={(e) => setSeconds(e.currentTarget.duration)}
      />
      <span className="absolute right-0 bottom-0 rounded-tl bg-black/70 px-1 text-[10px] tabular-nums">
        {Number.isFinite(seconds) && seconds > 0
          ? `${seconds.toFixed(2)}s`
          : size(file)}
      </span>
    </div>
  );
}

export function ShotList({
  shots,
  update,
}: {
  shots: Shot[];
  update: (shots: Shot[]) => void;
}) {
  function move(index: number, next: number) {
    const reordered = shots.slice();
    reordered.splice(next, 0, ...reordered.splice(index, 1));
    update(reordered);
  }

  return (
    <ol className="max-h-[34dvh] space-y-1 overflow-y-auto">
      {shots.map((shot, i) => (
        <li
          key={shot.id}
          className="flex items-center gap-1 rounded-xl bg-white/5 p-1.5 sm:gap-2"
        >
          <span className="hidden w-6 text-center text-xs text-zinc-400 tabular-nums sm:block">
            {String(i + 1).padStart(2, "0")}
          </span>
          <Preview file={shot.file} />
          <input
            className={field}
            value={shot.name}
            placeholder={`镜头 ${i + 1}`}
            maxLength={240}
            aria-label={`镜头 ${i + 1} 显示名`}
            onChange={(e) =>
              update(
                shots.map((item) =>
                  item === shot ? { ...item, name: e.target.value } : item,
                ),
              )
            }
          />
          <button
            type="button"
            className={control}
            aria-label={`上移镜头 ${i + 1}`}
            disabled={!i}
            onClick={() => move(i, i - 1)}
          >
            ↑
          </button>
          <button
            type="button"
            className={control}
            aria-label={`下移镜头 ${i + 1}`}
            disabled={i === shots.length - 1}
            onClick={() => move(i, i + 1)}
          >
            ↓
          </button>
          <button
            type="button"
            className={control}
            aria-label={`移除镜头 ${i + 1}`}
            onClick={() => update(shots.filter((s) => s !== shot))}
          >
            ×
          </button>
        </li>
      ))}
    </ol>
  );
}

export const formats = {
  clips: ".mp4,.mov,.m4v",
  music: ".mp3,.wav,.m4a,.flac,.aac,.ogg",
  captions: ".srt",
};

export function selectionError(
  kind: keyof typeof formats,
  files: File[],
  count: number,
) {
  const allowed = formats[kind].split(",");
  if (
    files.some(
      (file) =>
        !allowed.includes(
          file.name.match(/\.[a-z0-9]+$/i)?.[0].toLowerCase() ?? "",
        ),
    )
  ) {
    return `支持的文件格式为 ${allowed.join("、")}。`;
  }
  const max = kind === "captions" ? 2 : 512;
  if (files.some((file) => !file.size || file.size > max * 1024 ** 2)) {
    return `请选择非空文件，每个文件最大 ${max} MB。`;
  }
  if (kind === "clips" && files.length + count > 500) {
    return "一条时间轴最多导入 500 个镜头。";
  }
  return "";
}

export function importError(status?: number, error = "") {
  if (status === 401) return "登录已过期，请重新登录。";
  if (status === 404) return "未找到当前剧本，请刷新后重试。";
  if (status === 413) return "文件过大，请缩小素材或减少镜头后重试。";
  if (status === 503) return "请确认工作室已安装 FFprobe。";
  if (/srt|subtitle/i.test(error))
    return "请使用 UTF-8 编码的 SRT 文件，检查时间码是否重叠或超出视频总长。";
  if (status === 422) return "请检查素材格式、时长和帧率后重试。";
  return "导入失败，请检查文件与工作室连接。";
}

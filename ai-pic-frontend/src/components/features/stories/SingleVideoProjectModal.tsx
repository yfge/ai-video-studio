"use client";

import { useRef, useState, type FormEvent } from "react";
import {
  OperatorModalFrame,
  operatorButtonClass,
  operatorInputClass,
  operatorSelectClass,
  operatorTextareaClass,
} from "@/components/shared";
import { storyAPI } from "@/utils/api/endpoints";
import type {
  SingleVideoProjectRequest,
  SingleVideoProjectResponse,
  VirtualIP,
} from "@/utils/api/types";
import { singleVideoProjectTitle } from "@/utils/singleVideoProject";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (project: SingleVideoProjectResponse) => void;
  roles?: VirtualIP[];
  initialRole?: string;
  loading?: boolean;
}

export function SingleVideoProjectModal({ open, ...props }: Props) {
  return open ? <VideoForm {...props} /> : null;
}

function VideoForm({
  onClose,
  onCreated,
  roles = [],
  initialRole = "",
  loading,
}: Omit<Props, "open">) {
  const lastRequest = useRef<{ body: string; key: string } | null>(null);
  const [role, setRole] = useState(initialRole);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const unavailable = Boolean(
    role && !roles.some((ip) => String(ip.id) === role),
  );

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting || unavailable) return;
    const fields = new window.FormData(event.currentTarget);
    const field = (key: string) => String(fields.get(key) ?? "").trim();
    const prompt = field("prompt");
    if (!prompt) {
      setError("请先描述要制作的视频");
      return;
    }
    const duration = Number(field("duration"));
    setSubmitting(true);
    setError(null);
    try {
      const payload: SingleVideoProjectRequest = {
        title: singleVideoProjectTitle(field("title"), prompt),
        prompt,
        ...(duration === 15 || duration === 30
          ? { duration_seconds: duration }
          : { duration_minutes: duration }),
        aspect_ratio: field("ratio") === "16:9" ? "16:9" : "9:16",
        style: field("style") || undefined,
        virtual_ip_id: role ? Number(role) : undefined,
        start_generation: true,
      };
      const body = JSON.stringify(payload);
      if (lastRequest.current?.body !== body) {
        const key = Array.from(
          crypto.getRandomValues(new Uint8Array(16)),
          (byte) => byte.toString(16).padStart(2, "0"),
        ).join("");
        lastRequest.current = { body, key };
      }
      const response = await storyAPI.createSingleVideoProject(
        payload,
        lastRequest.current.key,
      );
      if (!response.success || !response.data) {
        setError(response.error || "单条视频创建失败");
        return;
      }
      onClose();
      onCreated(response.data);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setSubmitting(false);
    }
  }
  return (
    <OperatorModalFrame
      title="新建视频"
      subtitle="提交后开始生成剧本，可能产生模型费用。"
      footer={
        <>
          <button
            type="button"
            className={operatorButtonClass("ghost")}
            disabled={submitting}
            onClick={onClose}
          >
            取消
          </button>
          <button
            type="submit"
            form="single-video-project-form"
            className={operatorButtonClass("primary")}
            disabled={submitting || unavailable}
          >
            {submitting ? "创建中…" : "创建并生成剧本"}
          </button>
        </>
      }
    >
      <form id="single-video-project-form" onSubmit={submit}>
        <fieldset
          disabled={submitting}
          className="min-w-0 space-y-4 text-sm font-medium text-gray-700"
        >
          <label className="block">
            出镜角色
            <select
              aria-label="出镜角色"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className={operatorSelectClass("mt-1.5 w-full h-10! text-sm!")}
            >
              <option value="">暂不绑定角色</option>
              {unavailable && (
                <option value={role} disabled>
                  {loading ? "加载角色中…" : "角色不可用，请重新选择"}
                </option>
              )}
              {roles.map((ip) => (
                <option key={ip.id} value={ip.id}>
                  {ip.name}
                </option>
              ))}
            </select>
          </label>
          <VideoFields />
          {error && (
            <div className="text-sm text-red-600" role="alert">
              {error}
            </div>
          )}
        </fieldset>
      </form>
    </OperatorModalFrame>
  );
}

function VideoFields() {
  return (
    <>
      <label className="block">
        视频描述
        <textarea
          name="prompt"
          aria-label="视频描述"
          className={operatorTextareaClass("mt-1.5 min-h-28! w-full text-sm!")}
          required
          maxLength={4000}
          placeholder="角色在哪里？发生了什么？希望观众记住哪一刻？"
        />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label>
          时长
          <select
            name="duration"
            aria-label="视频时长"
            defaultValue="1"
            className={operatorSelectClass("mt-1.5 w-full h-10! text-sm!")}
          >
            <option value="15">15 秒</option>
            <option value="30">30 秒</option>
            <option value="1">60 秒</option>
            <option value="3">3 分钟</option>
            <option value="5">5 分钟</option>
          </select>
        </label>
        <label>
          画幅
          <select
            name="ratio"
            aria-label="视频画幅"
            className={operatorSelectClass("mt-1.5 w-full h-10! text-sm!")}
          >
            <option value="9:16">9:16 竖屏</option>
            <option value="16:9">16:9 横屏</option>
          </select>
        </label>
      </div>
      <label className="block">
        视频标题（可选）
        <input
          name="title"
          aria-label="视频标题（可选）"
          maxLength={255}
          className={operatorInputClass("mt-1.5 w-full h-10! text-sm!")}
          placeholder="留空时从描述自动提取"
        />
      </label>
      <label className="block">
        风格（可选）
        <input
          name="style"
          aria-label="视频风格（可选）"
          maxLength={255}
          className={operatorInputClass("mt-1.5 w-full h-10! text-sm!")}
          placeholder="例如，电影写实、二维动画"
        />
      </label>
    </>
  );
}

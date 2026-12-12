import type { Story } from "@/utils/api/types";
import { episodeWorkspaceHref } from "./routes";

const SINGLE_VIDEO_CREATION_MODE = "single_video";

type MetadataCarrier = {
  extra_metadata?: Record<string, unknown> | null;
  metadata?: Record<string, unknown> | null;
};

function metadataOf(entity?: MetadataCarrier | null) {
  return entity?.extra_metadata || entity?.metadata || {};
}

function positiveNumber(value: unknown) {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function isSingleVideoProject(entity?: MetadataCarrier | null) {
  return metadataOf(entity).creation_mode === SINGLE_VIDEO_CREATION_MODE;
}

export function singleVideoProjectEpisodeId(entity?: MetadataCarrier | null) {
  return positiveNumber(metadataOf(entity).episode_id);
}

export function singleVideoProjectTaskId(entity?: MetadataCarrier | null) {
  return positiveNumber(metadataOf(entity).script_task_id);
}

export function singleVideoProjectTitle(title: string, prompt: string) {
  return title.trim() || prompt.trim().slice(0, 40) || "未命名单条视频";
}

export function projectHref(story: Story) {
  const episodeId = singleVideoProjectEpisodeId(story);
  const taskId = singleVideoProjectTaskId(story);
  if (!isSingleVideoProject(story) || !episodeId)
    return "/stories/" + (story.business_id || story.id);
  return episodeWorkspaceHref(episodeId, {
    tab: "script",
    extraParams: { taskId, resume: 1 },
  });
}

export function singleVideoDuration(story: Story) {
  const brief = metadataOf(story).brief;
  const seconds =
    brief && typeof brief === "object" && "duration_seconds" in brief
      ? Number(brief.duration_seconds)
      : 0;
  if (seconds > 0 && seconds < 60) return seconds + " 秒";
  return (story.duration_minutes || 3) + " 分钟";
}

import { API_BASE_URL, getAuthToken } from "@/utils/api/client";
import type {
  TimelineClip,
  TimelineResponse,
  TimelineRenderJobResponse,
} from "@/utils/api/types";

const localPath =
  /^\/api\/v1\/mv-assets\/(?:[0-9a-f]{32}|renders)\/[0-9a-f]{32}\.(?:mp4|mov|m4v|wav|aac|m4a|flac|mp3|ogg)$/;

export function mediaPath(value: unknown) {
  return typeof value === "string" && localPath.test(value) ? value : "";
}

export async function readMedia(
  path: string,
  signal: AbortSignal,
  poster = false,
) {
  if (!mediaPath(path)) throw new Error("无效的素材地址");
  const token = getAuthToken();
  if (!token) throw new Error("请重新登录后读取素材");
  const response = await fetch(
    API_BASE_URL + path + (poster ? "?poster=1" : ""),
    {
      headers: { Authorization: "Bearer " + token },
      redirect: "error",
      cache: "no-store",
      signal,
    },
  );
  if (!response.ok) throw new Error("无法读取素材，请检查登录状态与访问权限");
  return response.blob();
}

export function finalCut(
  timeline: TimelineResponse,
  job?: TimelineRenderJobResponse | null,
) {
  if (
    job?.timeline_id !== timeline.id ||
    job.timeline_version !== timeline.version ||
    job.render_type !== "final" ||
    job.status !== "succeeded"
  )
    return "";
  return mediaPath(job.output_asset?.file_url);
}

export function clipIndex(clips: TimelineClip[], ms: number) {
  const next = clips.findIndex((c) => c.end_ms > ms);
  return next >= 0 ? next : Math.max(0, clips.length - 1);
}

export function timecode(ms: number) {
  const seconds = Math.floor(Math.max(0, ms) / 1000);
  return [Math.floor(seconds / 60), seconds % 60]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");
}

export function audioPeaks(samples: Float32Array, bars: number) {
  const peaks: number[] = [];
  let max = 0;
  for (let i = 0; i < bars; i++) {
    let peak = 0;
    const stop = Math.floor(((i + 1) * samples.length) / bars);
    for (let k = Math.floor((i * samples.length) / bars); k < stop; k++)
      peak = Math.max(peak, Math.abs(samples[k]));
    max = Math.max(max, peak);
    peaks.push(peak);
  }
  return peaks.map((v) => (max ? Math.round((v / max) * 100) : 0));
}

export function mvClips(timeline: TimelineResponse) {
  return (
    timeline.spec.tracks?.find(
      (t) => t.track_type === "video" && t.clips?.length,
    )?.clips || []
  );
}

import { API_BASE_URL, getAuthToken, httpClient } from "../client";

export interface MvProductionDraft {
  title: string;
  lyrics: string;
  brief: string;
  music_prompt: string;
}

interface DirectionItem {
  name: string;
  prompt: string;
}

export interface MvDirectionPlan {
  characters: DirectionItem[];
  scenes: DirectionItem[];
  shots: (DirectionItem & { cast: number[]; scene: number })[];
  reference_prompt: string;
}

export interface MvProduction {
  plan?: MvDirectionPlan | null;
  task_id: number;
  status: "pending" | "processing" | "completed" | "failed" | "cancelled";
  step: string;
  completed_shots: number;
  total_shots: number;
  timeline_id: number | null;
  render_job_id: number | null;
  error: string | null;
  reference_url: string | null;
  assets?: {
    kind: "character" | "scene" | "grid";
    name: string;
    url: string;
  }[];
}

const productions = (episodeId: number) =>
  `/api/v1/episodes/${episodeId}/mv-productions`;

function create(episodeId: number, scriptId: number, draft: MvProductionDraft) {
  return httpClient<MvProduction>(productions(episodeId), {
    method: "POST",
    body: JSON.stringify({
      script_id: scriptId,
      title: draft.title.trim(),
      lyrics: draft.lyrics.trim(),
      brief: draft.brief.trim(),
      music_prompt: draft.music_prompt.trim(),
    }),
  });
}

function latest(episodeId: number, scriptId: number, signal: AbortSignal) {
  return httpClient<MvProduction | null>(
    `${productions(episodeId)}/latest?script_id=${scriptId}`,
    { cache: "no-store", signal },
  );
}

function resume(episodeId: number, taskId: number) {
  return httpClient<MvProduction>(
    `${productions(episodeId)}/${taskId}/resume`,
    {
      method: "POST",
    },
  );
}

const assetPath =
  /^\/api\/v1\/mv-assets\/[0-9a-f]{32}\/[0-9a-f]{32}\.(?:png|jpg)$/;
function isReference(value: unknown): value is string {
  return typeof value === "string" && assetPath.test(value);
}

async function reference(path: string, signal: AbortSignal) {
  if (!isReference(path)) throw new Error("无效的参考图地址");
  const token = getAuthToken();
  if (!token) throw new Error("请重新登录后读取参考图");
  const response = await fetch(API_BASE_URL + path, {
    headers: { Authorization: "Bearer " + token },
    redirect: "error",
    cache: "no-store",
    signal,
  });
  if (!response.ok) throw new Error("参考图加载失败");
  return response.blob();
}

export const mvProductionAPI = {
  create,
  latest,
  resume,
  reference,
  isReference,
};

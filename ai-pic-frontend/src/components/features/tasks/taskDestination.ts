import type { Task } from "@/utils/api/types";
import { episodeWorkspaceHref } from "@/utils/routes";

function id(value: unknown) {
  if (typeof value !== "string" && typeof value !== "number") return;
  const n = Number(value);
  return Number.isSafeInteger(n) && n > 0 ? n : undefined;
}

// Use only known internal routes. Task parameters can contain user-supplied URLs.
export function taskDestination(
  task: Pick<
    Task,
    | "parameters"
    | "result_context"
    | "id"
    | "business_id"
    | "task_type"
    | "status"
  >,
) {
  const p = task.parameters;
  const ctx = task.result_context;
  if (p?.kind === "production_canvas_run" && task.business_id)
    return "/canvas?run_id=" + encodeURIComponent(task.business_id);
  const role = id(ctx?.virtual_ip_id ?? p?.virtual_ip_id);
  const env = id(ctx?.environment_id ?? p?.environment_id);
  const episode = id(ctx?.episode_id ?? p?.episode_id);
  const scriptId = id(ctx?.script_id ?? p?.script_id);
  const story = id(ctx?.story_id ?? p?.story_id);
  const clip = ctx?.clip_id ?? p?.clip_id;
  const clipId = typeof clip === "string" && clip.trim() ? clip : undefined;
  if (task.task_type?.startsWith("virtual_ip_image") && role)
    return "/virtual-ip/" + role + "#ip-images";
  if (task.task_type?.startsWith("environment_image") && env)
    return "/environments/" + env;
  if (episode) {
    const writing =
      task.task_type === "script_generation" ||
      task.task_type === "script_review";
    const tracking =
      task.task_type === "script_generation" &&
      (task.status === "pending" || task.status === "processing");
    return episodeWorkspaceHref(episode, {
      tab: writing ? "script" : "timeline",
      scriptId,
      extraParams: { clipId, taskId: tracking ? task.id : undefined },
    });
  }
  if (scriptId)
    return (
      "/scripts/" +
      scriptId +
      (clipId ? "?clipId=" + encodeURIComponent(clipId) : "")
    );
  if (story) return "/stories/" + story;
  if (role) return "/virtual-ip/" + role;
  if (env) return "/environments/" + env;
  return null;
}

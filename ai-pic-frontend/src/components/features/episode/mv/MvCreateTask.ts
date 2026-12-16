"use client";
import {
  useCallback,
  useEffect,
  useEffectEvent,
  useRef,
  useState,
} from "react";
import {
  mvProductionAPI,
  timelineAPI,
  type MvProduction,
  type MvProductionDraft,
} from "@/utils/api/endpoints";
import type { TimelineResponse } from "@/utils/api/types";

export interface MvCreateProps {
  episodeId: number;
  scriptId: number | null;
  selectedId?: number;
  onSelect: (timeline: TimelineResponse) => void;
}

export function running(task: MvProduction | null) {
  return task?.status === "pending" || task?.status === "processing";
}

type Request = "reading" | "saving" | "idle";

// A recovered result never replaces another active cut. For a new request,
// follow it only while the user stays on the same timeline.
function useResult(
  task: MvProduction | null,
  { selectedId, onSelect }: MvCreateProps,
) {
  const [target, setTarget] = useState<number>();
  const [openError, setOpenError] = useState("");
  const follow = useRef<{ task: number; from?: number } | null>(null);
  const select = useEffectEvent(onSelect);
  const resultId = task?.status === "completed" ? task.timeline_id : null;
  useEffect(() => {
    if (follow.current?.from !== selectedId) follow.current = null;
    setTarget(undefined);
    setOpenError("");
    if (!resultId || resultId === selectedId) return;
    if (!selectedId || follow.current?.task === task?.task_id)
      setTarget(resultId);
  }, [resultId, selectedId, task?.task_id]);

  useEffect(() => {
    if (!target || target !== resultId || target === selectedId) return;
    let live = true;
    setOpenError("");
    void timelineAPI.getTimeline(target).then((res) => {
      if (!live) return;
      follow.current = null;
      setTarget(undefined);
      if (res.success && res.data?.id === target) select(res.data);
      else setOpenError("时间轴读取失败，请重新打开。");
    });
    return () => {
      live = false;
    };
  }, [target, resultId, selectedId]);

  const track = (job: MvProduction) => {
    follow.current = { task: job.task_id, from: selectedId };
  };
  return {
    track,
    openError,
    opening: !!target,
    openResult: () => resultId && setTarget(resultId),
  };
}

export function useMvCreateTask(props: MvCreateProps) {
  const { episodeId, scriptId } = props;
  const [task, setTask] = useState<MvProduction | null>(null);
  const [request, setRequest] = useState<Request>("reading");
  const [syncError, setSyncError] = useState("");
  const [writeError, setWriteError] = useState("");
  const read = useRef<AbortController | null>(null);
  const writing = useRef(false);
  const result = useResult(task, props);

  const refresh = useCallback(async () => {
    if (!scriptId || read.current || writing.current) return;
    const controller = new AbortController();
    read.current = controller;
    setRequest("reading");
    const res = await mvProductionAPI.latest(
      episodeId,
      scriptId,
      controller.signal,
    );
    if (controller.signal.aborted) return;
    read.current = null;
    setRequest("idle");
    if (!res.success || res.data === undefined) {
      setSyncError("未能同步生成进度，请刷新状态。");
      return;
    }
    setSyncError("");
    setTask(res.data);
    if (running(res.data)) setWriteError("");
  }, [episodeId, scriptId]);

  useEffect(() => {
    void refresh();
    return () => {
      read.current?.abort();
      read.current = null;
    };
  }, [refresh]);

  const active = running(task);
  useEffect(() => {
    if (!active || request !== "idle") return;
    const timer = setTimeout(refresh, syncError ? 10000 : 4000);
    return () => clearTimeout(timer);
  }, [refresh, active, request, syncError, task]);

  async function submit(draft?: MvProductionDraft) {
    if (
      !scriptId ||
      active ||
      syncError ||
      writing.current ||
      read.current ||
      result.opening
    )
      return;
    if (!draft && task?.status !== "failed" && task?.status !== "cancelled")
      return;
    writing.current = true;
    setRequest("saving");
    setWriteError("");
    const res = draft
      ? await mvProductionAPI.create(episodeId, scriptId, draft)
      : await mvProductionAPI.resume(episodeId, task!.task_id);
    writing.current = false;
    setRequest("idle");
    if (!res.success || !res.data) {
      if (!res.status || res.status >= 500 || res.status === 409) {
        setSyncError(
          res.status === 409 && res.error
            ? res.error
            : "未能确认提交结果，请先刷新状态，避免重复扣费。",
        );
      } else {
        setWriteError(res.error || "提交失败，请检查填写内容后重试。");
      }
      return false;
    }
    result.track(res.data);
    setTask(res.data);
    return true;
  }
  return {
    task,
    active,
    refresh,
    submit,
    request,
    syncError,
    writeError,
    ...result,
  };
}

export type MvCreateState = ReturnType<typeof useMvCreateTask>;

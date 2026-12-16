"use client";
import { useEffect, useState, type ReactNode } from "react";
import type { TimelineResponse } from "@/utils/api/types";
import { timelineAPI } from "@/utils/api/endpoints";
import MvCreate from "./MvCreate";
import MvImport from "./MvImport";
import MvReview from "./MvReview";
import { mediaPath, mvClips } from "./mvMedia";
import { useTimelineRenderJobs } from "../useTimelineRenderJobs";

type Props = {
  episodeId: number;
  scriptId: number | null;
  timeline: TimelineResponse | null;
  onSelect?: (timeline: TimelineResponse) => void;
  showAlert: Parameters<typeof useTimelineRenderJobs>[0]["showAlert"];
  children: ReactNode;
};

function Screening({
  timeline,
  showAlert,
}: Pick<Props, "showAlert"> & { timeline: TimelineResponse }) {
  const clips = mvClips(timeline);
  const missingClips = clips
    .filter((c) => !mediaPath(c.asset_ref?.url))
    .map((c) => ({ clipId: c.clip_id, reason: "缺少视频素材" }));
  const jobs = useTimelineRenderJobs({
    selectedTimelineSpec: timeline,
    finalOnly: true,
    showAlert,
    renderReadiness: {
      ready: !missingClips.length,
      videoClipCount: clips.length,
      missingClips,
    },
  });
  return (
    <MvReview
      timeline={timeline}
      job={jobs.latestJob}
      busy={jobs.busy || (!jobs.latestJob && jobs.loading)}
      error={jobs.error}
      render={() => void jobs.queueRender("final", Boolean(jobs.latestJob))}
    />
  );
}

export default function MvWorkspace({
  episodeId,
  scriptId,
  timeline,
  onSelect,
  showAlert,
  children,
}: Props) {
  const [standard, setStandard] = useState(false);
  const [choices, setChoices] = useState<TimelineResponse[]>([]);
  const canReview =
    timeline?.spec?.source?.kind === "mv_import" &&
    mvClips(timeline).length > 0;
  const reviewing = Boolean(canReview && !standard);
  useEffect(() => {
    if (!scriptId || !timeline?.id) return;
    let live = true;
    void timelineAPI
      .listEpisodeTimelines(episodeId)
      .then((res) => {
        if (live && res.success && res.data)
          setChoices(res.data.items.filter((t) => t.script_id === scriptId));
      })
      .catch(() => {
        /* The current timeline remains available. */
      });
    return () => {
      live = false;
    };
  }, [episodeId, scriptId, timeline?.id]);
  function select(next: TimelineResponse) {
    setStandard(false);
    onSelect?.(next);
  }
  return (
    <div className="mv-workspace" data-review={reviewing}>
      <div className="mv-toolbar flex-wrap">
        {reviewing && choices.length <= 1 && (
          <span className="mv-crumb">剧集 #{episodeId}　/　时间轴</span>
        )}
        {choices.length > 1 && onSelect && (
          <select
            aria-label="选择时间轴"
            value={timeline?.id || ""}
            onChange={(e) => {
              const next = choices.find((t) => t.id === Number(e.target.value));
              if (next) select(next);
            }}
          >
            {choices.map((t) => (
              <option key={t.id} value={t.id}>
                #{t.id}　{t.title}
              </option>
            ))}
          </select>
        )}
        <div className="mv-spacer" />
        {canReview && (
          <button
            className="mv-switch"
            onClick={() => setStandard((value) => !value)}
          >
            {reviewing ? "打开时间轴编辑器" : "返回 MV 审片"}
          </button>
        )}
        {onSelect && (
          <MvCreate
            key={episodeId + "-" + scriptId}
            episodeId={episodeId}
            scriptId={scriptId}
            selectedId={timeline?.id}
            onSelect={select}
          />
        )}
        {onSelect && (
          <MvImport
            episodeId={episodeId}
            scriptId={scriptId}
            onImported={select}
          />
        )}
      </div>
      {reviewing && timeline ? (
        <Screening
          key={timeline.id + "-" + timeline.version}
          timeline={timeline}
          showAlert={showAlert}
        />
      ) : (
        children
      )}
    </div>
  );
}

"use client";
import { useRef, useState } from "react";
import type {
  TimelineResponse,
  TimelineRenderJobResponse,
} from "@/utils/api/types";
import { clipIndex, finalCut, timecode, mediaPath, mvClips } from "./mvMedia";
import { usePlayback, usePosters } from "./useMvMedia";
import MvTimelineBar from "./MvTimelineBar";

type Props = {
  timeline: TimelineResponse;
  job: TimelineRenderJobResponse | null;
  busy: boolean;
  error: string | null;
  render: () => void;
};

export default function MvReview(props: Props) {
  const { timeline, job, busy, error, render } = props;
  const { spec } = timeline;
  const clips = mvClips(timeline);
  const player = useRef<HTMLVideoElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState(0);
  const duration = spec.duration_ms || clips[clips.length - 1].end_ms;
  const index = clipIndex(clips, position);
  const current = clips[index];
  const master = finalCut(timeline, job);
  const path = master || mediaPath(current.asset_ref?.url);
  const media = usePlayback(path);
  const posters = usePosters(clips);
  const music = mediaPath(
    (spec.source?.episode_audio as { url?: unknown } | undefined)?.url,
  );
  const active =
    job?.timeline_id === timeline.id &&
    job.timeline_version === timeline.version &&
    job.render_type === "final"
      ? job
      : null;
  const working =
    busy || active?.status === "queued" || active?.status === "running";
  const asset = master ? active?.output_asset : null;
  const probe = asset?.metadata?.render_probe as
    | Record<string, unknown>
    | undefined;
  const captions =
    spec.tracks.find((t) => t.track_type === "subtitle")?.clips.length || 0;
  function seek(ms: number) {
    const target = clips[clipIndex(clips, ms)];
    setPosition(ms);
    if (player.current && (master || target === current)) {
      player.current.currentTime = (master ? ms : ms - target.start_ms) / 1000;
    }
  }
  function sync(video: HTMLVideoElement) {
    const time = video.currentTime * 1000;
    const next = master
      ? time
      : Math.min(current.end_ms - 1, current.start_ms + time);
    const nextIndex = clipIndex(clips, next);
    if (nextIndex !== index)
      list.current?.children[nextIndex]?.scrollIntoView({ block: "nearest" });
    setPosition(next);
  }
  return (
    <section className="mv-review" aria-label="MV 审片">
      <header>
        <span className="mv-logo">
          <svg
            width="23"
            height="23"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M3 9h18v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM3 9 2 5l18-4 1 4ZM7 4l3 3m3-4 3 3M10 12l5 3-5 3Z" />
          </svg>
        </span>
        <div className="mv-name">
          <small>AI VIDEO STUDIO　/　MV 审片</small>
          <h2>{timeline.title}</h2>
        </div>
        <div className="mv-actions">
          {working ? (
            <span role="status">正在渲染 {active?.progress || 0}%</span>
          ) : (
            <>
              <button onClick={render}>
                {master ? "重新渲染" : "导出成片"}
              </button>
              {master && media.url && (
                <a download={timeline.title + ".mp4"} href={media.url}>
                  ↓　下载成片
                </a>
              )}
            </>
          )}
        </div>
      </header>
      {(error || media.error || active?.status === "failed") && (
        <p role="alert">
          {media.error || error || "渲染失败，请检查素材或重试"}
        </p>
      )}
      <div className="mv-main">
        <aside>
          <h3>
            镜头列表 <em>{clips.length}</em>
          </h3>
          <div ref={list} className="mv-list">
            {clips.map((c, i) => (
              <button
                key={c.clip_id}
                aria-current={index === i}
                onClick={() => seek(c.start_ms)}
              >
                <span>{String(i + 1).padStart(2, "0")}</span>
                <i
                  style={{
                    backgroundImage: posters[mediaPath(c.asset_ref?.url)]
                      ? "url(" + posters[mediaPath(c.asset_ref?.url)] + ")"
                      : undefined,
                  }}
                />
                <div>
                  <strong>{c.text || c.clip_id}</strong>
                  <small>
                    {timecode(c.start_ms)}
                    {" · "}
                    {((c.end_ms - c.start_ms) / 1000).toFixed(1)} s
                  </small>
                </div>
              </button>
            ))}
          </div>
        </aside>
        <div className="mv-monitor">
          <div className="mv-monitor-head">
            <b>{master ? "成片预览" : "单镜头预览"}</b>
            <small>
              {String(spec.resolution).replace("x", " × ")}　·　
              {String(spec.fps)} fps
            </small>
          </div>
          <div className="mv-player">
            <video
              controls
              playsInline
              preload="metadata"
              key={media.url || path}
              ref={player}
              poster={posters[mediaPath(current.asset_ref?.url)]}
              aria-label={master ? "播放成片" : "播放所选镜头"}
              src={media.url || undefined}
              onLoadedMetadata={(e) => {
                e.currentTarget.currentTime = Math.max(
                  0,
                  (master ? position : position - current.start_ms) / 1000,
                );
              }}
              onTimeUpdate={(e) => sync(e.currentTarget)}
            />
          </div>
          <div className="mv-transport">
            <button
              disabled={!index}
              onClick={() => seek(clips[index - 1].start_ms)}
            >
              ‹　上一镜
            </button>
            <span>
              {String(index + 1).padStart(2, "0")}　/　
              {current.text || current.clip_id}
            </span>
            <button
              disabled={index === clips.length - 1}
              onClick={() => seek(clips[index + 1].start_ms)}
            >
              下一镜　›
            </button>
          </div>
        </div>
        <aside className="mv-info">
          <h3>成片信息</h3>
          <div className="mv-details">
            <div className="mv-status">
              {master ? "●　渲染完成" : working ? "●　渲染中" : "○　待导出"}
            </div>
            <dl>
              <dt>时间轴</dt>
              <dd>
                #{timeline.id}　v{timeline.version}
              </dd>
              <dt>总时长</dt>
              <dd>{timecode(duration)}</dd>
              <dt>声音</dt>
              <dd>{music ? "独立配乐" : "镜头原声"}</dd>
              <dt>字幕轨</dt>
              <dd>{captions ? captions + " 条" : "无"}</dd>
            </dl>
            {asset && (
              <>
                <h4>导出记录</h4>
                <dl>
                  <dt>渲染任务</dt>
                  <dd>#{active?.id}</dd>
                  <dt>成片素材</dt>
                  <dd>#{asset.id}</dd>
                  {probe && (
                    <>
                      <dt>视频帧数</dt>
                      <dd>{String(probe.frame_count)}</dd>
                      <dt>音轨</dt>
                      <dd>{probe.has_audio ? "已检测" : "无"}</dd>
                    </>
                  )}
                </dl>
                {asset.hash && (
                  <details>
                    <summary>SHA-256</summary>
                    <code>{asset.hash}</code>
                  </details>
                )}
              </>
            )}
          </div>
        </aside>
      </div>
      <MvTimelineBar
        clips={clips}
        index={index}
        posters={posters}
        duration={duration}
        position={position}
        music={music}
        seek={seek}
      />
    </section>
  );
}

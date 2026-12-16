"use client";
import { mediaPath, timecode } from "./mvMedia";
import { useWaveform } from "./useMvMedia";
import type { TimelineClip } from "@/utils/api/types";

export default function MvTimelineBar({
  clips,
  posters,
  position,
  duration,
  index,
  music,
  seek,
}: {
  clips: TimelineClip[];
  posters: Record<string, string>;
  position: number;
  duration: number;
  index: number;
  music: string;
  seek: (ms: number) => void;
}) {
  const peaks = useWaveform(music);
  const progress = Math.min(100, (100 * position) / duration);
  return (
    <div className="mv-strip">
      <div className="mv-time">
        <span>时间轴</span>
        <span>
          {timecode(position)} <i>/</i> {timecode(duration)}
        </span>
      </div>
      <div className="mv-ruler">
        {Array.from({ length: 7 }, (_, i) => (
          <span key={i}>{timecode((duration * i) / 6)}</span>
        ))}
      </div>
      <div className="mv-tracks">
        <div className="mv-film">
          {clips.map((clip, i) => (
            <button
              key={clip.clip_id}
              title={clip.text || clip.clip_id}
              aria-label={"跳到镜头 " + (i + 1)}
              aria-pressed={i === index}
              onClick={() => seek(clip.start_ms)}
              style={{
                flex: Math.max(1, clip.end_ms - clip.start_ms),
                backgroundImage: posters[mediaPath(clip.asset_ref?.url)]
                  ? "url(" + posters[mediaPath(clip.asset_ref?.url)] + ")"
                  : undefined,
              }}
            >
              <span>{String(i + 1).padStart(2, "0")}</span>
            </button>
          ))}
        </div>
        {music && (
          <div className="mv-audio">
            <span>♫　配乐</span>
            <div>
              {peaks.map((p, i) => (
                <i key={i} style={{ height: Math.max(2, p) + "%" }} />
              ))}
            </div>
            <input
              aria-label="配乐时间定位"
              type="range"
              min="0"
              max={duration}
              value={Math.round(position)}
              onChange={(e) => seek(Number(e.target.value))}
            />
          </div>
        )}
        <div className="mv-head" style={{ left: progress + "%" }} />
      </div>
    </div>
  );
}

"""Timeline render job execution."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.models.timeline import RenderJob
from app.repositories.timeline_repository import RenderJobRepository, TimelineRepository
from app.services.render.local_sources import local_render_inputs
from app.services.render.timeline_render_audio import resolve_timeline_audio_track
from app.services.render.timeline_render_clips import (
    TimelineClipVideo,
    resolve_timeline_video_clips,
)
from app.services.render.timeline_render_output import persist_timeline_render_output
from app.services.render.timeline_render_subtitles import resolve_timeline_subtitle_cues
from app.services.render.timeline_render_types import (
    TimelineAudioTrack,
    TimelineSubtitleCue,
)
from app.services.render.video_concat import (
    VideoAudioSegment,
    VideoClip,
    VideoSubtitleCue,
    concat_video_clips,
)
from app.services.render.video_render_spec import (
    RenderVideoSpec,
    resolve_render_video_spec,
)
from sqlalchemy.orm import Session

logger = get_logger()


class TimelineRenderService:
    """Execute render_jobs for Timeline Spec v1."""

    def __init__(self, db: Session):
        self.db = db
        self.timelines = TimelineRepository(db)
        self.render_jobs = RenderJobRepository(db)

    async def process_render_job(
        self,
        render_job_id: int,
        user_id: int | None = None,
    ) -> RenderJob | None:
        job = self.render_jobs.get_by_id(render_job_id)
        if job is None or job.is_deleted:
            logger.warning("Timeline render job not found: %s", render_job_id)
            return None

        try:
            return await self._process(job, user_id=user_id)
        except Exception as exc:  # noqa: BLE001 - task boundary must persist failures
            logger.exception("Timeline render job failed: %s", render_job_id)
            return self._mark_failed(
                job,
                {
                    "code": "render_exception",
                    "message": str(exc),
                },
            )

    async def _process(
        self,
        job: RenderJob,
        *,
        user_id: int | None,
    ) -> RenderJob:
        timeline = self.timelines.get_by_id(job.timeline_id)
        if timeline is None or timeline.is_deleted:
            return self._mark_failed(job, {"code": "timeline_not_found"})
        if timeline.version != job.timeline_version:
            return self._mark_failed(
                job,
                {
                    "code": "stale_timeline_version",
                    "current_version": timeline.version,
                    "job_version": job.timeline_version,
                },
            )

        self._mark_running(job, progress=10, log={"code": "resolving_clips"})
        resolved, missing = resolve_timeline_video_clips(self.db, timeline)
        subtitles = resolve_timeline_subtitle_cues(timeline)
        audio_track = resolve_timeline_audio_track(
            timeline, mode=(job.preset or {}).get("audio_mode", "auto"), strict=True
        )
        audio_segment_count = len(audio_track.segments) if audio_track else 0
        if missing:
            return self._mark_failed(
                job,
                {
                    "code": "missing_clip_videos",
                    "missing_clips": missing,
                    "resolved_clip_count": len(resolved),
                },
            )
        if not resolved:
            return self._mark_failed(
                job,
                {
                    "code": "no_video_clips",
                    "missing_clips": [],
                },
            )

        self._mark_running(
            job,
            progress=35,
            log={
                "code": "rendering",
                "clip_count": len(resolved),
                "subtitle_count": len(subtitles),
                "audio_source": audio_track.source if audio_track else None,
                "audio_segment_count": audio_segment_count,
            },
        )
        render_spec = resolve_render_video_spec(
            job.preset,
            timeline.spec,
            [clip.duration_seconds for clip in resolved],
        )
        with local_render_inputs(
            self.db,
            timeline,
            job,
            user_id,
            resolved,
            audio_track,
        ) as local_only:
            output_path = await self._render_to_temp_file(
                resolved, subtitles, audio_track, render_spec=render_spec
            )
        try:
            self._mark_running(job, progress=80, log={"code": "persisting_output"})
            asset = await persist_timeline_render_output(
                self.db,
                job=job,
                timeline=timeline,
                output_path=output_path,
                clips=resolved,
                user_id=user_id,
                local_only=local_only,
            )
        finally:
            Path(output_path).unlink(missing_ok=True)

        job.status = "succeeded"
        job.progress = 100
        job.output_asset_id = asset.id
        job.log = {
            "code": "render_succeeded",
            "clip_count": len(resolved),
            "subtitle_count": len(subtitles),
            "audio_source": audio_track.source if audio_track else None,
            "has_replaced_audio": bool(audio_track and audio_track.source != "mute"),
            "audio_segment_count": audio_segment_count,
            "output_asset_id": asset.id,
            "output_url": asset.file_url or asset.file_path,
            "render_probe": (asset.extra_metadata or {}).get("render_probe"),
        }
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

    async def _render_to_temp_file(
        self,
        clips: list[TimelineClipVideo],
        subtitles: list[TimelineSubtitleCue],
        audio_track: TimelineAudioTrack | None,
        *,
        render_spec: RenderVideoSpec,
    ) -> str:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            output_path = tmp.name
        try:
            result = await concat_video_clips(
                clips=[
                    VideoClip(
                        url=clip.url,
                        target_duration_seconds=clip.duration_seconds,
                        frame_number=index + 1,
                        description=clip.clip_id,
                    )
                    for index, clip in enumerate(clips)
                ],
                output_path=output_path,
                audio_url=audio_track.url if audio_track else None,
                audio_segments=[
                    VideoAudioSegment(
                        url=segment.url,
                        start_seconds=segment.start_ms / 1000,
                        end_seconds=segment.end_ms / 1000,
                    )
                    for segment in (audio_track.segments if audio_track else ())
                ],
                keep_original_audio=audio_track is None,
                subtitles=[
                    VideoSubtitleCue(
                        text=cue.text,
                        start_seconds=cue.start_ms / 1000,
                        end_seconds=cue.end_ms / 1000,
                    )
                    for cue in subtitles
                ],
                render_spec=render_spec,
            )
            if not result.get("success"):
                raise RuntimeError(str(result.get("error") or "timeline render failed"))
        except BaseException:
            Path(output_path).unlink(missing_ok=True)
            raise
        return output_path

    def _mark_running(
        self,
        job: RenderJob,
        *,
        progress: int,
        log: dict[str, Any],
    ) -> None:
        job.status = "running"
        job.progress = progress
        job.log = log
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

    def _mark_failed(self, job: RenderJob, log: dict[str, Any]) -> RenderJob:
        job.status = "failed"
        job.progress = 100
        job.log = log
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

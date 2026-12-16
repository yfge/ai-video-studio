"""Resolve Timeline dialogue audio for render composition."""

from __future__ import annotations

from typing import Any

from app.models.timeline import Timeline
from app.services.render.local_sources import LOCAL_PREFIXES
from app.services.render.timeline_render_types import (
    TimelineAudioSegment,
    TimelineAudioTrack,
)


def resolve_timeline_audio_track(
    timeline: Timeline, *, mode: str = "auto", strict: bool = False
) -> TimelineAudioTrack | None:
    if mode == "original":
        return None
    if mode == "mute":
        return TimelineAudioTrack(url=None, source="mute", clip_count=0)
    if mode not in {"auto", "required"}:
        raise ValueError("Invalid render audio mode")
    spec = timeline.spec if isinstance(timeline.spec, dict) else {}
    source_audio = _source_episode_audio_url(spec, strict=strict)
    if source_audio:
        return TimelineAudioTrack(
            url=source_audio,
            source="timeline.source.episode_audio",
            clip_count=len(_dialogue_clips(spec)),
        )

    dialogue_clips = _dialogue_clips(spec)
    segments = [_clip_audio_segment(clip) for clip in dialogue_clips]
    if dialogue_clips and all(segments):
        return TimelineAudioTrack(
            url=None,
            source="timeline.dialogue.asset_ref",
            clip_count=len(dialogue_clips),
            segments=tuple(segment for segment in segments if segment is not None),
        )
    if strict and dialogue_clips:
        missing = [
            str(clip.get("clip_id") or clip.get("id") or "unknown")
            for clip, segment in zip(dialogue_clips, segments, strict=True)
            if not segment
        ]
        raise ValueError("Missing dialogue audio: " + ", ".join(missing))
    if mode == "required":
        raise ValueError("No complete audio source for this timeline")
    return None


def _source_episode_audio_url(spec: dict[str, Any], *, strict: bool) -> str | None:
    source = spec.get("source")
    if not isinstance(source, dict):
        return None
    episode_audio = source.get("episode_audio")
    if not isinstance(episode_audio, dict):
        return None
    value = (
        episode_audio.get("oss_url")
        or episode_audio.get("audio_url")
        or episode_audio.get("file_url")
        or episode_audio.get("url")
    )
    url = _string_value(value)
    if strict and value and not url:
        raise ValueError("Unsupported master audio source")
    return url


def _dialogue_clips(spec: dict[str, Any]) -> list[dict[str, Any]]:
    clips: list[dict[str, Any]] = []
    for track in spec.get("tracks") or []:
        if not isinstance(track, dict):
            continue
        track_type = str(track.get("track_type") or track.get("type") or "")
        if track_type != "dialogue":
            continue
        clips.extend(
            item for item in track.get("clips") or [] if isinstance(item, dict)
        )
    return clips


def _clip_audio_url(clip: dict[str, Any]) -> str | None:
    asset_ref = clip.get("asset_ref")
    if not isinstance(asset_ref, dict):
        return None
    return _string_value(
        asset_ref.get("oss_url")
        or asset_ref.get("audio_url")
        or asset_ref.get("file_url")
        or asset_ref.get("url")
    )


def _clip_audio_segment(clip: dict[str, Any]) -> TimelineAudioSegment | None:
    audio_url = _clip_audio_url(clip)
    start_ms = _maybe_int(clip.get("start_ms"))
    end_ms = _maybe_int(clip.get("end_ms"))
    if not audio_url or start_ms is None or end_ms is None or end_ms <= start_ms:
        return None
    return TimelineAudioSegment(
        url=audio_url,
        start_ms=start_ms,
        end_ms=end_ms,
        clip_id=str(clip.get("clip_id") or clip.get("id") or "unknown"),
    )


def _string_value(value: Any) -> str | None:
    if isinstance(value, str) and value.strip().startswith(
        ("http://", "https://", *LOCAL_PREFIXES)
    ):
        return value.strip()
    return None


def _maybe_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None

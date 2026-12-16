"""Opt-in local Music key trial, independent of the H3 subscription."""

from __future__ import annotations

import os
import socket
import subprocess
from pathlib import Path


def dns_failure(error):
    seen = set()
    while error is not None and id(error) not in seen:
        if isinstance(error, socket.gaierror):
            return True
        seen.add(id(error))
        error = error.__cause__ or error.__context__
    return False


class MusicError(RuntimeError):
    """Safe status text only."""


class MusicUnknown(MusicError):
    """Transport loss after a possible billable submission."""


def separate_music():
    return bool(os.environ.get("MV_MUSIC_CREDENTIAL_DIR"))


def _read(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
            raise ValueError
        value = path.read_text(encoding="ascii").strip()
        if not value or not value.isprintable() or " " in value:
            raise ValueError
        return value
    except (OSError, ValueError):
        raise MusicError("无法读取独立音乐凭据，请检查文件及私有权限。") from None


def music_credential():
    root = Path(os.environ["MV_MUSIC_CREDENTIAL_DIR"])
    active = root / "music-key"
    trial = root / "candidate"
    if active.exists() and trial.exists():
        raise MusicError("同一目录存在两个音乐凭据，请先确认要保留哪一个。")
    if active.exists():
        return _read(active), None
    return _read(trial), trial


def promote_after_decode(trial, key, path, duration):
    # Never promote on a 2xx response alone. ffprobe has checked the duration;
    # force a complete decode before atomically activating the exact candidate.
    try:
        if not 2000 <= duration <= 360000:
            raise ValueError
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-protocol_whitelist",
                "file",
                "-f",
                "mp3",
                "-i",
                str(path),
                "-map",
                "0:a:0",
                "-f",
                "null",
                "-",
            ],
            check=True,
            timeout=60,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        active = trial.with_name("music-key")
        if _read(trial) != key or active.exists():
            raise ValueError
        trial.replace(active)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError, MusicError):
        raise MusicUnknown(
            "音乐音频未通过校验或测试凭据已变更，未启用。请核对服务商记录。"
        ) from None

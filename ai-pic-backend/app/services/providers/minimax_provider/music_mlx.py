"""Host-only Music 3 provider. Run this file in the launcher's isolated MLX env."""

import argparse
import fcntl
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

MODEL = "appautomaton/MiniMax-Music3-MLX"
REVISION = "3249d4caa5161769780d988868de2c09ed90fa0b"
MAX_SECONDS = 325.0


class MusicError(Exception):
    """Safe to print in the launcher without exposing the draft or network URLs."""


def read_song(draft: Path) -> tuple[str, str]:
    try:
        payload = json.loads(draft.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MusicError("无法读取草稿，请检查文件路径和 JSON 格式。") from exc
    if not isinstance(payload, dict):
        raise MusicError("草稿应为 JSON 对象。")
    lyrics, caption = payload.get("lyrics"), payload.get("music_prompt")
    if not isinstance(lyrics, str) or not lyrics.strip():
        raise MusicError("草稿缺少有效歌词（lyrics）。")
    if not isinstance(caption, str) or not caption.strip():
        raise MusicError("草稿缺少有效音乐提示词（music_prompt）。")
    return lyrics.strip(), caption.strip()


def generate_wav(lyrics: str, caption: str, wav: Path) -> None:
    # Import only when an uncached song is requested on the Mac.
    try:
        from huggingface_hub import snapshot_download
        from mlx_minimax_music3 import GenerationRequest, Music3Pipeline
    except (ImportError, OSError) as exc:
        raise MusicError("无法载入 MLX，请检查原生 arm64 环境及依赖。") from exc

    print("正在检查 MiniMax Music 3 权重，首次下载约 28.52 GB。", flush=True)
    try:
        weights = snapshot_download(repo_id=MODEL, revision=REVISION, token=False)
    except Exception as exc:
        raise MusicError(
            "获取模型权重失败，请检查 Hugging Face 连接及可用磁盘空间。"
        ) from exc

    print("正在本机生成整首歌曲，最长约 325 秒。推理可能需要数十分钟。", flush=True)
    try:
        request = GenerationRequest(
            caption=caption, lyrics=lyrics, audio_duration=MAX_SECONDS, seed=0
        )
        Music3Pipeline(weights).generate(request, output=str(wav))
    except Exception as exc:
        raise MusicError(
            "MLX 生成失败，请检查统一内存、歌词分段及提示词长度。"
        ) from exc
    if not wav.is_file() or wav.stat().st_size == 0:
        raise MusicError("MLX 未输出音频。")


def valid_mp3(path: Path) -> bool:
    if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
        return False
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_name,duration",
                "-of",
                "json",
                str(path),
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
        stream = json.loads(result.stdout)["streams"][0]
        # Allow for MP3 encoder delay and padding.
        return (
            stream["codec_name"] == "mp3"
            and 0 < float(stream["duration"]) <= MAX_SECONDS + 1
        )
    except (subprocess.SubprocessError, ValueError, TypeError, KeyError, IndexError):
        return False


def encode_mp3(wav: Path, mp3: Path) -> None:
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-n",
                "-i",
                str(wav),
                "-map",
                "0:a:0",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "256k",
                str(mp3),
            ],
            check=True,
            capture_output=True,
            timeout=300,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise MusicError(
            "MP3 转码失败，请检查 FFmpeg、libmp3lame 和可用空间。"
        ) from exc
    if not valid_mp3(mp3):
        raise MusicError("生成的 MP3 未通过音频检查。")


def prepare_song(draft: Path) -> Path:
    directory = draft.parent / "local-music"
    if directory.is_symlink():
        raise MusicError("本机音乐目录不能是符号链接。")
    # Read after acquiring the lock so a second launch sees the latest draft.
    with (draft.parent / ".music-mlx.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        lyrics, caption = read_song(draft)
        fingerprint = hashlib.sha256(
            (lyrics + "\n" + caption).encode("utf-8")
        ).hexdigest()
        directory.mkdir(mode=0o700, exist_ok=True)
        target = directory / f"{fingerprint}.mp3"
        if valid_mp3(target):
            print("相同歌词与提示词已有可用歌曲，复用本机缓存。")
            return target
        # Keep unfinished audio outside the worker mount until verified.
        with TemporaryDirectory(dir=draft.parent) as temp:
            wav, mp3 = Path(temp) / "track.wav", Path(temp) / "track.mp3"
            generate_wav(lyrics, caption, wav)
            encode_mp3(wav, mp3)
            mp3.replace(target)
        if read_song(draft) != (lyrics, caption):
            raise MusicError("生成期间草稿已更改，已保留原曲缓存。请重新启动。")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="本机生成工作室草稿对应的 MiniMax Music 3 歌曲"
    )
    parser.add_argument("--draft", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        prepare_song(args.draft)
    except MusicError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError:
        print("本机文件操作失败，请检查文件权限、软件依赖和可用空间。", file=sys.stderr)
        return 1
    print("本机歌曲已就绪。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

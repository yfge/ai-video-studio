"""Use only the explicit music source selected by the local operator."""

import asyncio
import hashlib
import os
from pathlib import Path

import httpx
from app.services.minimax_client import MinimaxAPIError, MinimaxClient
from app.services.mv_music_access import MusicError, MusicUnknown, dns_failure
from app.services.voice_service import MinimaxVoiceProvider


class _SongProvider(MinimaxVoiceProvider):
    """Use the existing music endpoint without loading the server-wide voice catalog."""

    def __init__(self, client: MinimaxClient):
        self.client = client

    async def request_song(self, **options):
        # A DNS failure on connect precedes the POST. Never retry a response,
        # a read timeout or a failure after the provider may have seen the body.
        for delay in (1, 3):
            try:
                return await self.generate_music(**options)
            except httpx.ConnectError as exc:
                if not dns_failure(exc):
                    raise
                await asyncio.sleep(delay)
        return await self.generate_music(**options)


def subscription():
    try:
        return (
            Path(os.environ["MV_SUBSCRIPTION_FILE"]).read_text(encoding="ascii").strip()
        )
    except (OSError, UnicodeError, KeyError):
        raise MusicError("请在工作进程挂载 M Plan 订阅密钥。") from None


def using_mlx():
    return bool(os.environ.get("MV_LOCAL_MUSIC_DIR"))


def local_master(lyrics, prompt):
    digest = hashlib.sha256(
        (lyrics.strip() + "\n" + prompt.strip()).encode("utf-8")
    ).hexdigest()
    root = Path(os.environ["MV_LOCAL_MUSIC_DIR"]).resolve()
    file = root / (digest + ".mp3")
    try:
        if (
            file.resolve() != file
            or not file.is_file()
            or not 0 < file.stat().st_size <= 64 * 1024 * 1024
        ):
            raise ValueError
        return file.read_bytes()
    except (OSError, ValueError, RuntimeError):
        raise MusicError(
            "未找到与歌词、音乐风格匹配的本机 Music 3 母带，不会切换到付费服务。"
        ) from None


async def compose(key, lyrics, prompt):
    if using_mlx():
        return local_master(lyrics, prompt)
    client = MinimaxClient(
        api_key=key, base_url="https://api.minimax.cn/v1", timeout=420
    )
    try:
        result = await _SongProvider(client).request_song(
            model="music-3.0",
            prompt=prompt,
            lyrics=lyrics,
            stream=False,
            output_format="hex",
            sample_rate=44100,
            bitrate=256000,
            format="mp3",
            aigc_watermark=False,
        )
        audio = bytes.fromhex(result["audio_hex"] or "")
        if not audio or result["status"] not in (None, 2):
            raise MusicUnknown("未收到完整歌曲，请核对生成记录。")
        return audio
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        if dns_failure(exc):
            raise MusicError(
                "无法解析 api.minimax.cn，音乐请求未送达，尚未校验密钥。"
            ) from None
        raise MusicError("无法连接 MiniMax，音乐请求未送达，尚未校验密钥。") from None
    except (MinimaxAPIError, httpx.HTTPStatusError) as exc:
        code = (
            exc.status_code
            if isinstance(exc, MinimaxAPIError)
            else exc.response.status_code
        )
        if code is None or (isinstance(exc, httpx.HTTPStatusError) and code >= 500):
            raise MusicUnknown("歌曲请求结果未知，请先核对 MiniMax 记录。") from None
        raise MusicError(
            f"音乐接口拒绝生成（{code}）。请核对音乐密钥、余额及 Music 3.0 历史权限。"
        ) from None
    except MusicError:
        raise
    except Exception:
        raise MusicUnknown("歌曲提交结果未知，请先核对 MiniMax 记录。") from None
    finally:
        await client.close()

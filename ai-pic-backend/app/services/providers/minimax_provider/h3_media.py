"""Handle local reference images and authenticated-service media URLs for H3."""

from __future__ import annotations

import base64
import json
import re
from io import BytesIO
from pathlib import Path

import aiohttp
from aiofiles.tempfile import NamedTemporaryFile
from PIL import Image
from yarl import URL

_MAX_BODY = 64_000_000
_MAX_VIDEO = 256 * 1024 * 1024
_CDN_SUFFIXES = (".hailuoai.com", ".minimax.chat", ".minimax.cn", ".minimaxi.com")


class H3Error(RuntimeError):
    """Safe to present to the operator. Never include upstream messages or URLs."""


def _reference(image: bytes) -> str:
    if not isinstance(image, bytes) or not image or len(image) > 30_000_000:
        raise H3Error("H3 参考图不能为空或超过 30 MB。")
    try:
        with Image.open(BytesIO(image), formats=["JPEG", "PNG", "WEBP"]) as picture:
            width, height = picture.size
            mime = picture.get_format_mimetype()
            if not (256 <= min(width, height) and max(width, height) <= 5760):
                raise H3Error("H3 参考图宽高须在 256 到 5760 像素之间。")
            if not 0.4 <= width / height <= 2.5:
                raise H3Error("H3 参考图宽高比须在 0.4 到 2.5 之间。")
            picture.verify()
    except H3Error:
        raise
    except Exception:
        raise H3Error("请提供有效的 PNG、JPEG 或 WebP 参考图。") from None
    return f"data:{mime};base64,{base64.b64encode(image).decode('ascii')}"


def build_payload(
    prompt: str, image: bytes, seconds: int, references: list[bytes] | None
) -> bytes:
    """Preserve image numbering and measure the actual serialized request."""
    if type(seconds) is not int or not 4 <= seconds <= 15:
        raise H3Error("H3 时长须为 4 到 15 秒的整数。")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 7000:
        raise H3Error("H3 提示词不能为空或超过 7000 字。")
    if references is not None and (
        not isinstance(references, list) or len(references) > 3
    ):
        raise H3Error("H3 单镜头最多使用 4 张参考图。")
    images = [image, *(references or [])]
    if not all(isinstance(raw, bytes) for raw in images):
        raise H3Error("H3 参考图数据无效。")
    if sum(4 * ((len(raw) + 2) // 3) for raw in images) >= _MAX_BODY:
        raise H3Error("H3 请求超过 64 MB，请压缩参考图。")
    content = [{"type": "text", "text": prompt}]
    for raw in images:
        content.append(
            {
                "type": "image_url",
                "role": "reference_image",
                "image_url": {"url": _reference(raw)},
            }
        )
    body = json.dumps(
        {
            "model": "MiniMax-H3",
            "content": content,
            "ratio": "16:9",
            "resolution": "768P",
            "duration": seconds,
            "generate_audio": False,
        },
        separators=(",", ":"),
    ).encode("ascii")
    if len(body) > _MAX_BODY:
        raise H3Error("H3 请求超过 64 MB，请压缩参考图。")
    return body


def media_url(raw: object) -> URL:
    # Keep the signed path and query byte-for-byte, including percent escapes.
    if not isinstance(raw, str) or not raw.startswith("https://"):
        raise H3Error("H3 返回的下载地址无效。")
    url = URL(raw, encoded=True)
    if (
        not (url.raw_host or "").endswith(_CDN_SUFFIXES)
        or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]+", url.raw_host or "")
        or not raw.isascii()
        or not raw.isprintable()
        or url.raw_user is not None
        or url.raw_password is not None
        or url.port != 443
        or url.fragment
        or "\\" in raw
    ):
        raise H3Error("H3 返回的下载地址不受信任。")
    return url


async def save_video(response: aiohttp.ClientResponse, target: Path) -> None:
    if response.status != 200 or (response.content_length or 0) > _MAX_VIDEO:
        raise H3Error("H3 成片下载失败或文件过大。")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        async with NamedTemporaryFile(dir=target.parent, delete=False) as output:
            temporary = Path(output.name)
            header = await response.content.readexactly(12)
            if header[4:8] != b"ftyp":
                raise H3Error("H3 成片不是有效的 MP4 文件。")
            await output.write(header)
            size = len(header)
            async for chunk in response.content.iter_chunked(256 * 1024):
                size += len(chunk)
                if size > _MAX_VIDEO:
                    raise H3Error("H3 成片文件过大。")
                await output.write(chunk)
            if size == len(header) or response.content_length not in (None, size):
                raise H3Error("H3 成片下载不完整。")
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

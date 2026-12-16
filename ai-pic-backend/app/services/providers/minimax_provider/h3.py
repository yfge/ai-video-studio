"""MiniMax H3 v2 reference video, using a server-side subscription key only."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import aiohttp
from app.services.minimax_client import MinimaxClient
from app.services.mv_music_access import dns_failure
from yarl import URL

from .h3_media import H3Error, build_payload, media_url, save_video

_API = "https://api.minimax.cn"
_QUOTA = "/backend/account/token_plan/remains_percent"
_POLL_SECONDS = 10
_POLL_LIMIT = 30 * 60


class H3Unknown(H3Error):
    uncertain = True


def _percent(value: object) -> float:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{1,3}(?:\.[0-9]+)?%", value
    ):
        raise H3Error("无法确认 M Plan 周额度。")
    return float(value[:-1])


def _task_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value):
        raise H3Unknown("H3 任务编号无效。请先核对平台记录，避免重复提交。")
    return value


class H3Provider:
    """Use v2 explicitly. MinimaxClient's v1 URL builder is for legacy models."""

    def __init__(self, api_key: str):
        if (
            not api_key
            or not api_key.isascii()
            or not api_key.isprintable()
            or " " in api_key
        ):
            raise H3Error("请配置有效的 M Plan 订阅密钥。")
        self._client = MinimaxClient(api_key=api_key, base_url=_API)
        self._session: aiohttp.ClientSession | None = None

    def _http(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession(
                cookie_jar=aiohttp.DummyCookieJar(),
                trust_env=False,
                timeout=aiohttp.ClientTimeout(total=120, connect=15, sock_read=60),
            )
        return self._session

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()

    async def _request(self, path: str, payload: bytes | None = None) -> dict:
        # Credentials are scoped to this origin. A timed-out POST may have succeeded.
        try:
            async with self._http().request(
                "GET" if payload is None else "POST",
                _API + path,
                headers=self._client._build_headers(),
                data=payload,
                allow_redirects=False,
            ) as response:
                if response.status in (401, 402, 403):
                    raise H3Error("请检查 M Plan 订阅密钥、H3 权限和剩余额度。")
                if response.status == 429:
                    raise H3Error("MiniMax 已限流，请稍后再试。")
                if payload is not None and response.status >= 500:
                    raise H3Unknown("服务商未确认是否已接收，请核对任务记录。")
                if response.status != 200:
                    raise H3Error(f"MiniMax 请求失败（HTTP {response.status}）。")
                data = await response.json(content_type=None)
                if not isinstance(data, dict) or data.get("error"):
                    raise H3Error("MiniMax 接口返回异常。")
                self._client._raise_for_status(data)
                return data
        except H3Error:
            raise
        except aiohttp.ClientConnectorError as exc:
            if dns_failure(exc.os_error) or dns_failure(exc):
                raise H3Error(
                    "无法解析 api.minimax.cn，请求未送达 MiniMax，尚未校验密钥。"
                ) from None
            raise H3Error("未能建立 MiniMax 连接，请检查网络。") from None
        except Exception:
            if payload is not None:
                raise H3Unknown(
                    "H3 提交结果未知。请先核对平台记录，避免重复提交。"
                ) from None
            raise H3Error("MiniMax 查询失败，请检查网络和订阅密钥。") from None

    async def check_plan(self) -> None:
        # Explore video only consumes the weekly pool, even if the 5h pool is empty.
        data = await self._request(_QUOTA)
        base = data.get("base_resp")
        pools = data.get("model_remains")
        code = base.get("status_code") if isinstance(base, dict) else None
        if (
            type(code) is not int
            or code != 0
            or not isinstance(pools, list)
            or len(pools) != 1
        ):
            raise H3Error("无法确认 M Plan 订阅状态。")
        pool = pools[0]
        if not isinstance(pool, dict) or pool.get("model_name") != "general":
            raise H3Error("无法确认 M Plan 额度池。")
        status = pool.get("current_weekly_status")
        used = _percent(pool.get("current_weekly_used_percent"))
        total = _percent(pool.get("current_weekly_total_percent"))
        if type(status) is not int or status != 1 or not 0 <= used < total <= 100:
            raise H3Error("M Plan 本周额度不可用，已停止提交。")

    async def submit(
        self,
        prompt: str,
        image: bytes,
        seconds: int,
        *,
        references: list[bytes] | None = None,
    ) -> str:
        payload = await asyncio.to_thread(
            build_payload, prompt, image, seconds, references
        )
        await self.check_plan()
        data = await self._request("/v2/video_generation", payload)
        return _task_id(data.get("task_id"))

    async def _poll(self, task_id: str) -> URL:
        path = f"/v2/query/video_generation/{_task_id(task_id)}"
        while True:
            task = (await self._request(path)).get("task")
            if not isinstance(task, dict) or task.get("id", task_id) != task_id:
                raise H3Error("H3 任务信息无效。")
            status = task.get("status")
            if status == "succeeded":
                return media_url(task["content"]["url"])
            if status == "cancelled":
                raise H3Error("H3 视频任务已取消。")
            if status == "failed":
                raise H3Error("H3 视频生成失败。")
            if status not in ("queued", "running"):
                raise H3Error("H3 任务状态未知。")
            await asyncio.sleep(_POLL_SECONDS)

    async def download(self, task_id: str, target: Path) -> None:
        try:
            async with asyncio.timeout(_POLL_LIMIT):
                url = await self._poll(task_id)
            async with self._http().get(url, allow_redirects=False) as response:
                await save_video(response, target)
        except H3Error:
            raise
        except TimeoutError:
            raise H3Error("H3 轮询或下载超时，请保留任务编号。") from None
        except Exception:
            raise H3Error("H3 成片下载失败，请保留任务编号。") from None

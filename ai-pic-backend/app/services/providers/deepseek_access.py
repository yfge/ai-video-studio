"""Non-generating credential check for the configured DeepSeek endpoint."""

from time import monotonic

import httpx
from app.core.exceptions import ExternalServiceError


def check_text_access(base_url: str, api_key: str, valid_until: float) -> float:
    """Check credentials without generating tokens. Cache successful probes briefly."""
    if monotonic() < valid_until:
        return valid_until
    try:
        response = httpx.get(
            f"{base_url}/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=5,
        )
    except httpx.RequestError:
        raise ExternalServiceError(
            "DeepSeek", "无法连接文本模型服务，请稍后重试。"
        ) from None
    if response.status_code in (401, 403):
        raise ExternalServiceError(
            "DeepSeek",
            f"文本模型鉴权失败（HTTP {response.status_code}）。请更新 DEEPSEEK_API_KEY 并重新创建 API 和 worker 容器。",
        )
    if not response.is_success:
        raise ExternalServiceError(
            "DeepSeek",
            f"文本模型服务返回 HTTP {response.status_code}，请检查服务状态。",
        )
    return monotonic() + 60

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.services.providers.base import AIModelType
from app.services.script.sync_generation_payloads import split_model_provider


def require_script_provider(generation_mode: str, model: str | None) -> None:
    if generation_mode != "production":
        return

    from app.services.ai_service import ai_service

    manager = ai_service.ai_manager
    preferred, _ = split_model_provider(model)
    if manager is None:
        reason = (
            "当前启用了 AI_FORCE_MOCK。请配置文本提供方、关闭模拟模式，并重新启动 API 和 worker。"
            if settings.AI_FORCE_MOCK
            else "请配置文本生成提供方，并重新启动 API 和 worker。"
        )
    else:
        available = manager.get_available_providers(
            model_type=AIModelType.TEXT_GENERATION
        )
        candidates = [
            name for name in available if not preferred or name == preferred.lower()
        ]
        if candidates:
            if candidates == ["deepseek"]:
                manager.providers["deepseek"].check_text_access()
            return
        reason = (
            f"所选文本提供方 {preferred} 当前不可用，请检查配置或更换模型。"
            if preferred
            else "当前没有可用的文本提供方，请检查启用状态和请求限额后重试。"
        )
    raise ExternalServiceError("剧本生成", reason)

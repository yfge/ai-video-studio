import httpx
import pytest
from app.core.exceptions import ExternalServiceError
from app.services.providers.base import AIModelType, ProviderConfig
from app.services.providers.deepseek_provider import DeepSeekProvider
from app.services.script.provider_readiness import require_script_provider


def test_production_requires_selected_text_provider(monkeypatch, mock_ai_service):
    def available(*, model_type):
        assert model_type == AIModelType.TEXT_GENERATION
        return ["codex"]

    monkeypatch.setattr(
        mock_ai_service.ai_manager, "get_available_providers", available
    )
    with pytest.raises(ExternalServiceError, match="deepseek"):
        require_script_provider("production", "deepseek:deepseek-v4-pro")
    require_script_provider("production", None)
    require_script_provider("standard", "deepseek:deepseek-v4-pro")


def test_deepseek_probe_rechecks_failed_credentials_and_caches_success(monkeypatch):
    provider = DeepSeekProvider(ProviderConfig(name="deepseek", api_key="test-only"))
    statuses = iter([401, 200])
    calls = []

    def probe(url, **options):
        assert options["headers"]["Authorization"] == "Bearer test-only"
        calls.append(url)
        return httpx.Response(next(statuses), text="private upstream response")

    monkeypatch.setattr(httpx, "get", probe)
    with pytest.raises(ExternalServiceError, match="401") as rejected:
        provider.check_text_access()
    assert "private upstream response" not in str(rejected.value)
    provider.check_text_access()
    provider.check_text_access()
    assert calls == [f"{provider.base_url}/models"] * 2

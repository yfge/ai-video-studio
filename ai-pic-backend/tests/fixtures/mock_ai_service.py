import json
from pathlib import Path
from typing import Any, Iterable, List
from uuid import uuid4

import pytest
from app.core.config import settings
from tests.fixtures.mock_ai_text_payloads import (
    mock_generate_text_payload,
    mock_passing_episode_plan_payload,
    mock_passing_script_payload,
    mock_passing_story_outline_payload,
)


@pytest.fixture
def mock_ai_service(monkeypatch):
    """Mock AIService to avoid real external dependencies."""

    uploads_dir = Path(settings.UPLOAD_DIR)
    uploads_dir.mkdir(parents=True, exist_ok=True)

    created_files: List[Path] = []

    class _Logger:
        def warning(self, *_: object, **__: object) -> None:
            return None

        def info(self, *_: object, **__: object) -> None:
            return None

    class _MockAIService:
        def __init__(self) -> None:
            class _MockAIManager:
                def get_available_providers(self, *, model_type):
                    from app.services.providers.base import AIModelType

                    return (
                        ["mock-provider"]
                        if model_type == AIModelType.TEXT_GENERATION
                        else []
                    )

                async def image_to_image(
                    self,
                    image_url: str,
                    prompt: str,
                    model: str | None = None,
                    prefer_provider: str | None = None,
                    count: int = 1,
                    size: str | None = None,
                    **_: str,
                ):
                    from types import SimpleNamespace

                    return SimpleNamespace(
                        success=True,
                        data={
                            "images": [
                                f"https://example.com/mock-img2img/{uuid4().hex}.png"
                            ]
                        },
                        provider=prefer_provider or "mock-provider",
                        model=model or "mock-model",
                        usage={},
                    )

                async def generate_text(self, prompt: str, **kwargs: Any):
                    from app.services.providers.base import (
                        AIModelType,
                        AIResponse,
                        AITaskType,
                    )

                    payload = mock_generate_text_payload(
                        prompt, kwargs.get("json_schema")
                    )

                    return AIResponse(
                        success=True,
                        data=json.dumps(payload, ensure_ascii=False),
                        provider="mock-provider",
                        model="mock-model",
                        task_type=AITaskType.STORY_GENERATION,
                        model_type=AIModelType.TEXT_GENERATION,
                        usage={},
                    )

            self.ai_manager = _MockAIManager()
            self.logger = _Logger()

        async def generate_virtual_ip_image(
            self,
            ip_name: str,
            description: str,
            style: str,
            category: str,
            model: str,
            additional_prompts: Iterable[str] | None = None,
            **_: str,
        ) -> dict:
            filename = f"mock-ai-{uuid4().hex}.png"
            file_path = uploads_dir / filename
            file_path.write_bytes(b"0" * 2048)
            created_files.append(file_path)
            return {
                "prompt": f"mock prompt for {ip_name}",
                "style": style,
                "model_used": model or "mock-model",
                "generation_method": "mock-provider",
                "local_file_path": str(file_path),
                "oss_upload": None,
                "usage": {"provider": "mock-provider", "model": model or "mock-model"},
                "additional_prompts": list(additional_prompts or []),
            }

        async def _persist_generated_image(
            self,
            image_data: str,
            *,
            ip_name: str,
            category: str,
            prefix: str,
            metadata: dict | None = None,
            require_upload: bool = False,
        ) -> dict:
            filename = f"mock-variant-{uuid4().hex}.png"
            file_path = uploads_dir / filename
            file_path.write_bytes(b"0" * 2048)
            created_files.append(file_path)

            oss_url = None
            oss_upload = None
            if require_upload:
                oss_url = f"https://oss.example.com/{prefix}/{filename}"
                oss_upload = {"success": True, "file_url": oss_url}

            return {
                "local_file_path": str(file_path),
                "relative_path": f"/uploads/{filename}",
                "file_size": file_path.stat().st_size,
                "filename": filename,
                "oss_url": oss_url,
                "oss_upload": oss_upload,
                "metadata": metadata or {},
                "ip_name": ip_name,
                "category": category,
                "prefix": prefix,
                "source_image": image_data,
            }

        async def generate_story_outline(self, **_: str) -> dict:
            return {
                "normalized": mock_passing_story_outline_payload(),
                "prompt": "mock-story-prompt",
                "generation_method": "mock-provider:story",
            }

        async def generate_episodes(self, episode_count: int = 1, **_: str) -> dict:
            episodes_payload = mock_passing_episode_plan_payload(episode_count)
            return {
                "content": json.dumps(episodes_payload, ensure_ascii=False),
                "prompt": "mock-episode-prompt",
                "generation_method": "mock-provider:episodes",
            }

        async def generate_script(self, **kwargs: Any) -> dict:
            return {
                "content": mock_passing_script_payload(
                    _first_story_character_name(kwargs.get("story")) or "Hero"
                ),
                "prompt": "mock-script-prompt",
                "generation_method": "mock-provider:scripts",
            }

    mock_service = _MockAIService()

    from app.services import ai_service as ai_module

    monkeypatch.setattr(ai_module, "ai_service", mock_service)

    # Patch cached imports for modules that bind `ai_service` at import-time.
    import app.api.v1.endpoints.episodes.regenerate as episodes_regenerate
    import app.api.v1.endpoints.virtual_ip_images.async_tasks as vip_async
    import app.api.v1.endpoints.virtual_ip_images.generation as vip_generation
    import app.api.v1.endpoints.virtual_ip_images.generation_helpers as vip_gen_helpers
    import app.services.episode.async_generation_task as episode_async_generation_task
    import app.services.episode.episode_generation_persistence as episode_generation_persistence
    import app.services.episode.episode_generation_service as episode_generation_service
    import app.services.script.generation_task_attempts as script_generation_attempts
    import app.services.script.regeneration_generation as script_regeneration_generation
    import app.services.script.script_generator as script_generator_service
    import app.services.script.sync_generation as script_sync_generation_service
    import app.services.story.story_generation_service as story_generation_service
    import app.services.story.story_novel_export_ai as story_novel_export_ai

    monkeypatch.setattr(vip_gen_helpers, "ai_service", mock_service)
    monkeypatch.setattr(vip_generation, "ai_service", mock_service)
    monkeypatch.setattr(vip_async, "ai_service", mock_service)
    monkeypatch.setattr(episode_async_generation_task, "ai_service", mock_service)
    monkeypatch.setattr(episodes_regenerate, "ai_service", mock_service)
    monkeypatch.setattr(story_generation_service, "ai_service", mock_service)
    monkeypatch.setattr(episode_generation_service, "ai_service", mock_service)
    monkeypatch.setattr(episode_generation_persistence, "ai_service", mock_service)
    monkeypatch.setattr(script_generation_attempts, "ai_service", mock_service)
    monkeypatch.setattr(script_regeneration_generation, "ai_service", mock_service)
    monkeypatch.setattr(script_generator_service, "ai_service", mock_service)
    monkeypatch.setattr(script_sync_generation_service, "ai_service", mock_service)
    monkeypatch.setattr(story_novel_export_ai, "ai_service", mock_service)

    try:
        yield mock_service
    finally:
        for file_path in created_files:
            if file_path.exists():
                file_path.unlink()


def _first_story_character_name(story: Any) -> str | None:
    if not isinstance(story, dict):
        return None
    for key in ("character_profiles", "main_characters"):
        characters = story.get(key)
        if not isinstance(characters, list):
            continue
        for item in characters:
            if isinstance(item, dict):
                name = item.get("name") or item.get("character_name")
            else:
                name = item
            if name:
                return str(name)
    return None

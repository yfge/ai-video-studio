from app.services.providers.codex_auth import _redact_token_body


def test_codex_auth_redacts_token_values_from_json_error_body():
    redacted = _redact_token_body(
        '{"error":"bad","access_token":"secret-a",'
        '"tokens":{"refresh_token":"secret-b"}}'
    )

    assert "secret-a" not in redacted
    assert "secret-b" not in redacted
    assert "<redacted>" in redacted


def test_read_only_auth_does_not_rotate_refresh_token(tmp_path, monkeypatch):
    import pytest
    from app.services.providers import codex_auth

    path = tmp_path / "auth.json"
    path.write_text('{"tokens":{"refresh_token":"fixture"}}')
    monkeypatch.setattr(codex_auth.os, "access", lambda *_: False)
    with pytest.raises(codex_auth.CodexAuthError, match="read-only"):
        codex_auth.refresh_codex_auth(path)

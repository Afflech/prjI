import io
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.llm import (
    DEFAULT_GEMINI_MODEL,
    GeminiLLMProvider,
    MockLLMProvider,
    get_llm_provider,
)


def test_get_llm_provider_defaults_to_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    provider = get_llm_provider()
    assert isinstance(provider, MockLLMProvider)


def test_get_llm_provider_gemini_requires_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        get_llm_provider()


def test_get_llm_provider_gemini_rejects_blank_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "   ")
    with pytest.raises(RuntimeError, match="GEMINI_MODEL"):
        get_llm_provider()


def test_get_llm_provider_gemini_uses_default_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    provider = get_llm_provider()
    assert isinstance(provider, GeminiLLMProvider)
    assert provider.model == DEFAULT_GEMINI_MODEL


def test_get_llm_provider_rejects_unsupported_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "unknown_llm")
    with pytest.raises(RuntimeError, match="Unsupported LLM_PROVIDER"):
        get_llm_provider()


def test_gemini_provider_parses_response() -> None:
    payload = json.dumps(
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "AVL trees stay balanced using rotations [1]."}
                        ]
                    }
                }
            ]
        }
    ).encode("utf-8")

    class FakeResponse(io.BytesIO):
        def __enter__(self) -> "FakeResponse":
            return self

        def __exit__(self, *args: object) -> bool:
            return False

    citations = [
        {
            "source_title": "Trees.md",
            "page": 1,
            "quote": "AVL trees rotate to stay balanced.",
        }
    ]
    provider = GeminiLLMProvider(api_key="test-key", model="gemini-3.6-flash")
    with patch("urllib.request.urlopen", return_value=FakeResponse(payload)):
        answer = provider.generate_answer("How do AVL trees stay balanced?", citations)

    assert answer == "AVL trees stay balanced using rotations [1]."

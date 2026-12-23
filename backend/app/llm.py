import json
import os
import urllib.error
import urllib.request
from typing import Any, Protocol


DEFAULT_GEMINI_MODEL = "gemini-3.6-flash"
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class LLMProvider(Protocol):
    def generate_answer(
        self,
        question: str,
        citations: list[dict[str, Any]],
    ) -> str:
        pass


class MockLLMProvider:
    def generate_answer(
        self,
        question: str,
        citations: list[dict[str, Any]],
    ) -> str:
        if citations:
            evidence_preview = " ".join(
                citation["quote"] for citation in citations[:2]
            )
            return (
                "Retrieval preview answer based on cited source chunks: "
                f"{evidence_preview}"
            )
        return (
            "Retrieval preview answer: no relevant enabled source chunks found. "
            f"Question: {question}"
        )


def _build_prompt(question: str, citations: list[dict[str, Any]]) -> str:
    context_lines = []
    for index, citation in enumerate(citations, start=1):
        source_title = citation.get("source_title", "Unknown source")
        page = citation.get("page")
        page_label = f" (page {page})" if page is not None else ""
        quote = citation.get("quote", "")
        context_lines.append(f"[{index}] {source_title}{page_label}: {quote}")
    context = "\n".join(context_lines)
    return (
        "You are a helpful study assistant. Answer the user's question using only "
        "the provided source excerpts. If the excerpts do not contain the answer, "
        "say that clearly. Cite sources using bracketed numbers like [1].\n\n"
        f"Sources:\n{context}\n\n"
        f"Question: {question}"
    )


class GeminiLLMProvider:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_GEMINI_MODEL,
        timeout_seconds: float = 30.0,
    ):
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    def generate_answer(
        self,
        question: str,
        citations: list[dict[str, Any]],
    ) -> str:
        if not citations:
            return (
                "No relevant enabled source chunks found to answer with Gemini. "
                f"Question: {question}"
            )
        url = (
            f"{GEMINI_API_BASE_URL}/{self.model}:generateContent"
            f"?key={self.api_key}"
        )
        payload = json.dumps(
            {
                "contents": [
                    {
                        "parts": [
                            {"text": _build_prompt(question, citations)}
                        ]
                    }
                ]
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"Gemini API request failed with status {exc.code}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RuntimeError("Gemini API request failed") from exc

        data = json.loads(body)
        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise RuntimeError("Gemini API returned no candidates")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(
            part.get("text", "") for part in parts if isinstance(part, dict)
        ).strip()
        if not text:
            raise RuntimeError("Gemini API returned an empty answer")
        return text


def get_llm_provider() -> LLMProvider:
    provider = os.environ.get("LLM_PROVIDER", "mock").strip().lower()
    if provider in {"mock", "preview", "local", "offline"}:
        return MockLLMProvider()
    if provider == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
        model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
        if not model:
            raise RuntimeError("GEMINI_MODEL cannot be empty when LLM_PROVIDER=gemini")
        return GeminiLLMProvider(api_key=api_key, model=model)
    raise RuntimeError(f"Unsupported LLM_PROVIDER: {provider}")

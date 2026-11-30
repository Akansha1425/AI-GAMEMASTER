"""Reusable async OpenAI-compatible Chat Completions client for local Ollama."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from time import perf_counter

import httpx

from ..logging.game_logger import get_logger

logger = get_logger(__name__)


class LLMUnavailable(RuntimeError):
    """The configured local model could not be reached or returned an error."""


class LLMInvalidResponse(RuntimeError):
    """The model responded, but not with usable content."""


@dataclass(frozen=True)
class ChatResult:
    text: str
    latency_s: float


_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_LEADING_CLOSE_THINK_RE = re.compile(r"^.*?</think>\s*", re.DOTALL | re.IGNORECASE)
_FENCED_CONTENT_RE = re.compile(r"^```(?:[a-zA-Z0-9_-]+)?\s*(.*?)\s*```$", re.DOTALL)


def strip_thinking(text: str) -> str:
    """Return only user-safe model output.

    Qwen3 sometimes emits reasoning in ``<think>...</think>`` blocks, sometimes
    emits a stray closing ``</think>`` after reasoning without an opening tag,
    and sometimes wraps JSON in Markdown fences. Reasoning must never reach the
    parser, narrator, logs, Turn Inspector or player-visible output.
    """
    if not text:
        return ""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    if "</think>" in cleaned.lower():
        cleaned = _LEADING_CLOSE_THINK_RE.sub("", cleaned, count=1)
    # An unclosed thinking block is reasoning, not safe output. Dropping it is
    # preferable to leaking partial chain-of-thought text.
    if "<think>" in cleaned.lower():
        return ""
    cleaned = cleaned.strip()
    fenced = _FENCED_CONTENT_RE.match(cleaned)
    if fenced is not None:
        cleaned = fenced.group(1).strip()
    return cleaned.strip()


class LLMClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        timeout: float,
        temperature: float,
        max_tokens: int,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.temperature = temperature
        self.max_tokens = max_tokens

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key and self.api_key.lower() != "none":
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload: dict[str, object] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
            "stream": False,
            # Ollama's OpenAI-compatible endpoint maps "none" to no thinking for
            # Qwen3. Native `think: false` is unreliable here: reasoning either
            # consumes the whole token budget or leaks into content.
            "reasoning_effort": "none",
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        started = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
            logger.warning("LLM request failed: %s", type(exc).__name__)
            raise LLMUnavailable(f"Local model at {self.base_url} is unavailable") from exc
        if response.status_code != 200:
            logger.warning("LLM returned HTTP %s", response.status_code)
            raise LLMUnavailable(f"Local model returned HTTP {response.status_code}")
        try:
            body = response.json()
            message = body["choices"][0]["message"]
            # Ollama may return reasoning in `reasoning`/`reasoning_content`.
            # Read only `content`; thinking is never logged or passed onward.
            content = message["content"]
            if not isinstance(content, str):
                raise KeyError("content")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("LLM response was missing message content")
            raise LLMInvalidResponse("Model response did not contain message content") from exc
        return ChatResult(text=strip_thinking(content), latency_s=perf_counter() - started)


def extract_json(text: str) -> dict[str, object]:
    """Parse the first JSON object in a response, tolerating light chatter."""
    candidate = strip_thinking(text)
    try:
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed
    except ValueError:
        pass
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end <= start:
        raise LLMInvalidResponse("No JSON object found in model response")
    try:
        parsed = json.loads(candidate[start : end + 1])
    except ValueError as exc:
        raise LLMInvalidResponse("Model response contained invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise LLMInvalidResponse("Model response was not a JSON object")
    return parsed

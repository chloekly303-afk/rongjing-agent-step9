"""双模异步 LLM 客户端。

- real 模式：兼容 OpenAI / DeepSeek 的 /chat/completions 接口，支持 JSON 结构化输出与 SSE 流式输出；
- sandbox 模式：没有 API Key、显式 SANDBOX_MODE、或请求 demo_mode 时使用，返回调用方提供的
  “高保真沙箱文本”，保证赛事评审环境 100% 可复现，不因网络/额度/Key 失效而报错；
- 真实调用失败时自动降级到沙箱，并记录 fallback_reason；通过熔断冷却避免断网时每次请求都重复超时。
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, replace
from typing import Any, AsyncIterator, Mapping, Sequence

import httpx
from pydantic import BaseModel, ValidationError

from ..config import Settings

logger = logging.getLogger(__name__)

SANDBOX_MODEL_NAME = "sandbox-simulator"


@dataclass(slots=True)
class LLMResponse:
    content: str
    mode: str  # real | sandbox
    model: str
    fallback_reason: str | None = None
    latency_ms: float = 0.0
    usage: dict[str, Any] | None = None


def _now_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


def _preview(value: str, limit: int = 300) -> str:
    return re.sub(r"\s+", " ", value).strip()[:limit]


def _extract_message_content(data: Mapping[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("LLM 响应缺少 choices")
    first = choices[0]
    if not isinstance(first, Mapping):
        raise ValueError("LLM 响应 choices[0] 格式异常")
    message = first.get("message")
    if not isinstance(message, Mapping):
        raise ValueError("LLM 响应缺少 message")
    content = message.get("content")
    if isinstance(content, list):
        # 兼容部分 OpenAI 兼容接口的分段 content。
        parts: list[str] = []
        for part in content:
            if isinstance(part, Mapping) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        content = "".join(parts)
    if not isinstance(content, str):
        raise ValueError("LLM 响应 content 不是字符串")
    return content.strip()


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("LLM 响应不是 JSON 对象") from None
        parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM 结构化输出必须为 JSON 对象")
    return parsed


def _chunk_text(text: str, chunk_chars: int = 12) -> list[str]:
    if not text:
        return [""]
    return [text[i : i + chunk_chars] for i in range(0, len(text), chunk_chars)]


def _normalise_messages(messages: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    normalised: list[dict[str, str]] = []
    for item in messages:
        if not isinstance(item, Mapping):
            raise ValueError("messages 每一项都必须是对象")
        role = item.get("role")
        content = item.get("content")
        if not isinstance(role, str) or not isinstance(content, str):
            raise ValueError("messages 每项必须包含字符串 role 与 content")
        normalised.append({"role": role, "content": content})
    if not normalised:
        raise ValueError("messages 不能为空")
    return normalised


class LLMClient:
    def __init__(self, settings: Settings, *, force_sandbox: bool = False) -> None:
        self._settings = settings
        self._force_sandbox = force_sandbox
        self._client: httpx.AsyncClient | None = None
        self._cooldown_until = 0.0

    # ------------------------------------------------------------------
    # 模式与配置
    # ------------------------------------------------------------------
    @property
    def is_sandbox(self) -> bool:
        return self._force_sandbox or self._settings.llm_api_key.strip() == "" or self._settings.sandbox_mode

    @property
    def model(self) -> str:
        return SANDBOX_MODEL_NAME if self.is_sandbox else self._settings.llm_model

    @property
    def circuit_open(self) -> bool:
        return time.monotonic() < self._cooldown_until

    @property
    def mode(self) -> str:
        return "sandbox" if self.is_sandbox else ("sandbox_fallback" if self.circuit_open else "real")

    def _trip_circuit(self) -> None:
        cooldown = self._settings.llm_failure_cooldown_seconds
        if cooldown > 0:
            self._cooldown_until = time.monotonic() + cooldown

    def _chat_url(self) -> str:
        base = self._settings.llm_base_url.strip().rstrip("/")
        if not base:
            base = "https://api.deepseek.com/v1"
        if base.endswith("/chat/completions"):
            return base
        if base.endswith("/v1"):
            return f"{base}/chat/completions"
        return f"{base}/v1/chat/completions"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._settings.llm_api_key.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    self._settings.llm_timeout_seconds,
                    connect=self._settings.llm_connect_timeout_seconds,
                )
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        self._client = None

    # ------------------------------------------------------------------
    # 沙箱回退
    # ------------------------------------------------------------------
    def _sandbox_fallback(
        self,
        sandbox_text: str,
        started: float,
        reason: str | None = None,
    ) -> LLMResponse:
        return LLMResponse(
            content=sandbox_text,
            mode="sandbox",
            model=SANDBOX_MODEL_NAME,
            fallback_reason=reason,
            latency_ms=_now_ms(started),
        )

    # ------------------------------------------------------------------
    # 文本补全
    # ------------------------------------------------------------------
    async def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        sandbox_text: str,
        temperature: float = 0.4,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        started = time.perf_counter()
        normalised = _normalise_messages(messages)

        if self.is_sandbox:
            return self._sandbox_fallback(sandbox_text, started)
        if self.circuit_open:
            return self._sandbox_fallback(sandbox_text, started, "real_llm_circuit_open")

        payload: dict[str, Any] = {
            "model": self._settings.llm_model,
            "messages": normalised,
            "temperature": temperature,
            "max_tokens": max_tokens or self._settings.llm_max_tokens,
            "stream": False,
        }
        if response_format is not None:
            payload["response_format"] = response_format

        try:
            client = await self._get_client()
            response = await client.post(
                self._chat_url(), headers=self._headers(), json=payload
            )
            if response.status_code >= 400:
                raise RuntimeError(
                    f"LLM HTTP {response.status_code}: {_preview(response.text)}"
                )
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("LLM 响应不是 JSON 对象")
            content = _extract_message_content(data)
            if not content:
                raise ValueError("LLM 返回空内容")
            usage = data.get("usage")
            return LLMResponse(
                content=content,
                mode="real",
                model=str(data.get("model") or self._settings.llm_model),
                latency_ms=_now_ms(started),
                usage=usage if isinstance(usage, dict) else None,
            )
        except Exception as exc:  # noqa: BLE001 - 自动降级是核心高可用机制
            self._trip_circuit()
            reason = f"{type(exc).__name__}: {_preview(str(exc), 220)}"
            logger.warning("真实 LLM 调用失败，自动切换沙箱：%s", reason)
            return self._sandbox_fallback(sandbox_text, started, reason)

    async def complete_json(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        sandbox_data: Mapping[str, Any] | BaseModel,
        schema: type[BaseModel] | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> tuple[dict[str, Any], LLMResponse]:
        """返回 (结构化 dict, LLMResponse)。

        真实模式会请求 JSON object，并对返回内容做 schema 校验；
        任意解析或校验失败都会无缝回退到调用方提供的 sandbox_data。
        """
        if isinstance(sandbox_data, BaseModel):
            fallback_data = sandbox_data.model_dump(mode="json")
        elif isinstance(sandbox_data, Mapping):
            fallback_data = dict(sandbox_data)
        else:
            raise TypeError("sandbox_data 必须是 Pydantic 模型或映射")

        fallback_text = json.dumps(fallback_data, ensure_ascii=False)
        response = await self.complete(
            messages,
            sandbox_text=fallback_text,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )

        try:
            parsed = _extract_json_object(response.content)
            if schema is not None:
                validated = schema.model_validate(parsed)
                parsed = validated.model_dump(mode="json")
            return parsed, response
        except (ValueError, ValidationError, json.JSONDecodeError) as exc:
            reason = f"structured_output_fallback: {type(exc).__name__}: {_preview(str(exc), 180)}"
            logger.warning("LLM JSON 解析/校验失败，回退沙箱结构化数据：%s", reason)
            return fallback_data, replace(
                response,
                content=fallback_text,
                mode="sandbox",
                model=SANDBOX_MODEL_NAME,
                fallback_reason=reason,
            )

    # ------------------------------------------------------------------
    # 流式补全（供 Step 2/3 的逐 token 打字机效果使用）
    # ------------------------------------------------------------------
    async def stream(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        sandbox_text: str,
        temperature: float = 0.4,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        started = time.perf_counter()
        normalised = _normalise_messages(messages)

        if self.is_sandbox or self.circuit_open:
            for chunk in _chunk_text(sandbox_text):
                yield chunk
                await asyncio.sleep(0)
            return

        payload: dict[str, Any] = {
            "model": self._settings.llm_model,
            "messages": normalised,
            "temperature": temperature,
            "max_tokens": max_tokens or self._settings.llm_max_tokens,
            "stream": True,
        }
        had_content = False
        try:
            client = await self._get_client()
            async with client.stream(
                "POST", self._chat_url(), headers=self._headers(), json=payload
            ) as response:
                if response.status_code >= 400:
                    body = await response.aread()
                    raise RuntimeError(
                        f"LLM HTTP {response.status_code}: "
                        f"{_preview(body.decode('utf-8', errors='replace'))}"
                    )
                async for raw_line in response.aiter_lines():
                    line = raw_line.strip()
                    if not line or line.startswith(":"):
                        continue
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    choices = chunk.get("choices") if isinstance(chunk, dict) else None
                    if not isinstance(choices, list) or not choices:
                        continue
                    delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
                    if not isinstance(delta, dict):
                        continue
                    content = delta.get("content")
                    if isinstance(content, str) and content:
                        had_content = True
                        yield content
        except Exception as exc:  # noqa: BLE001
            self._trip_circuit()
            reason = f"{type(exc).__name__}: {_preview(str(exc), 220)}"
            logger.warning("LLM 流式调用失败，自动切换沙箱：%s", reason)
            if not had_content:
                for chunk in _chunk_text(sandbox_text):
                    yield chunk
                    await asyncio.sleep(0)
        logger.debug("LLM stream finished in %.2f ms", _now_ms(started))

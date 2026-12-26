"""Bounded LiteLLM dispatch; all SDK hidden retries/fallbacks are disabled.

Policy lives here so evaluator calls, fallback attempts and escalation share one
budget. LiteLLM Router performs each individual model dispatch.
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from .adapters.common import env, optional
from .config import Config
from .errors import BudgetExceeded, ConfigurationError, GuardrailBlocked, IntegrationError
from .streaming import Progress
from .types import CallResult

logger = logging.getLogger(__name__)


@dataclass
class Budget:
    max_calls: int
    deadline: float
    calls: int = 0
    trace: list[dict[str, Any]] = field(default_factory=list)
    compression_cache: dict[str, str] = field(default_factory=dict)
    originals: dict[str, str] = field(default_factory=dict)
    guarded: set[tuple[str, str]] = field(default_factory=set)
    meter_embeddings: bool = True

    @classmethod
    def from_config(cls, config: Config) -> Budget:
        return cls(
            config.limits.max_total_model_calls, time.monotonic() + config.limits.request_deadline_seconds
        )

    @classmethod
    def for_ingestion(cls, config: Config) -> Budget:
        # Embedding batches grow with the document, which max_file_bytes already bounds; other model
        # calls keep the shared limit.
        return cls(
            config.limits.max_total_model_calls,
            time.monotonic() + config.limits.ingestion_deadline_seconds,
            meter_embeddings=False,
        )

    def remaining(self) -> float:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise BudgetExceeded("Request deadline exceeded")
        return left

    def consume(self, alias: str, operation: str) -> None:
        self.remaining()
        if self.calls >= self.max_calls:
            raise BudgetExceeded("Model call budget exhausted")
        self.calls += 1
        self.trace.append(
            {"event": "model_dispatch", "alias": alias, "operation": operation, "attempt": self.calls}
        )


def prompt_json(value: Any) -> str:
    """JSON for a model: real characters, not \\uXXXX escapes that cost about six times as much."""
    text = json.dumps(value, default=str, ensure_ascii=False)
    return text.encode("utf-8", "replace").decode("utf-8")  # PDFs can yield unencodable surrogates


# Hashes, scores and settings are for the caller; the model needs content and provenance only.
MODEL_FIELDS = ("id", "kind", "text", "source", "page", "section", "metadata", "fetched_at")


def evidence_view(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            **{key: entry[key] for key in MODEL_FIELDS if entry.get(key) not in (None, {})},
            **{key: True for key in ("truncated", "compressed") if entry.get(key)},
        }
        for entry in evidence
    ]


class LiteLLMGateway:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.sdk: Any = None
        self.routers: dict[str, Any] = {}

    def _router(self, alias: str) -> Any:
        if alias not in self.routers:
            if self.sdk is None:
                os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
                self.sdk = optional("litellm", "llm")
                self.sdk.telemetry = False
            m = self.config.models[alias]
            entries = m.deployments or [m]
            deployments = []
            for deployment in entries:
                params: dict[str, Any] = {
                    "model": deployment.model or env(deployment.model_env),
                    "max_retries": 0,
                }
                own_server = deployment.api_base or deployment.api_base_env
                if own_server:
                    params["api_base"] = deployment.api_base or env(deployment.api_base_env)
                if deployment.api_key_env:
                    params["api_key"] = env(deployment.api_key_env)
                elif own_server and not os.environ.get("OPENAI_API_KEY"):
                    params["api_key"] = "not-needed"  # the client insists on one; self-hosted servers do not
                if m.deployments:
                    params["weight"] = deployment.weight
                    for key in ("rpm", "tpm"):
                        if getattr(deployment, key) is not None:
                            params[key] = getattr(deployment, key)
                entry = {"model_name": alias, "litellm_params": params}
                if m.deployments:
                    entry["model_info"] = {"id": f"{alias}:{deployment.name}"}
                deployments.append(entry)
            routing = self.config.routing
            routing_kwargs = {}
            if routing.enabled:
                routing_kwargs.update(
                    routing_strategy=routing.strategy,
                    cooldown_time=routing.cooldown_seconds,
                    allowed_fails=routing.allowed_failures,
                )
                if routing.redis_url_env:
                    routing_kwargs["redis_url"] = env(routing.redis_url_env)
            self.routers[alias] = self.sdk.Router(
                model_list=deployments,
                num_retries=0,
                max_fallbacks=0,
                fallbacks=[],
                context_window_fallbacks=[],
                content_policy_fallbacks=[],
                disable_cooldowns=not routing.enabled or routing.cooldown_seconds == 0,
                **routing_kwargs,
            )
        return self.routers[alias]

    def _dispatch(
        self, alias: str, operation: str, budget: Budget, progress: Progress | None = None, **kwargs: Any
    ) -> tuple[Any, str]:
        alternatives = self.config.fallback.models.get(alias, []) if self.config.fallback.enabled else []
        # Embeddings cannot fallback to a different embedding space.
        aliases = [alias] + (alternatives if operation == "completion" else [])
        retries = self.config.retry.attempts if self.config.retry.enabled else 0
        for chosen in aliases:
            for attempt in range(retries + 1):
                router = self._router(chosen)
                model_config = self.config.models[chosen]
                extra = dict(kwargs)
                if operation == "completion":
                    extra["max_tokens"] = model_config.max_tokens
                    if model_config.temperature is not None:
                        extra["temperature"] = model_config.temperature
                    if self.config.guardrails.enabled and self.config.guardrails.mode == "litellm_proxy":
                        if not model_config.guardrails:
                            raise ConfigurationError("Every dispatched gateway model needs guardrails")
                        extra["extra_body"] = {"guardrails": model_config.guardrails}
                budget.consume(chosen, operation)
                try:
                    result = getattr(router, operation)(
                        model=chosen,
                        timeout=min(self.config.limits.model_timeout_seconds, budget.remaining()),
                        num_retries=0,
                        max_retries=0,
                        disable_fallbacks=True,
                        **extra,
                    )
                    if progress is not None:
                        result = self._read(result, chosen, budget, progress)
                    budget.remaining()
                    usage = getattr(result, "usage", None)
                    usage_dict = usage.model_dump() if hasattr(usage, "model_dump") else {}
                    budget.trace.append(
                        {
                            "event": "model_success",
                            "alias": chosen,
                            "actual_model": getattr(result, "model", chosen),
                            "usage": usage_dict,
                        }
                    )
                    return result, chosen
                except BudgetExceeded:
                    raise
                except Exception as exc:
                    # Only availability failures can use another model. Never fail open on policy errors.
                    content_error = getattr(self.sdk, "ContentPolicyViolationError", ())
                    status = getattr(exc, "status_code", None)
                    # Type and status only: provider messages can contain prompts or credentials.
                    failure = {"alias": chosen, "error_type": type(exc).__name__, "status_code": status}
                    logger.warning("model_call_failed", extra=failure)
                    if content_error and isinstance(exc, content_error):
                        raise GuardrailBlocked("Model/gateway policy rejected the request") from None
                    retry_types = tuple(
                        getattr(self.sdk, name)
                        for name in (
                            "Timeout",
                            "RateLimitError",
                            "ServiceUnavailableError",
                            "InternalServerError",
                            "APIConnectionError",
                        )
                        if isinstance(getattr(self.sdk, name, None), type)
                    )
                    if status in (401, 403) or not isinstance(exc, retry_types):
                        budget.trace.append({"event": "model_error", **failure})
                        raise IntegrationError(
                            "Model call failed; no availability fallback applied"
                        ) from None
                    budget.trace.append(
                        {"event": "model_unavailable", "alias": chosen, "error_type": type(exc).__name__}
                    )
                    if attempt < retries:
                        delay = self.config.retry.backoff_seconds * (2**attempt)
                        if delay >= budget.remaining():
                            raise BudgetExceeded("Insufficient time for retry") from None
                        time.sleep(delay)
        raise IntegrationError("All configured model attempts failed")

    def _read(self, stream: Any, alias: str, budget: Budget, progress: Progress) -> Any:
        """Pass the words on as they arrive. The result looks like that of a call without streaming."""
        started, limit = time.monotonic(), self.config.limits.model_timeout_seconds
        progress.discard()  # of an attempt that broke off
        pieces, usage, model, finish = [], None, alias, None
        try:
            for chunk in stream:
                budget.remaining()
                if time.monotonic() - started > limit:
                    raise self.sdk.Timeout("The model took too long", model=alias, llm_provider="")
                usage = getattr(chunk, "usage", None) or usage
                model = getattr(chunk, "model", None) or model
                finish = (chunk.choices and getattr(chunk.choices[0], "finish_reason", None)) or finish
                piece = chunk.choices[0].delta.content if chunk.choices else None
                if piece:
                    pieces.append(piece)
                    progress.text(piece)
        finally:
            close = getattr(stream, "close", None)
            if close is not None:
                close()
        progress.finish()
        choice = SimpleNamespace(message=SimpleNamespace(content="".join(pieces)), finish_reason=finish)
        return SimpleNamespace(choices=[choice], usage=usage, model=model)

    def stream(
        self, alias: str, messages: list[dict[str, Any]], budget: Budget, progress: Progress
    ) -> CallResult:
        """Like call, and shows the words while the model writes them."""
        more = {"stream": True, "stream_options": {"include_usage": True}}
        response, chosen = self._dispatch(alias, "completion", budget, progress, messages=messages, **more)
        return self._text(response, chosen)

    def call(self, alias: str, messages: list[dict[str, Any]], budget: Budget) -> CallResult:
        response, chosen = self._dispatch(alias, "completion", budget, messages=messages)
        return self._text(response, chosen)

    @staticmethod
    def _text(response: Any, chosen: str) -> CallResult:
        content = response.choices[0].message.content
        if not isinstance(content, str) or not content.strip():
            if LiteLLMGateway._cut_off(response):  # such as a reasoning model that was still thinking
                raise IntegrationError("Model reached max_tokens before it wrote any text")
            raise IntegrationError("Model returned no text")
        return LiteLLMGateway._result(content, response, chosen)

    @staticmethod
    def _cut_off(response: Any) -> bool:
        return (
            getattr(response.choices[0], "finish_reason", None) == "length"
        )  # the same word for all providers

    @staticmethod
    def _result(content: str, response: Any, chosen: str) -> CallResult:
        usage = response.usage.model_dump() if getattr(response, "usage", None) else {}
        return CallResult(content, chosen, usage, LiteLLMGateway._cut_off(response))

    def call_structured(
        self, alias: str, messages: list[dict[str, Any]], budget: Budget, schema: dict[str, Any]
    ) -> CallResult:
        response, chosen = self._dispatch(
            alias,
            "completion",
            budget,
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "rag_answer", "strict": True, "schema": schema},
            },
        )
        content = response.choices[0].message.content
        if not isinstance(content, str):
            raise IntegrationError("Model returned no structured content")
        return self._result(content, response, chosen)

    def embed(self, alias: str, texts: list[str], budget: Budget) -> list[list[float]]:
        response, _ = self._dispatch(alias, "embedding", budget, input=texts)
        ordered = sorted(
            response.data, key=lambda item: item["index"] if isinstance(item, dict) else item.index
        )
        return [list(item["embedding"] if isinstance(item, dict) else item.embedding) for item in ordered]

    def close(self) -> None:
        for router in self.routers.values():
            if hasattr(router, "reset"):
                router.reset()
        self.routers.clear()


class Embedder:
    def __init__(self, config: Config, gateway: Any) -> None:
        self.config, self.gateway, self.local = config, gateway, None

    def encode(self, texts: list[str], budget: Budget) -> list[list[float]]:
        cfg = self.config.embeddings
        result: list[list[float]] = []
        for start in range(0, len(texts), cfg.batch_size):
            batch = texts[start : start + cfg.batch_size]
            budget.remaining()
            before, limit = budget.calls, budget.max_calls
            if not budget.meter_embeddings:
                budget.max_calls += 1 + (self.config.retry.attempts if self.config.retry.enabled else 0)
            if cfg.provider == "litellm":
                vectors = self.gateway.embed(cfg.model, batch, budget)
            else:
                if self.local is None:
                    sdk = optional("sentence_transformers", "local-models")
                    self.local = sdk.SentenceTransformer(cfg.model, trust_remote_code=False)
                budget.consume(cfg.model, "local_embedding")
                vectors = self.local.encode(batch, normalize_embeddings=True).tolist()
            if len(vectors) != len(batch) or any(
                len(v) != cfg.dimensions or not all(math.isfinite(x) for x in v) or not any(x != 0 for x in v)
                for v in vectors
            ):
                raise IntegrationError("Embedding count, dimension, or numeric values are invalid")
            result.extend(vectors)
            if not budget.meter_embeddings:
                budget.max_calls = limit + budget.calls - before
            budget.remaining()
        return result


def parse_json(text: str) -> dict[str, Any]:
    # Permit one enclosing JSON code fence, never scrape a partial object out of prose.
    value = text.strip()
    if value.startswith("```json\n") and value.endswith("```"):
        value = value[8:-3].strip()
    try:
        result = json.loads(value)
    except ValueError as exc:
        raise IntegrationError("Model returned invalid JSON") from exc
    if not isinstance(result, dict):
        raise IntegrationError("Model must return a JSON object")
    return result

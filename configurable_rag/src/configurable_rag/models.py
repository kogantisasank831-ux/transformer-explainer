"""Bounded LiteLLM dispatch; all SDK hidden retries/fallbacks are disabled.

Policy lives here so evaluator calls, fallback attempts and escalation share one
budget. LiteLLM Router performs each individual model dispatch.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from typing import Any

from .adapters.common import env, optional
from .config import Config
from .errors import BudgetExceeded, ConfigurationError, GuardrailBlocked, IntegrationError
from .types import CallResult


@dataclass
class Budget:
    max_calls: int
    deadline: float
    calls: int = 0
    trace: list[dict[str, Any]] = field(default_factory=list)
    compression_cache: dict[str, str] = field(default_factory=dict)
    originals: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_config(cls, config: Config) -> Budget:
        return cls(
            config.limits.max_total_model_calls, time.monotonic() + config.limits.request_deadline_seconds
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


class LiteLLMGateway:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.sdk: Any = None
        self.routers: dict[str, Any] = {}

    def _router(self, alias: str) -> Any:
        if alias not in self.routers:
            if self.sdk is None:
                import os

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
                if deployment.api_base_env:
                    params["api_base"] = env(deployment.api_base_env)
                if deployment.api_key_env:
                    params["api_key"] = env(deployment.api_key_env)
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

    def _dispatch(self, alias: str, operation: str, budget: Budget, **kwargs: Any) -> tuple[Any, str]:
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
                    extra.update(temperature=model_config.temperature, max_tokens=model_config.max_tokens)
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
                    status = getattr(exc, "status_code", None)
                    if status in (401, 403) or not isinstance(exc, retry_types):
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

    def call(self, alias: str, messages: list[dict[str, Any]], budget: Budget) -> CallResult:
        response, chosen = self._dispatch(alias, "completion", budget, messages=messages)
        content = response.choices[0].message.content
        if not isinstance(content, str) or not content.strip():
            raise IntegrationError("Model returned no text")
        return CallResult(
            content, chosen, response.usage.model_dump() if getattr(response, "usage", None) else {}
        )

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
        return CallResult(content, chosen)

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

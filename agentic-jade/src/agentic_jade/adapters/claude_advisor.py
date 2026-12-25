"""Claude as the advisor, through the Anthropic API, which enforces the answer's schema."""

from __future__ import annotations

from typing import Literal

import anthropic
from pydantic import ValidationError

from agentic_jade.adapters.llm_advisor import SYSTEM, Answer, LLMAdvisor
from agentic_jade.common.errors import AdvisorError

DEFAULT_MODEL = "claude-opus-5-6"
Effort = Literal["low", "medium", "high", "xhigh", "max"]


class ClaudeAdvisor(LLMAdvisor):
    def __init__(self, model: str = DEFAULT_MODEL, *, client: anthropic.Anthropic | None = None,
                 effort: Effort = "medium", timeout: float = 120.0) -> None:
        self.model, self._effort = model, effort
        self.source = model
        self.calls = self.input_tokens = self.output_tokens = 0
        try:
            self._client = (client or anthropic.Anthropic()).with_options(timeout=timeout)
        except anthropic.AnthropicError as error:
            raise AdvisorError(f"no Claude client: {error}", permanent=True) from error

    def _answer(self, schema: type[Answer], message: str) -> Answer:
        self.calls += 1
        try:
            response = self._client.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM,
                output_config={"effort": self._effort},
                messages=[{"role": "user", "content": message}],
                output_format=schema,
            )
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError,
                anthropic.BadRequestError) as error:
            raise AdvisorError(f"{type(error).__name__} {error.status_code}", permanent=True) from error
        except anthropic.APIError as error:
            raise AdvisorError(type(error).__name__) from error
        except (ValidationError, ValueError) as error:
            raise AdvisorError("the answer did not match the schema") from error
        except TypeError as error:  # how the SDK reports that it found no credentials
            if "authentication" not in str(error):
                raise
            raise AdvisorError("no Claude credentials found", permanent=True) from error
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise AdvisorError(f"no usable answer ({response.stop_reason})")
        return response.parsed_output

"""Any model behind an OpenAI-compatible chat API: OpenAI and many other providers, and local servers such as Ollama."""

from __future__ import annotations

import os

import openai

from agentic_jade.adapters.llm_advisor import LLMAdvisor
from agentic_jade.common.errors import AdvisorError

KEY_VARIABLE = "LLM_API_KEY"


class OpenAICompatibleAdvisor(LLMAdvisor):
    """With a `base_url`, the key comes from LLM_API_KEY, so that an OpenAI key is never sent to another provider."""

    def __init__(self, model: str, base_url: str | None = None, *, client: openai.OpenAI | None = None,
                 timeout: float = 120.0) -> None:
        super().__init__(self._chat, model)
        self.model = model
        try:
            if client is None and base_url:
                client = openai.OpenAI(base_url=base_url, api_key=os.environ.get(KEY_VARIABLE) or "none")
            self._client = (client or openai.OpenAI()).with_options(timeout=timeout)
        except openai.OpenAIError as error:
            raise AdvisorError("no credentials for the model: set OPENAI_API_KEY, or give a base_url and "
                               f"{KEY_VARIABLE}", permanent=True) from error

    def _chat(self, system: str, message: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": message}],
            )
        except (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError,
                openai.BadRequestError) as error:
            raise AdvisorError(f"{type(error).__name__} {error.status_code}", permanent=True) from error
        except openai.OpenAIError as error:
            raise AdvisorError(type(error).__name__) from error
        text = response.choices[0].message.content if response.choices else None
        if not text:
            raise AdvisorError("the model returned no text")
        return text

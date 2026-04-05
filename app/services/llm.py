from __future__ import annotations

from collections.abc import AsyncIterator, Sequence

from openai import AsyncOpenAI

from app.core.config import get_settings
from app.models.chat import ChatMessage


class LLMService:
    def __init__(self) -> None:
        settings = get_settings()
        self._settings = settings
        self._client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    async def stream_chat_response(
        self, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[str]:
        request_messages = []
        if self._settings.system_prompt:
            request_messages.append(
                {"role": "system", "content": self._settings.system_prompt}
            )

        request_messages.extend(
            {"role": message.role, "content": message.content} for message in messages
        )

        stream = await self._client.chat.completions.create(
            model=self._settings.openai_model,
            temperature=self._settings.openai_temperature,
            top_p=self._settings.openai_top_p,
            max_tokens=self._settings.openai_max_tokens,
            messages=request_messages,
            stream=True,
            extra_body={
                "reasoning_effort": self._settings.openai_reasoning_effort,
            },
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                yield delta


llm_service = LLMService()

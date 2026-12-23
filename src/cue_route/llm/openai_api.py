"""OpenAI Responses API로 형식이 정해진 답을 받는다.

하는 일
1. responses.parse를 store=False로 부른다. 도구는 주지 않는다.
2. 거절은 LLMError, 빈 답은 한 번 다시 묻는다.

근거: docs/09-models.md 2절 · docs/05-security.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import os
from typing import Any

from cue_route.llm.base import API_TIMEOUT, api_error, guarded, retry_once
from cue_route.ports import LLMAuthError, LLMError, T
from cue_route.usage import Usage, from_openai


class OpenAIClient:
    provider = "openai"

    def __init__(self, model: str, client: Any = None) -> None:
        self.model = model
        self.answered_model: str | None = None
        self.usage = Usage()
        if client is None:
            key = os.environ.get("OPENAI_API_KEY")
            if not key:
                raise LLMAuthError("OPENAI_API_KEY가 없어요")
            import openai  # SDK는 이 파일 안에서만 가져온다

            client = openai.OpenAI(api_key=key, timeout=API_TIMEOUT, max_retries=1)
        self._client = client

    def structured(self, system: str, user: str, schema: type[T]) -> T:
        return retry_once(lambda: self._once(system, user, schema))

    def _once(self, system: str, user: str, schema: type[T]) -> T:
        try:
            response = self._client.responses.parse(
                model=self.model, text_format=schema, store=False,
                input=[{"role": "system", "content": guarded(system)}, {"role": "user", "content": user}])
        except ValueError:
            raise  # 형식 오류는 다시 묻는다
        except Exception as e:  # SDK 오류 종류가 많아 한곳에서 감싼다
            raise api_error(e, "OpenAI API", "OPENAI_API_KEY") from None
        self.answered_model = getattr(response, "model", None) or self.answered_model
        self.usage.add(**from_openai(getattr(response, "usage", None)))
        parsed = getattr(response, "output_parsed", None)
        if parsed is not None:
            return parsed
        parts = [p for item in getattr(response, "output", None) or [] for p in getattr(item, "content", None) or []]
        if any(getattr(p, "type", None) == "refusal" for p in parts):
            raise LLMError("OpenAI API가 답을 거절했어요")
        raise ValueError("답이 비었어요")

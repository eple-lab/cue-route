"""Gemini API(google-genai)로 형식이 정해진 답을 받는다.

하는 일
1. interactions.create에 JSON 스키마를 주고 output_text를 검사한다. 저장하지 않게 store=False.
2. 키는 직접 넘긴다. 도구는 주지 않는다.

근거: docs/09-models.md 2절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import os
from typing import Any

from cue_route.llm.base import API_TIMEOUT, api_error, guarded, retry_once
from cue_route.ports import LLMAuthError, T
from cue_route.usage import Usage


class GoogleClient:
    provider = "google"

    def __init__(self, model: str, client: Any = None) -> None:
        self.model = model
        self.answered_model: str | None = None
        self.usage = Usage()
        if client is None:
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise LLMAuthError("GEMINI_API_KEY가 없어요")
            from google import genai  # SDK는 이 파일 안에서만 가져온다

            client = genai.Client(api_key=key)
        self._client = client

    def structured(self, system: str, user: str, schema: type[T]) -> T:
        return retry_once(lambda: self._once(system, user, schema))

    def _once(self, system: str, user: str, schema: type[T]) -> T:
        try:
            answer = self._client.interactions.create(
                model=self.model, system_instruction=guarded(system), input=user, store=False, timeout=API_TIMEOUT,
                response_format={"type": "text", "mime_type": "application/json", "schema": schema.model_json_schema()})
        except Exception as e:  # SDK 오류 종류가 많아 한곳에서 감싼다
            raise api_error(e, "Gemini API", "GEMINI_API_KEY") from None
        self.answered_model = getattr(answer, "model", None) or self.answered_model
        self.usage.add()  # 토큰 항목의 이름을 확인하지 못해 호출 수만 센다
        text = getattr(answer, "output_text", None) or ""
        if not text.strip():
            raise ValueError("답이 비었어요")
        return schema.model_validate_json(text)

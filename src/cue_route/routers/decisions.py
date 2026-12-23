"""OpenAI Decisions API 라우터.

하는 일
1. 조각마다 한 요청에 질문 셋(범주, 농담, 뜻 모름)을 묻는다. 6개까지 동시에.
2. 거절은 오류가 아니라 refused=True. 선택지는 config에서 만든다.

근거: docs/poc/06-decisions-router.md · D-0009

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import os
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from cue_route.llm.base import API_TIMEOUT, AUTH_CODES, status_of
from cue_route.models import OUT_OF_SCOPE, AppConfig, Decision, RouterItem
from cue_route.ports import LLMAuthError
from cue_route.prompts import GUARD, item_block
from cue_route.routers.manual import Manual, instructions
from cue_route.usage import Usage, from_openai

MODEL = "gpt-6-luna"  # Decisions API가 받는 모델
WORKERS = 6
JOKE = "[판단할 조각]에서 말하는 사람이 농담이나 과장된 말투로 말하고 있다."
UNCLEAR = "[판단할 조각]은 말이 끊겼거나 가리키는 것이 없어서, 앞뒤를 봐도 무슨 말인지 알 수 없다."


class DecisionsRouter:
    name = "decisions"

    def __init__(self, config: AppConfig, manual: Manual, use_manual: bool = True, client: Any = None) -> None:
        if client is None:
            key = os.environ.get("OPENAI_API_KEY")
            if not key:
                raise LLMAuthError("OPENAI_API_KEY가 없어요")
            from openai import OpenAI  # SDK는 쓸 때만 가져온다

            client = OpenAI(api_key=key, timeout=API_TIMEOUT, max_retries=1)
        self._client = client
        self.usage = Usage()
        choices = [{"value": r.name, "description": f"{r.label}: {r.description}"} for r in config.routes]
        choices.append({"value": OUT_OF_SCOPE, "description": "범위 밖: 위 범주 어디에도 들지 않는 말"})
        self._values = {c["value"] for c in choices}
        self._questions = [
            {"type": "choice", "name": "route", "choices": choices,
             "instructions": f"{GUARD}\n\n{instructions(config, manual, use_manual)}"},
            {"type": "predicate", "name": "joke", "instructions": f"{GUARD}\n\n{JOKE}"},
            {"type": "predicate", "name": "unclear", "instructions": f"{GUARD}\n\n{UNCLEAR}"},
        ]

    def classify(self, items: Sequence[RouterItem]) -> list[Decision]:
        with ThreadPoolExecutor(WORKERS) as pool:
            return list(pool.map(self._one, items))

    def _one(self, item: RouterItem) -> Decision:
        base = {"segment_id": item.segment.id, "router": self.name}
        try:
            r = self._client.decisions.create(model=MODEL, input=item_block(item), questions=self._questions)
            base["model"] = getattr(r, "model", None) or MODEL
            self.usage.add(**from_openai(getattr(r, "usage", None)))
            if any(a.type == "refusal" for a in r.answers):
                return Decision(**base, refused=True, reason="모델이 답을 거절함")
            answers = {a.name: a for a in r.answers}
            route = answers["route"]
            if route.choice not in self._values:
                return Decision(**base, error="bad_answer")
            top = sorted(route.probabilities, key=lambda p: -p.probability)[:2]
            return Decision(**base, route=route.choice, confidence=_ratio(route.confidence),
                            joke=_ratio(answers["joke"].probability), unclear=_ratio(answers["unclear"].probability),
                            reason=" · ".join(f"{p.value} {p.probability:.2f}" for p in top))
        except Exception as e:
            if status_of(e) in AUTH_CODES:
                raise LLMAuthError(f"Decisions API 인증, 권한 또는 모델 오류 (상태 코드 {status_of(e)})") from None
            return Decision(**base, error=type(e).__name__)


def _ratio(value: float) -> float:
    return min(1.0, max(0.0, float(value)))

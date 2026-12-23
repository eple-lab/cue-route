"""LLM(기본 claude CLI)에 조각 여러 개를 한 번에 보내는 라우터.

하는 일
1. 조각에 번호(조각 id)를 붙여 묶음으로 보낸다. 범주는 config에서 만든 enum.
2. 빠지거나 겹친 번호는 그 조각만, 호출이 실패하면 그 묶음 모두 error를 채운다.

근거: docs/poc/02-claude-cli-batch.md · D-0009

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from cue_route.models import OUT_OF_SCOPE, AppConfig, Decision, Ratio, RouterItem
from cue_route.ports import LLMAuthError, LLMClient, LLMError
from cue_route.prompts import item_block
from cue_route.routers.manual import Manual, instructions

BATCH = 20  # 한 번에 보내는 조각 수. 시간 제한 안에 답이 오게 한다

ASK = """
[답하는 법]
조각마다 하나씩, 받은 id를 그대로 적어 items로 답한다.
- route: 고른 범주
- confidence: 0~1. 어느 범주인지 애매하면 0.5 미만
- joke: 0~1. 말하는 사람이 농담이나 과장된 말투인 정도
- unclear: 0~1. 말이 끊겼거나 가리키는 것이 없어, 앞뒤를 봐도 무슨 말인지 알 수 없는 정도
- rule: 근거가 된 매뉴얼 규칙 번호(예: 3.1). 없으면 null
- reason: 짧은 한 문장"""


def route_names(config: AppConfig) -> tuple[str, ...]:
    return tuple(r.name for r in config.routes) + (OUT_OF_SCOPE,)


def answer_schema(config: AppConfig) -> type[BaseModel]:
    item = create_model(
        "Answer", __config__=ConfigDict(extra="forbid"), id=(str, ...), route=(Literal[route_names(config)], ...),
        confidence=(Ratio, ...), joke=(Ratio, ...), unclear=(Ratio, ...), rule=(str | None, ...), reason=(str, ...))
    return create_model("Answers", __config__=ConfigDict(extra="forbid"), items=(list[item], Field(...)))


class LLMRouter:
    name = "claude_cli"

    def __init__(self, llm: LLMClient, config: AppConfig, manual: Manual, use_manual: bool = True,
                 batch: int = BATCH) -> None:
        self._llm = llm
        self._rules = manual.rules if use_manual else {}
        self._system = instructions(config, manual, use_manual) + "\n" + ASK
        self._schema = answer_schema(config)
        self._batch = batch

    def classify(self, items: Sequence[RouterItem]) -> list[Decision]:
        return [d for i in range(0, len(items), self._batch) for d in self._classify(items[i:i + self._batch])]

    def _classify(self, items: Sequence[RouterItem]) -> list[Decision]:
        user = "\n".join(item_block(x, id=x.segment.id) for x in items)
        try:
            answers = self._llm.structured(self._system, user, self._schema).items
        except LLMAuthError:
            raise
        except Exception as e:
            kind = "llm_error" if isinstance(e, LLMError) else type(e).__name__
            return [Decision(segment_id=x.segment.id, router=self.name, error=kind) for x in items]
        seen = Counter(a.id for a in answers)
        got = {a.id: a for a in answers if seen[a.id] == 1}
        model = getattr(self._llm, "answered_model", None) or self._llm.model
        out = []
        for x in items:
            a = got.get(x.segment.id)
            if a is None:
                out.append(Decision(segment_id=x.segment.id, router=self.name, model=model, error="missing_answer"))
                continue
            rule = (a.rule or "").strip()
            out.append(Decision(segment_id=x.segment.id, router=self.name, model=model, route=a.route,
                                confidence=a.confidence, joke=a.joke, unclear=a.unclear, reason=a.reason,
                                rule=rule if rule in self._rules else None))
        return out

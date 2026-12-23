"""질의응답 정리.

하는 일
1. 질문과 답을 짝짓는다.
2. 원문에 답이 없으면 answer는 None이다. 지어내지 않는다.

근거: 매뉴얼 3절 · docs/04-evaluation.md 3절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from cue_route.handlers.base import Draft, group_prompt, number_warnings, run_with_tools
from cue_route.models import Group, QAOutput, QAPair
from cue_route.ports import HandlerContext, HandlerResult, LLMError

SYSTEM = """대본에서 질문과 그 답을 짝지으세요.
- question: 물음을 짧게.
- answer: 원문에 나온 답. 원문에 답이 없으면 비워 두세요(null). 아는 지식으로 채우지 마세요.
- 이 조각이 바로 앞의 물음에 답하는 말이면, 앞을 읽어 그 물음을 question에 적으세요. 이 조각이 답이 아니면 앞뒤의 물음을 가져오지 마세요."""


class PairDraft(Draft):
    question: str
    answer: str | None = None


class QADraft(Draft):
    pairs: list[PairDraft]


def handle(group: Group, ctx: HandlerContext) -> HandlerResult:
    seen: list[str] = []
    draft, calls = run_with_tools(SYSTEM, group_prompt(group), QADraft, ctx, group, seen)
    pairs = [
        QAPair(question=p.question.strip(), answer=(p.answer or "").strip() or None)
        for p in draft.pairs if p.question.strip()
    ]
    if not pairs:
        raise LLMError("empty_answer")
    written = "\n".join(f"{p.question}\n{p.answer or ''}" for p in pairs)
    warnings = number_warnings(written, "\n".join([group.text, *seen]))
    return HandlerResult(QAOutput(pairs=pairs), tuple(warnings), tuple(calls))

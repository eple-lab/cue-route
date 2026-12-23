"""개념·이론 정리.

하는 일
1. 핵심 한 줄, 설명, 공식, 비유를 노트로 만든다.
2. 시험 강조 표시는 원문에 그런 말이 있을 때만 켠다.

근거: 매뉴얼 1.3 · 3.2

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re

from cue_route.handlers.base import Draft, group_prompt, number_warnings, run_with_tools
from cue_route.models import Group, NoteOutput
from cue_route.ports import HandlerContext, HandlerResult, LLMError

SYSTEM = """대본의 개념 설명을 노트로 정리하세요.
- title: 핵심 한 줄. body: 쉬운 설명.
- formulas: 원문에서 말로 나온 공식만. 없으면 빈 목록.
- analogy: 원문에 비유가 있을 때만. 없으면 빈 글.
- exam_emphasis: 강사가 시험에 나온다고 강조했을 때만 true.
- 원문에 없는 설명을 더하지 마세요."""

_EXAM = re.compile(r"시험(?!\s*삼아|\s*해\s*보)|출제|기출|단골|꼭\s*외[우워]")


class NoteDraft(Draft):
    title: str
    body: str
    formulas: list[str] = []
    analogy: str = ""
    exam_emphasis: bool = False


def handle(group: Group, ctx: HandlerContext) -> HandlerResult:
    seen: list[str] = []
    draft, calls = run_with_tools(SYSTEM, group_prompt(group), NoteDraft, ctx, group, seen)
    title, body = draft.title.strip(), draft.body.strip()
    if not title or not body:
        raise LLMError("empty_answer")
    note = NoteOutput(
        title=title,
        body=body,
        formulas=[f.strip() for f in draft.formulas if f.strip()],
        analogy=draft.analogy.strip(),
        exam_emphasis=draft.exam_emphasis and bool(_EXAM.search(group.text)),
    )
    written = "\n".join([note.title, note.body, *note.formulas, note.analogy])
    warnings = number_warnings(written, "\n".join([group.text, *seen]))
    return HandlerResult(note, tuple(warnings), tuple(calls))

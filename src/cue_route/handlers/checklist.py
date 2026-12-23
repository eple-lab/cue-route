"""할 일·일정 정리.

하는 일
1. 모델은 할 일과 원문의 날짜 표현(due_text)만 뽑는다.
2. 날짜 계산과 status는 코드가 정한다.
3. 원문에 없는 날짜 표현은 버리고 "날짜 확인 필요"로 둔다.

근거: 매뉴얼 2절 · D-0013 · D-0019

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
from datetime import date

from cue_route.handlers.base import Draft, group_prompt, number_warnings, run_with_tools
from cue_route.models import ChecklistItem, ChecklistOutput, Group
from cue_route.ports import HandlerContext, HandlerResult, LLMError
from cue_route.tools.dates import resolve_date

SYSTEM = """대본에서 보는 사람이 해야 하거나 해 볼 일, 맞춰야 할 일정을 뽑으세요.
- task: 할 일을 짧게. 날짜를 계산해서 적지 마세요.
- due_text: 원문의 날짜 표현을 글자 그대로("다음 주 화요일"). 날짜 표현이 없으면 빈 글.
- 기한 없이 "해 보세요"라고 권하는 일도 넣으세요.
- 원문에 없는 할 일이나 날짜를 만들지 마세요."""

# due_text 바로 앞에 붙어 뜻을 바꾸는 말. 모델이 잘라 먹으면 다시 붙여서 계산한다.
_QUALIFIER = re.compile(
    r"(?:다다음주|다음주|이번주|지난주|저번주|매주|다다음달|다음달|이번달|다다음|다음|이번|지난|저번|"
    r"(?:\d{1,2}|[일이삼사오육유칠팔구십시]{1,2})월)$")


class TaskDraft(Draft):
    task: str
    due_text: str = ""


class ChecklistDraft(Draft):
    items: list[TaskDraft]


def _squash(text: str) -> str:
    return "".join(text.split())


def _due_date(due_text: str, sources: list[str], base: date | None) -> date | None:
    """원문에 나온 모든 자리의 계산이 같을 때만 날짜를 정한다."""
    needle = _squash(due_text)
    found = set()
    for source in map(_squash, sources):
        for m in re.finditer(re.escape(needle), source):
            qualifier = _QUALIFIER.search(source[:m.start()])
            found.add(resolve_date((qualifier[0] if qualifier else "") + due_text, base))
    return found.pop() if len(found) == 1 else None


def handle(group: Group, ctx: HandlerContext) -> HandlerResult:
    seen: list[str] = []
    draft, calls = run_with_tools(SYSTEM, group_prompt(group), ChecklistDraft, ctx, group, seen)
    sources = [group.text, *seen]
    items: list[ChecklistItem] = []
    warnings: list[str] = []
    for entry in draft.items:
        task, due_text = entry.task.strip(), entry.due_text.strip()
        if not task:
            continue
        due_date = None
        if not due_text:
            status = "no_deadline"
        elif not any(_squash(due_text) in _squash(s) for s in sources):
            due_text, status = "", "needs_check"
            warnings.append("원문에 없는 날짜 표현을 뺐어요")
        else:
            due_date = _due_date(due_text, sources, ctx.uploaded_on)
            status = "needs_check" if due_date is None else "past" if due_date < ctx.today else "dated"
        items.append(ChecklistItem(task=task, due_text=due_text, due_date=due_date, status=status))
    if not items:
        raise LLMError("empty_answer")
    warnings += number_warnings("\n".join(i.task for i in items), "\n".join(sources))
    return HandlerResult(ChecklistOutput(items=items), tuple(dict.fromkeys(warnings)), tuple(calls))

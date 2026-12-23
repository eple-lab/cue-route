"""할 일·일정 정리.

하는 일
1. 모델은 할 일과 원문의 날짜 표현(due_text)만 뽑는다.
2. 날짜 계산과 status는 코드가 정한다.
3. 원문에 없는 날짜 표현은 버리고 "날짜 확인 필요"로 둔다.

근거: 매뉴얼 2절 · D-0013 · D-0019

이력
2026-12-23  eple-lab (Claude)  처음 작성
2026-12-23  eple-lab (Claude)  날짜와 떨어져 있는 "올해, 내년"을 함께 봄(holdout에서 찾음)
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

# due_text 앞뒤에 붙어 뜻을 바꾸는 말. 모델이 잘라 먹으면 다시 붙여서 계산한다. (띄어쓰기를 없앤 글에서 찾는다)
_QUALIFIER = re.compile(
    r"(?:다다음주|다음주|이번주|지난주|저번주|매주|차주|내주|담주|다다음달|다음달|이번달|다다음|다음|이번|지난|저번|"
    r"올해|내년|작년|(?:\d{1,2}|[일이삼사오육유칠팔구십시]{1,2})월)$")
_AFTER = re.compile(
    r"^(?:까지|의)?(?:전날|하루전|다음날|이틀전|사흘전|일주일전|전주|전(?!까지)|이후|지나|뒤|후|쯤|무렵|경)")
_RANGE = re.compile(r"(다다음주|다음주|이번주)[월화수목금토일]요일부터$")
_EARLIER = re.compile(r"다음|지난|저번|차주|내주|담주|전주|이번|매주|격주|내년|작년|\d월")
_YEAR = re.compile(r"올해|내년|작년")
_MONTH = re.compile(r"(?:\d|[일이삼사오육유칠팔구십시])월(?!요일)")
_NUMBER_WORD = "영공일이삼사오육칠팔구십백천유시"


class TaskDraft(Draft):
    task: str
    due_text: str = ""


class ChecklistDraft(Draft):
    items: list[TaskDraft]


def _squash(text: str) -> str:
    return "".join(text.split())


def _places(due_text: str, source: str) -> list[tuple[str, str]]:
    """due_text가 나온 자리의 (앞글, 뒷글). 다른 숫자의 한 토막인 자리는 뺀다."""
    needle = _squash(due_text)
    places = []
    for m in re.finditer(r"\s*".join(map(re.escape, needle)), source):
        before, after = source[:m.start()], source[m.end():]
        first, last = needle[0], needle[-1]
        # "11월"의 "1월", "십일월"의 "일월", "15일"의 "5일"
        if (first.isdigit() or first in _NUMBER_WORD) and (
            re.search(rf"(?:[\d{_NUMBER_WORD}]|\d[.,])$", before) or re.search(r"[십백천]\s+$", before)
        ):
            continue
        if (last.isdigit() and re.match(r"\d", after)) or (last in "십백" and after[:1] in _NUMBER_WORD):
            continue
        if needle.endswith("내일") and after.lstrip().startswith("모레"):
            continue
        places.append((_squash(before), _squash(after)))
    return places


def _due_date(due_text: str, places: list[tuple[str, str]], base: date | None) -> date | None:
    """원문에 나온 모든 자리의 계산이 같을 때만 날짜를 정한다."""
    found = set()
    for before, after in places:
        qualifier = _QUALIFIER.search(before)
        prefix = qualifier[0] if qualifier else ""
        # "올해 발표가 사월 둘째 주 금요일"처럼 연도가 떨어져 있으면 붙여서 계산한다. 못 하면 날짜를 정하지 않는다.
        years = set(_YEAR.findall(re.split(r"[.?!]", before)[-1]))
        if not prefix and _MONTH.search(_squash(due_text)) and not _YEAR.search(due_text) and years:
            if len(years) > 1:
                return None
            prefix = years.pop() + " "
        # 요일만 있는데 같은 문장 앞에 "다음 주" 같은 말이 있으면 어느 주인지 따져야 한다.
        if not prefix and "요일" in due_text and not _EARLIER.search(due_text):
            sentence = re.split(r"[.?!]", before)[-1]
            week_range = _RANGE.search(sentence)
            if week_range:
                prefix = week_range[1]
            elif _EARLIER.search(sentence):
                return None
        suffix = _AFTER.match(after)
        found.add(resolve_date(prefix + due_text + (suffix[0] if suffix else ""), base))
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
        places = [p for source in sources for p in _places(due_text, source)] if due_text else []
        if not due_text:
            status = "no_deadline"
        elif not places:
            due_text, status = "", "needs_check"
            warnings.append("원문에 없는 날짜 표현을 뺐어요")
        else:
            due_date = _due_date(due_text, places, ctx.uploaded_on)
            status = "needs_check" if due_date is None else "past" if due_date < ctx.today else "dated"
        items.append(ChecklistItem(task=task, due_text=due_text, due_date=due_date, status=status))
    if not items:
        raise LLMError("empty_answer")
    warnings += number_warnings("\n".join(i.task for i in items), "\n".join(sources))
    return HandlerResult(ChecklistOutput(items=items), tuple(dict.fromkeys(warnings)), tuple(calls))

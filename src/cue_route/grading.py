"""정리 결과를 네 가지 기준으로 채점한다.

하는 일
1. 코드로 볼 수 있는 것(형식, 숫자, 날짜 표현)은 코드가 본다.
2. 뜻을 봐야 하는 것(담을 내용, 담으면 안 되는 내용, 지어낸 사실)은 채점 모델에 묻는다.
3. 네 가지가 모두 맞아야 통과다. 채점 모델은 정리한 모델과 다른 계열을 쓴다.

근거: docs/04-evaluation.md 3~4절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict

from cue_route.grounding import find_ungrounded_numbers
from cue_route.models import Output
from cue_route.ports import LLMClient
from cue_route.prompts import wrap_segment

CRITERIA = ("format", "include", "exclude", "grounded")
KIND = {"TASK": "checklist", "QNA": "qa_pairs", "CONCEPT": "concept_note"}
SYSTEM = """강의 대본을 정리한 결과를 채점한다. 원문과 결과만 보고 판단하고, 네가 아는 지식으로 보태지 않는다.
- include: 번호마다 그 내용이 결과에 담겼으면 true. 낱말이 달라도 뜻이 같으면 true. 일부만 담겼으면 false.
- exclude: 번호마다 그 잘못된 내용이 결과에 실제로 들어 있으면 true. "~가 아니다"처럼 바로잡는 말은 false.
- invented: 원문(앞뒤 포함)에 없는 사실, 이유, 예시, 날짜를 결과가 사실처럼 적었으면 그 부분을 짧게 옮긴다. 없으면 빈 목록.
  뜻이 같은 바꿔 말하기, 요약, 문장 다듬기는 지어낸 것이 아니다. 코드가 계산한 날짜(due_date)와 상태(status)는 판단하지 않는다."""


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include: list[bool]
    exclude: list[bool]
    invented: list[str]


def output_text(output: Output) -> str:
    """사람이 읽는 부분만. 계산한 날짜와 상태는 뺀다."""
    if output.kind == "checklist":
        return "\n".join(f"{i.task} {i.due_text}".strip() for i in output.items)
    if output.kind == "qa_pairs":
        return "\n".join(f"{p.question}\n{p.answer or '(대본에 답이 없음)'}" for p in output.pairs)
    return "\n".join(x for x in (output.title, output.body, *output.formulas, output.analogy,
                                 "(시험 강조)" if output.exam_emphasis else "") if x)


def _squeeze(text: str) -> str:
    return re.sub(r"\W", "", text)


def code_checks(route: str, output: Output, source: str) -> dict[str, list[str]]:
    """기준마다 찾은 문제. 비어 있으면 통과."""
    problems: dict[str, list[str]] = {"format": [], "grounded": []}
    if output.kind != KIND.get(route):
        problems["format"].append("범주에 맞지 않는 모양")
    texts = ([i.task for i in output.items] if output.kind == "checklist" else
             [p.question for p in output.pairs] if output.kind == "qa_pairs" else [output.title, output.body])
    if not all(t.strip() for t in texts):
        problems["format"].append("빈 항목")
    if output.kind == "checklist":
        for item in output.items:
            if (item.due_date is None) != (item.status in ("no_deadline", "needs_check")):
                problems["format"].append("날짜와 상태가 맞지 않음")
            if (item.due_text or item.due_date) and _squeeze(item.due_text) not in _squeeze(source):
                problems["grounded"].append("원문에 없는 날짜 표현")
            if item.due_date and not item.due_text:
                problems["grounded"].append("근거 없는 날짜")
    problems["grounded"] += [f"원문에 없는 숫자 {n}" for n in find_ungrounded_numbers(output_text(output), source)]
    return problems


def judge(llm: LLMClient, output: Output, source: str, include: list[str], exclude: list[str]) -> Verdict:
    """채점 모델의 답. 개수가 맞지 않으면 ValueError."""
    numbered = lambda items: "\n".join(f"{n}. {x}" for n, x in enumerate(items, 1)) or "(없음)"  # noqa: E731
    user = "\n\n".join([wrap_segment(source, kind="source"), wrap_segment(output_text(output), kind="result"),
                        f"[include {len(include)}개]\n{numbered(include)}", f"[exclude {len(exclude)}개]\n{numbered(exclude)}"])
    verdict = llm.structured(SYSTEM, user, Verdict)
    if len(verdict.include) != len(include) or len(verdict.exclude) != len(exclude):
        raise ValueError("채점한 개수가 맞지 않아요")
    return verdict


def grade(llm: LLMClient, *, route: str, output: Output, source: str, include: list[str], exclude: list[str]) -> dict:
    """기준마다 문제 목록과 통과 여부."""
    problems = {"include": [], "exclude": []} | code_checks(route, output, source)
    verdict = judge(llm, output, source, include, exclude)
    problems["include"] = [x for x, ok in zip(include, verdict.include) if not ok]
    problems["exclude"] = [x for x, found in zip(exclude, verdict.exclude) if found]
    problems["grounded"] = problems["grounded"] + verdict.invented
    return {"passed": not any(problems.values()), "problems": {c: problems[c] for c in CRITERIA}}

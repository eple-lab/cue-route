"""처리기 공통: 도구를 쓰는 대화와 결과 검사.

하는 일
1. 모델은 "도구 요청" 또는 "최종 답"을 정해진 형식으로 답한다. 실행과 입력 검사는 코드가 한다.
2. 묶음마다 도구는 3번까지다. 허용하지 않은 도구와 잘못된 입력은 실행하지 않고 횟수에 센다.
3. 도구 결과도 자료로 감싼다. 방어 지시문은 LLMClient가 붙인다.
4. 결과의 숫자가 원문에 없으면 경고를 만든다.

근거: D-0013 · docs/05-security.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
2026-12-24  eple-lab (Claude)  앞뒤에서 읽은 질문을 이 조각의 결과로 적던 문제 — 정리할 범위를 밝힘
"""
from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, ValidationError, create_model

from cue_route.grounding import find_ungrounded_numbers
from cue_route.models import Group
from cue_route.ports import HandlerContext
from cue_route.prompts import wrap_segment
from cue_route.tools import TOOLS
from cue_route.tools.transcript_tools import clock

T = TypeVar("T", bound=BaseModel)
MAX_TOOL_CALLS = 3
UNAVAILABLE = "쓸 수 없는 도구예요."
SCOPE = """
[정리할 범위]
- 처음에 받은 조각만 정리하세요. 더 읽은 앞뒤 대본은 뜻을 이해하는 데만 쓰고, 거기에만 있는 질문, 설명, 할 일을 결과에 넣지 마세요.
- 이 조각이 무엇에 대한 말인지는 앞뒤를 보고 밝혀도 돼요.
- 낱말은 되도록 원문에 나온 말을 그대로 쓰세요."""


class Draft(BaseModel):
    """모델 답의 바탕 모양."""

    model_config = ConfigDict(extra="forbid")


class ToolRequest(Draft):
    name: str
    input_json: str = "{}"  # 도구 입력을 JSON 글로 적는다


def group_prompt(group: Group) -> str:
    return "\n".join(wrap_segment(s.text, id=s.id, time=clock(s.start)) for s in group.segments)


def _tool_guide(names: list[str]) -> str:
    lines = [
        "필요하면 tool_request에 도구 이름(name)과 입력(input_json)을 적고 final은 비워 두세요.",
        f"답할 수 있으면 final에 답을 적고 tool_request는 비워 두세요. 도구는 {MAX_TOOL_CALLS}번까지예요.",
    ]
    for name in names:
        tool = TOOLS[name]
        fields = json.dumps(tool.input_model.model_json_schema()["properties"], ensure_ascii=False)
        lines.append(f"- {name}: {tool.description} 입력: {fields}")
    return "\n".join(lines)


def _run_tool(request: ToolRequest, names: list[str], ctx: HandlerContext, group: Group) -> str | None:
    """실행하지 않았으면 None."""
    if request.name not in names or len(request.input_json) > 1000:
        return None
    tool = TOOLS[request.name]
    try:
        args = tool.input_model.model_validate_json(request.input_json)
    except ValidationError:
        return None
    return tool.run(args, ctx, group)


def run_with_tools(
    system: str,
    user: str,
    schema: type[T],
    ctx: HandlerContext,
    group: Group,
    seen: list[str] | None = None,
) -> tuple[T, list[str]]:
    """(최종 답, 실행한 도구 이름). seen을 주면 도구로 읽은 대본을 담는다. LLMError는 그대로 올린다."""
    names = [n for n in ctx.tools if n in TOOLS]
    system += SCOPE
    calls: list[str] = []
    if names:
        step_schema = create_model(
            f"{schema.__name__}Step", __base__=Draft,
            tool_request=(ToolRequest | None, None), final=(schema | None, None),
        )
        step_system = f"{system}\n\n{_tool_guide(names)}"
        for _ in range(MAX_TOOL_CALLS):
            step = ctx.llm.structured(step_system, user, step_schema)
            if step.final is not None:
                return step.final, calls
            request = step.tool_request
            if request is None:
                break
            result = _run_tool(request, names, ctx, group)
            if result is None:
                user += "\n\n" + wrap_segment(UNAVAILABLE, kind="tool_result")
                continue
            calls.append(request.name)
            if seen is not None and TOOLS[request.name].reads_transcript:
                seen.append(re.sub(r"(?m)^\[\d+:\d\d\] ", "", result))  # 시각 숫자는 원문이 아니다
            user += "\n\n" + wrap_segment(result, kind="tool_result", tool=request.name)
        system = f"{system}\n\n도구는 더 쓸 수 없어요. 지금 가진 내용으로 답하세요."
    return ctx.llm.structured(system, user, schema), calls


def number_warnings(output_text: str, source_text: str) -> list[str]:
    return [f"원문에 없는 숫자가 있어요: {n}" for n in find_ungrounded_numbers(output_text, source_text)]

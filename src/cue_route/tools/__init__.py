"""정리하는 모델에 줄 수 있는 읽기 도구 목록.

하는 일
1. 도구의 이름, 모델에 보일 설명, 입력 모양, 실행 함수를 묶는다.
2. 여기에 없는 이름은 설정에서도, 모델 요청에서도 받지 않는다.

근거: D-0013

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from cue_route.tools import dates, transcript_tools


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    run: Callable[..., str]  # run(input, ctx: HandlerContext, group) -> str
    reads_transcript: bool = False  # 결과가 대본 원문이면 True


TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (
        Tool("resolve_date", "'다음 주 화요일' 같은 날짜 말을 영상 올린 날 기준으로 계산해요.",
             dates.ResolveDateInput, dates.run_resolve_date),
        Tool("get_context", "지금 묶음의 앞뒤 대본 조각을 읽어요. before, after는 0~5.",
             transcript_tools.ContextInput, transcript_tools.run_get_context, reads_transcript=True),
        Tool("search_transcript", "같은 대본에서 낱말(2~40자)이 든 조각을 찾아요.",
             transcript_tools.SearchInput, transcript_tools.run_search_transcript, reads_transcript=True),
    )
}

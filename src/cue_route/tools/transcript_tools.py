"""지금 열어 둔 대본을 읽는 도구 둘.

하는 일
1. get_context: 묶음 앞뒤 조각을 돌려준다.
2. search_transcript: 낱말이 든 조각을 최대 5개 찾는다. 정규식으로 해석하지 않는다.
3. 읽기만 한다. 파일, 웹, 명령은 건드리지 않는다.

근거: D-0013 · docs/05-security.md 2절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ContextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    before: int = Field(default=1, ge=0, le=5)
    after: int = Field(default=1, ge=0, le=5)


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=2, max_length=40)


def clock(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _lines(segments) -> str:
    return "\n".join(f"[{clock(s.start)}] {s.text}" for s in segments)


def run_get_context(args: ContextInput, ctx, group) -> str:
    ids = [s.id for s in ctx.segments]
    mine = [ids.index(s.id) for s in group.segments if s.id in ids]
    if not mine:
        return "앞뒤 조각이 없어요."
    first, last = min(mine), max(mine)
    around = [*ctx.segments[max(0, first - args.before):first], *ctx.segments[last + 1:last + 1 + args.after]]
    return _lines(around) or "앞뒤 조각이 없어요."


def run_search_transcript(args: SearchInput, ctx, group) -> str:
    needle = args.query.strip().casefold()
    if len(needle) < 2:
        return "낱말을 두 글자 이상 적어 주세요."
    hits = [s for s in ctx.segments if needle in s.text.casefold()][:5]
    return _lines(hits) or "찾은 조각이 없어요."

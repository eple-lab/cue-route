"""묶음 사이의 약속. 서로의 구현을 모르고 이 모양만 안다.

하는 일
1. 라우터, 다시 읽기, 모델 연결, 처리기의 함수 모양과 오류를 정한다.
2. 구현은 두지 않는다.

근거: docs/02-architecture.md 6절 · D-0012 · D-0013

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol, TypeVar

from pydantic import BaseModel

from cue_route.models import Decision, Group, Output, RouterItem, Segment

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """모델 호출 실패. 메시지에는 종류만 쓰고 경로, 키, 원문은 넣지 않는다."""


class LLMAuthError(LLMError):
    """키, 권한, 없는 모델. 다시 해도 안 되므로 실행 전체를 멈춘다."""


class LLMClient(Protocol):
    provider: str
    model: str

    def structured(self, system: str, user: str, schema: type[T]) -> T:
        """schema에 맞는 답 한 건. 형식이 틀리면 한 번만 다시 묻고, 그래도 틀리면 LLMError."""
        ...


class Router(Protocol):
    name: str

    def classify(self, items: Sequence[RouterItem]) -> list[Decision]:
        """items와 같은 순서, 같은 수의 답. 한 건이 실패하면 그 건만 error를 채운다. LLMAuthError만 밖으로 올린다."""
        ...


class Rechecker(Protocol):
    def __call__(self, item: RouterItem, around: Sequence[Segment], first: Decision) -> Decision:
        """앞뒤 조각을 함께 보고 한 번 더 판단한다. 정할 수 없으면 unclear=1.0. 실패하면 error를 채운다."""
        ...


@dataclass(frozen=True)
class HandlerContext:
    llm: LLMClient
    segments: Sequence[Segment]  # 지금 열어 둔 대본 전체
    uploaded_on: date | None  # 상대 날짜의 기준
    today: date  # "지난 일정" 판단용
    tools: tuple[str, ...]  # 이 범주에 허용된 도구 이름


@dataclass(frozen=True)
class HandlerResult:
    output: Output
    warnings: tuple[str, ...] = ()
    tool_calls: tuple[str, ...] = ()


# 처리기: 묶음 하나를 정리한다. 실패하면 LLMError를 올린다.
Handler = Callable[[Group, HandlerContext], HandlerResult]
# 사건을 받는 쪽. 파이프라인은 부른 스레드에서만 부른다.
Emit = Callable[[BaseModel], None]

"""모든 묶음이 함께 쓰는 데이터 모양.

하는 일
1. 대본 줄(Cue), 조각(Segment), 라우터의 답(Decision), 넘기기 결과(Outcome), 정리 결과(Result)를 정한다.
2. JSONL에 한 줄씩 쌓는 사건(event)의 모양을 정한다. 화면과 보고서는 이 사건만 읽는다.
3. 계산은 하지 않는다. 값의 범위만 검사한다.

근거: docs/02-architecture.md 3절 · D-0015

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

OUT_OF_SCOPE = "OUT_OF_SCOPE"
REVIEW = "REVIEW"
RESERVED_ROUTES = frozenset({OUT_OF_SCOPE, REVIEW})

Ratio = Annotated[float, Field(ge=0, le=1)]
Action = Literal["HANDLE", "REVIEW", "OUT_OF_SCOPE"]
HandoffReason = Literal["low_confidence", "unclear", "refused", "joke_task", "router_error", "unknown_route"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Cue(Model):
    """유튜브 대본 한 줄. t는 초."""

    t: int = Field(ge=0)
    text: str


class Segment(Model):
    """분류 단위. 말끝에서 자른 조각. end는 다음 조각의 시작이고 마지막은 None."""

    id: str  # "s001"부터
    start: int = Field(ge=0)
    end: int | None = None
    text: str
    lines: int = Field(ge=1)


class Lecture(Model):
    id: str
    course_id: str = "default"
    order: int = 1
    title: str
    video_id: str
    uploaded_on: date | None = None


class RouteConfig(Model):
    name: str
    label: str
    description: str
    handler: str
    tools: list[str] = []
    guard_joke: bool = False


class AppConfig(Model):
    version: str
    threshold: Ratio
    unclear_threshold: Ratio
    joke_threshold: Ratio
    routes: list[RouteConfig]


class RouterItem(Model):
    """라우터에 주는 한 건. text만 판단하고 prev와 next는 이해하는 데만 쓴다."""

    segment: Segment
    prev_text: str = ""
    next_text: str = ""


class Decision(Model):
    """라우터의 답. 넘길지는 정하지 않는다. 실패하면 error에 종류를 적고 route는 None."""

    segment_id: str
    route: str | None = None  # 설정의 범주 이름 또는 OUT_OF_SCOPE
    confidence: Ratio = 0.0
    joke: Ratio = 0.0
    unclear: Ratio = 0.0
    refused: bool = False
    reason: str = ""
    rule: str | None = None  # 매뉴얼 규칙 번호. 예: "3.1"
    router: str
    model: str | None = None  # 실제로 답한 모델 이름
    flagged: bool = False  # AI에게 시키는 말로 보이는 글이 있음(매뉴얼 4.4). 파이프라인이 채운다
    error: str | None = None  # 오류 종류만. 내용, 경로, 키는 넣지 않는다


class Outcome(Model):
    """넘기기 결과. REVIEW가 아니면 handoff는 None."""

    segment_id: str
    action: Action
    route: str | None = None  # HANDLE이면 범주 이름
    handoff: HandoffReason | None = None
    rechecked: bool = False


class Group(Model):
    """이웃한 같은 범주의 조각 묶음. 정리는 묶음마다 한 번 한다."""

    id: str  # "g001"부터. 첫 조각 순서
    route: str
    segments: list[Segment] = Field(min_length=1)

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.segments)


class ChecklistItem(Model):
    task: str
    due_text: str = ""  # 원문의 날짜 표현 그대로
    due_date: date | None = None
    status: Literal["dated", "past", "no_deadline", "needs_check"]


class ChecklistOutput(Model):
    kind: Literal["checklist"] = "checklist"
    items: list[ChecklistItem] = Field(min_length=1)


class QAPair(Model):
    question: str
    answer: str | None = None  # 원문에 답이 없으면 None


class QAOutput(Model):
    kind: Literal["qa_pairs"] = "qa_pairs"
    pairs: list[QAPair] = Field(min_length=1)


class NoteOutput(Model):
    kind: Literal["concept_note"] = "concept_note"
    title: str  # 핵심 한 줄
    body: str
    formulas: list[str] = []
    analogy: str = ""
    exam_emphasis: bool = False


Output = Annotated[ChecklistOutput | QAOutput | NoteOutput, Field(discriminator="kind")]


class Result(Model):
    """묶음 하나의 최종 결과. 화면의 카드 하나가 된다."""

    group_id: str
    segment_ids: list[str] = Field(min_length=1)
    start: int
    route: str | None = None  # 검토 대기면 None
    action: Action
    status: Literal["done", "failed", "skipped"]  # skipped: 라우팅만 확인, 검토 대기, 범위 밖
    output: Output | None = None
    warnings: list[str] = []  # 사람에게 보일 짧은 말. 예: "원문에 없는 숫자가 있어요: 30"
    tool_calls: list[str] = []  # 부른 도구 이름
    model: str | None = None
    picked_by_human: bool = False


# --- 사건(JSONL 한 줄) ---


class RunStarted(Model):
    type: Literal["run_started"] = "run_started"
    run_id: str
    lecture: Lecture
    cues: list[Cue]
    segments: list[Segment]
    routes: list[RouteConfig]
    config_version: str
    manual_version: str
    router: str
    route_only: bool
    threshold: Ratio
    unclear_threshold: Ratio
    joke_threshold: Ratio


class DecisionMade(Model):
    type: Literal["decision"] = "decision"
    decision: Decision


class OutcomeMade(Model):
    type: Literal["outcome"] = "outcome"
    outcome: Outcome


class ResultMade(Model):
    """같은 group_id가 다시 오면 나중 것이 이긴다(사람이 범주를 고른 경우)."""

    type: Literal["result"] = "result"
    result: Result


class RunFinished(Model):
    type: Literal["run_finished"] = "run_finished"
    seconds: float
    counts: dict[str, int]  # 범주 이름, REVIEW, OUT_OF_SCOPE마다 묶음 수
    usage: dict[str, dict[str, float]] = {}  # 단계(분류, 다시 읽기, 정리)마다 호출 수와 토큰


class RunSummary(Model):
    """지난 강의 목록의 한 줄."""

    run_id: str
    title: str
    video_id: str
    uploaded_on: date | None
    started_at: str
    status: Literal["running", "done", "failed"]
    route_only: bool
    router: str
    length: int  # 마지막 대본 줄의 초
    segments: int
    counts: dict[str, int]
    seconds: float | None


class RunFailed(Model):
    type: Literal["run_failed"] = "run_failed"
    message: str  # 화면에 그대로 보일 쉬운 말


Event = Annotated[RunStarted | DecisionMade | OutcomeMade | ResultMade | RunFinished | RunFailed, Field(discriminator="type")]


def to_line(event: BaseModel) -> dict[str, Any]:
    """사건을 JSON으로 쓸 수 있는 사전으로 바꾼다."""
    return event.model_dump(mode="json")

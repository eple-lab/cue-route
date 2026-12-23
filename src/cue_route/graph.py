"""설정으로 LangGraph 라우팅 그래프를 만들고 대본 전체를 처리한다.

하는 일
1. 분류 그래프: 라우터의 답을 넘기기 순서로 검사하고, 필요하면 한 번 더 읽는다.
2. 정리 그래프: 설정의 범주마다 노드를 만들어 묶음을 그 처리기로 보낸다.
3. run_pipeline: 묶어서 분류하고, 이웃한 같은 범주를 묶고, 사건을 부른 스레드에서 emit한다.

근거: docs/03-routing.md · D-0005 · D-0012 · D-0017 · D-0018

이력
2026-12-23  eple-lab (Claude)  처음 작성
2026-12-23  eple-lab (Claude)  한 묶음 안의 다시 읽기를 함께 돌림
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from cue_route.injection import looks_like_instruction
from cue_route.models import (
    OUT_OF_SCOPE,
    REVIEW,
    AppConfig,
    Decision,
    DecisionMade,
    Group,
    HandoffReason,
    Outcome,
    OutcomeMade,
    Result,
    ResultMade,
    RouteConfig,
    RouterItem,
    Segment,
)
from cue_route.ports import Emit, Handler, HandlerContext, LLMAuthError, Rechecker, Router

MAX_GROUP_CHARS = 1500
MAX_STEPS = 6  # 그래프가 도는 최대 걸음. 지금 가장 긴 길은 2걸음이라 넘으면 고친 코드가 잘못된 것이다
AROUND = 2  # 다시 읽을 때 함께 주는 앞뒤 조각 수
RECHECKABLE = {"refused", "low_confidence", "unclear", "joke_task"}
REASON_LABEL = {"refused": "거절", "low_confidence": "확신도 낮음", "unclear": "뜻 모름", "joke_task": "농담 속 할 일"}

MakeContext = Callable[[RouteConfig], HandlerContext]


class GateState(TypedDict, total=False):
    item: RouterItem
    around: list[Segment]
    decision: Decision
    outcome: Outcome
    reason: HandoffReason | None


class HandleState(TypedDict, total=False):
    group: Group
    picked: bool
    result: Result


def _handoff(decision: Decision, config: AppConfig) -> HandoffReason | None:
    """넘겨야 하는 처음 이유. 그대로 진행해도 되면 None."""
    if decision.error:
        return "router_error"
    if decision.refused:  # 거절은 범주가 비어 있어도 다시 읽는다
        return "refused"
    route = next((r for r in config.routes if r.name == decision.route), None)
    if route is None and decision.route != OUT_OF_SCOPE:
        return "unknown_route"
    if decision.confidence < config.threshold:
        return "low_confidence"
    if decision.unclear >= config.unclear_threshold:
        return "unclear"
    if route and route.guard_joke and decision.joke >= config.joke_threshold:
        return "joke_task"
    return None


def _outcome(decision: Decision, reason: HandoffReason | None, rechecked: bool) -> Outcome:
    if reason:
        return Outcome(segment_id=decision.segment_id, action="REVIEW", handoff=reason, rechecked=rechecked)
    if decision.route == OUT_OF_SCOPE:
        return Outcome(segment_id=decision.segment_id, action="OUT_OF_SCOPE", rechecked=rechecked)
    return Outcome(segment_id=decision.segment_id, action="HANDLE", route=decision.route, rechecked=rechecked)


def build_gate_graph(config: AppConfig, recheck: Rechecker | None, route_only: bool = False):
    """분류 그래프: check_handoff(넘길지 판단) → 필요하면 read_again(한 번 더 읽기) → 끝."""
    can_recheck = recheck is not None and not route_only

    def gate(state: GateState) -> GateState:
        reason = _handoff(state["decision"], config)
        return {"reason": reason, "outcome": _outcome(state["decision"], reason, False)}

    def again(state: GateState) -> GateState:
        first, reason = state["decision"], state["reason"]
        segment_id = state["item"].segment.id
        try:
            second = recheck(state["item"], state["around"], first)
        except LLMAuthError:
            raise
        except Exception:
            second = None
        if second is None or second.error:
            final, still = first.model_copy(update={"reason": _join(first, reason, "실패")}), reason
        else:
            still = reason if _handoff(second, config) else None
            final = second.model_copy(update={
                "segment_id": segment_id,
                "rule": second.rule or first.rule,
                "flagged": first.flagged,
                "reason": _join(first, reason, second.reason),
            })
        return {"decision": final, "outcome": _outcome(final, still, True)}

    def next_step(state: GateState) -> str:
        return "read_again" if can_recheck and state["reason"] in RECHECKABLE else END

    graph = StateGraph(GateState)
    graph.add_node("check_handoff", gate)
    graph.add_node("read_again", again)
    graph.add_edge(START, "check_handoff")
    graph.add_conditional_edges("check_handoff", next_step, ["read_again", END])
    graph.add_edge("read_again", END)
    return graph.compile().with_config(recursion_limit=MAX_STEPS)


def _join(first: Decision, reason: HandoffReason, second: str) -> str:
    before = REASON_LABEL[reason] + (f", {first.reason}" if first.reason else "")
    return f"처음: {before} / 다시 읽기: {second or '판단함'}"


def build_handle_graph(config: AppConfig, handlers: Mapping[str, Handler], make_context: MakeContext,
                       route_only: bool = False):
    """정리 그래프: 설정의 범주마다 노드가 하나씩 생긴다."""

    def result(state: HandleState, action: str, status: str, **more) -> HandleState:
        group = state["group"]
        return {"result": Result(
            group_id=group.id, segment_ids=[s.id for s in group.segments], start=group.segments[0].start,
            action=action, status=status, picked_by_human=state.get("picked", False), **more)}

    def handle(route: RouteConfig):
        def node(state: HandleState) -> HandleState:
            if route_only:
                return result(state, "HANDLE", "skipped", route=route.name)
            model = None
            try:
                context = make_context(route)
                model = context.llm.model
                done = handlers[route.handler](state["group"], context)
                return result(state, "HANDLE", "done", route=route.name, model=model, output=done.output,
                              warnings=list(done.warnings), tool_calls=list(done.tool_calls))
            except LLMAuthError:
                raise
            except Exception:  # 이 묶음만 실패로 남긴다. 예외 내용은 싣지 않는다
                return result(state, "HANDLE", "failed", route=route.name, model=model,
                              warnings=["정리하지 못했어요"])
        return node

    graph = StateGraph(HandleState)
    for route in config.routes:
        graph.add_node(route.name, handle(route))
    graph.add_node(REVIEW, lambda state: result(state, "REVIEW", "skipped"))
    graph.add_node(OUT_OF_SCOPE, lambda state: result(state, "OUT_OF_SCOPE", "skipped"))
    targets = [*(r.name for r in config.routes), REVIEW, OUT_OF_SCOPE]
    graph.add_conditional_edges(
        START, lambda state: state["group"].route if state["group"].route in targets else REVIEW, targets)
    for target in targets:
        graph.add_edge(target, END)
    return graph.compile().with_config(recursion_limit=MAX_STEPS)


def handle_group(group: Group, *, config: AppConfig, handlers: Mapping[str, Handler],
                 make_context: MakeContext) -> Result:
    """사람이 범주를 고른 묶음 하나를 정리한다."""
    graph = build_handle_graph(config, handlers, make_context)
    return graph.invoke({"group": group, "picked": True})["result"]


def _classify(router: Router, items: list[RouterItem]) -> list[Decision]:
    """라우터를 부르고, 빠진 조각은 router_error로 채워 items 순서로 돌려준다."""
    try:
        answers = router.classify(items)
        found = {}
        for decision in answers:
            found.setdefault(decision.segment_id, decision)
    except LLMAuthError:
        raise
    except Exception:
        found = {}
    return [(found.get(i.segment.id) or Decision(segment_id=i.segment.id, router=router.name, error="missing"))
            .model_copy(update={"flagged": looks_like_instruction(i.segment.text)}) for i in items]


def run_pipeline(segments: Sequence[Segment], *, config: AppConfig, router: Router, recheck: Rechecker | None,
                 handlers: Mapping[str, Handler], make_context: MakeContext, emit: Emit,
                 route_only: bool = False, batch_size: int = 12, workers: int = 4) -> None:
    gate = build_gate_graph(config, recheck, route_only)
    handle = build_handle_graph(config, handlers, make_context, route_only)
    segments = list(segments)
    items = [RouterItem(segment=s,
                        prev_text=segments[i - 1].text if i else "",
                        next_text=segments[i + 1].text if i + 1 < len(segments) else "")
             for i, s in enumerate(segments)]

    def judge(start: int) -> list[GateState]:
        batch = items[start:start + batch_size]
        states = [{"item": item, "around": segments[max(0, i - AROUND):i] + segments[i + 1:i + 1 + AROUND],
                   "decision": decision}
                  for i, (item, decision) in enumerate(zip(batch, _classify(router, batch)), start)]
        return list(checking.map(gate.invoke, states))  # 다시 읽기가 느리므로 함께 돌린다

    routing = ThreadPoolExecutor(workers)
    checking = ThreadPoolExecutor(workers)
    handling = ThreadPoolExecutor(workers)
    try:
        batches = [routing.submit(judge, i) for i in range(0, len(items), batch_size)]
        running: set[Future] = set()
        key, members, opened = "", [], 0

        def close() -> None:
            nonlocal members, opened
            if not members:
                return
            opened += 1
            group = Group(id=f"g{opened:03d}", route=key, segments=members)
            members = []
            if route_only or key in (REVIEW, OUT_OF_SCOPE):  # 모델을 부르지 않으니 바로 낸다
                emit(ResultMade(result=handle.invoke({"group": group})["result"]))
            else:
                running.add(handling.submit(handle.invoke, {"group": group}))

        position = 0
        while batches or running:
            wait(running | set(batches[:1]), return_when=FIRST_COMPLETED)
            for done in [f for f in running if f.done()]:
                running.remove(done)
                emit(ResultMade(result=done.result()["result"]))
            if not batches or not batches[0].done():
                continue
            for state in batches.pop(0).result():
                segment, outcome = segments[position], state["outcome"]
                position += 1
                emit(DecisionMade(decision=state["decision"]))
                emit(OutcomeMade(outcome=outcome))
                new_key = outcome.route or outcome.action
                if members and (new_key != key
                                or len(" ".join(s.text for s in [*members, segment])) > MAX_GROUP_CHARS):
                    close()
                key = new_key
                members.append(segment)
                if key == REVIEW:  # 검토 대기는 조각 하나가 한 묶음
                    close()
            if not batches:
                close()
    finally:
        routing.shutdown(cancel_futures=True)
        checking.shutdown(cancel_futures=True)
        handling.shutdown(cancel_futures=True)

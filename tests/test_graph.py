"""분류, 넘기기, 묶기, 정리. 가짜 라우터와 처리기만 쓴다."""
import threading
from datetime import date
from types import SimpleNamespace

import pytest

from cue_route.graph import build_gate_graph, build_handle_graph, handle_group, run_pipeline
from cue_route.models import AppConfig, Decision, Group, NoteOutput, RouteConfig, Segment
from cue_route.ports import HandlerContext, HandlerResult, LLMAuthError, LLMError


def route(name, handler="note", **more):
    return RouteConfig(name=name, label=name, description="설명", handler=handler, **more)


CONFIG = AppConfig(version="1", threshold=0.5, unclear_threshold=0.5, joke_threshold=0.5,
                   routes=[route("TASK", guard_joke=True), route("QNA"), route("CONCEPT")])


def seg(n, text=None):
    return Segment(id=f"s{n:03d}", start=n, text=text or f"조각 {n}", lines=1)


def dec(route="CONCEPT", confidence=0.9, **more):
    return dict(route=route, confidence=confidence, **more)


class FakeRouter:
    name = "fake"

    def __init__(self, answers, change=lambda out: out):
        self.answers, self.change, self.items = answers, change, []

    def classify(self, items):
        self.items.extend(items)
        return self.change([Decision(segment_id=i.segment.id, router="fake", **self.answers[i.segment.id])
                            for i in items])


def note(group, context):
    return HandlerResult(NoteOutput(title="제목", body=group.text), warnings=("확인",), tool_calls=("get_context",))


def make_context(route):
    return HandlerContext(llm=SimpleNamespace(model="m"), segments=[], uploaded_on=None,
                          today=date(2026, 12, 23), tools=tuple(route.tools))


def run(answers, *, recheck=None, handler=note, segments=None, change=lambda out: out, **more):
    segments = segments or [seg(n) for n in range(1, len(answers) + 1)]
    events, threads = [], set()

    def emit(event):
        threads.add(threading.get_ident())
        events.append(event)

    router = FakeRouter({s.id: a for s, a in zip(segments, answers)}, change)
    run_pipeline(segments, config=CONFIG, router=router, recheck=recheck, handlers={"note": handler},
                 make_context=make_context, emit=emit, **more)
    assert threads <= {threading.get_ident()}
    return SimpleNamespace(
        router=router, events=events,
        decisions=[e.decision for e in events if e.type == "decision"],
        outcomes=[e.outcome for e in events if e.type == "outcome"],
        results=sorted((e.result for e in events if e.type == "result"), key=lambda r: r.group_id))


def rechecker(calls, **answer):
    def recheck(item, around, first):
        calls.append((item.segment.id, [s.id for s in around]))
        return Decision(segment_id=item.segment.id, router="again", **answer)
    return recheck


def test_empty():
    events = []
    run_pipeline([], config=CONFIG, router=FakeRouter({}), recheck=None, handlers={},
                 make_context=make_context, emit=events.append)
    assert events == []


@pytest.mark.parametrize("answer,handoff", [
    (dec(error="timeout", route=None), "router_error"),
    (dec("CODE"), "unknown_route"),
    (dec(None), "unknown_route"),
])
def test_review_without_recheck(answer, handoff):
    calls = []
    out = run([answer], recheck=rechecker(calls, **dec()))
    assert (out.outcomes[0].action, out.outcomes[0].handoff, out.outcomes[0].rechecked) == ("REVIEW", handoff, False)
    assert calls == []
    assert out.results[0].status == "skipped" and out.results[0].route is None


DOUBTS = [
    (dec(None, refused=True), "refused"),
    (dec(confidence=0.49), "low_confidence"),
    (dec("OUT_OF_SCOPE", 0.1), "low_confidence"),
    (dec("OUT_OF_SCOPE", unclear=0.5), "unclear"),
    (dec("TASK", joke=0.5), "joke_task"),
]


@pytest.mark.parametrize("answer,handoff", DOUBTS)
def test_recheck_passes(answer, handoff):
    calls = []
    out = run([answer], recheck=rechecker(calls, **dec("QNA", reason="앞을 보니 물음")))
    assert calls == [("s001", [])]
    assert (out.outcomes[0].action, out.outcomes[0].route, out.outcomes[0].rechecked) == ("HANDLE", "QNA", True)
    assert out.decisions[0].route == "QNA" and "처음:" in out.decisions[0].reason
    assert len(out.decisions) == 1


@pytest.mark.parametrize("answer,handoff", DOUBTS)
def test_recheck_still_doubtful_keeps_first_reason(answer, handoff):
    out = run([answer], recheck=rechecker([], **dec(unclear=1.0)))
    assert (out.outcomes[0].action, out.outcomes[0].handoff, out.outcomes[0].rechecked) == ("REVIEW", handoff, True)


@pytest.mark.parametrize("answer,handoff", DOUBTS)
@pytest.mark.parametrize("options", [{}, {"route_only": True}])
def test_no_recheck(answer, handoff, options):
    calls = []
    recheck = rechecker(calls, **dec()) if options else None
    out = run([answer], recheck=recheck, **options)
    assert (out.outcomes[0].handoff, out.outcomes[0].rechecked, calls) == (handoff, False, [])


def test_joke_task_rules():
    out = run([dec("TASK", joke=0.9)], recheck=rechecker([], **dec("TASK", joke=0.9)))
    assert out.outcomes[0].handoff == "joke_task"
    # 농담이어도 guard_joke가 아닌 범주는 그대로 처리한다
    assert run([dec("QNA", joke=0.9)]).outcomes[0].action == "HANDLE"
    assert run([dec(confidence=0.5)]).outcomes[0].action == "HANDLE"


def test_recheck_failure_and_around():
    def broken(item, around, first):
        raise LLMError("시간 초과")

    out = run([dec(confidence=0.1)], recheck=broken)
    assert (out.outcomes[0].handoff, out.outcomes[0].rechecked) == ("low_confidence", True)
    out = run([dec(confidence=0.1)], recheck=rechecker([], error="timeout"))
    assert out.outcomes[0].handoff == "low_confidence" and "실패" in out.decisions[0].reason
    calls = []
    run([dec()] * 3 + [dec(confidence=0.1)] + [dec()] * 3, recheck=rechecker(calls, **dec()))
    assert calls == [("s004", ["s002", "s003", "s005", "s006"])]


def test_auth_errors_go_out():
    def denied(*args):
        raise LLMAuthError("키")

    with pytest.raises(LLMAuthError):
        run([dec()], handler=denied)
    with pytest.raises(LLMAuthError):
        run([dec(confidence=0.1)], recheck=denied)
    with pytest.raises(LLMAuthError):
        run([dec()], change=denied)


def test_order_batches_context_and_groups():
    answers = [dec("CONCEPT"), dec("CONCEPT"), dec("OUT_OF_SCOPE"), dec("OUT_OF_SCOPE"), dec(confidence=0.1),
               dec(confidence=0.1), dec("QNA"), dec("TASK")]
    out = run(answers, batch_size=3, workers=2)
    ids = [f"s{n:03d}" for n in range(1, 9)]
    assert [d.segment_id for d in out.decisions] == ids == [o.segment_id for o in out.outcomes]
    assert [(r.group_id, r.segment_ids, r.action, r.route) for r in out.results] == [
        ("g001", ids[0:2], "HANDLE", "CONCEPT"), ("g002", ids[2:4], "OUT_OF_SCOPE", None),
        ("g003", ids[4:5], "REVIEW", None), ("g004", ids[5:6], "REVIEW", None),
        ("g005", ids[6:7], "HANDLE", "QNA"), ("g006", ids[7:8], "HANDLE", "TASK")]
    first = next(i for i in out.router.items if i.segment.id == "s001")
    second = next(i for i in out.router.items if i.segment.id == "s002")
    assert (first.prev_text, first.next_text) == ("", "조각 2")
    assert (second.prev_text, second.next_text) == ("조각 1", "조각 3")
    done = out.results[0]
    assert (done.status, done.start, done.model, done.warnings, done.tool_calls) == (
        "done", 1, "m", ["확인"], ["get_context"])
    assert done.output.body == "조각 1 조각 2"


def test_long_group_is_split_at_segment_edges():
    segments = [seg(1, "가" * 700), seg(2, "나" * 700), seg(3, "다" * 700), seg(4, "라" * 3000)]
    out = run([dec()] * 4, segments=segments)
    assert [r.segment_ids for r in out.results] == [["s001", "s002"], ["s003"], ["s004"]]


@pytest.mark.parametrize("error", [LLMError("형식"), RuntimeError("C:/secret")])
def test_handler_failure_only_hits_that_group(error):
    def handler(group, context):
        if group.route == "QNA":
            raise error
        return note(group, context)

    out = run([dec("QNA"), dec("TASK")], handler=handler)
    assert [r.status for r in out.results] == ["failed", "done"]
    assert "secret" not in out.results[0].model_dump_json()


def test_route_only_skips_handlers():
    def never(group, context):
        raise AssertionError

    out = run([dec("QNA"), dec("OUT_OF_SCOPE")], handler=never, route_only=True)
    assert [(r.action, r.status) for r in out.results] == [("HANDLE", "skipped"), ("OUT_OF_SCOPE", "skipped")]


def test_router_breaks_count_and_order():
    out = run([dec()] * 3, change=lambda rows: [rows[2], rows[0]])
    assert [d.segment_id for d in out.decisions] == ["s001", "s002", "s003"]
    assert [o.handoff for o in out.outcomes] == [None, "router_error", None]

    def crash(rows):
        raise RuntimeError

    assert [o.handoff for o in run([dec()] * 2, change=crash).outcomes] == ["router_error"] * 2


def test_handlers_run_together():
    barrier = threading.Barrier(2, timeout=5)

    def handler(group, context):
        barrier.wait()
        return note(group, context)

    out = run([dec("QNA"), dec("TASK")], handler=handler)
    assert [r.status for r in out.results] == ["done", "done"]


def test_new_route_in_config_becomes_a_node():
    more = CONFIG.model_copy(update={"routes": [*CONFIG.routes, route("CODE")]})
    for config, expected in ((CONFIG, False), (more, True)):
        graph = build_handle_graph(config, {"note": note}, make_context)
        assert ("CODE" in graph.get_graph().nodes) is expected
    group = Group(id="g009", route="CODE", segments=[seg(1)])
    result = handle_group(group, config=more, handlers={"note": note}, make_context=make_context)
    assert (result.status, result.route, result.picked_by_human) == ("done", "CODE", True)
    assert set(build_gate_graph(CONFIG, None).get_graph().nodes) >= {"check_handoff", "read_again"}


def test_human_picks_out_of_scope_or_unknown():
    for name, action in (("OUT_OF_SCOPE", "OUT_OF_SCOPE"), ("NOPE", "REVIEW")):
        group = Group(id="g001", route=name, segments=[seg(1)])
        result = handle_group(group, config=CONFIG, handlers={"note": note}, make_context=make_context)
        assert (result.action, result.status, result.picked_by_human) == (action, "skipped", True)

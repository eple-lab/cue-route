"""PoC-05: 설정 파일만 바꿔 범주가 늘어나는 LangGraph 라우터를 만들 수 있는지 본다.

하는 일
1. TOML의 범주 목록으로 노드와 조건부 연결을 만든다.
2. 처리기는 HANDLERS에 등록된 이름만 허용한다. 잘못된 설정은 시작할 때 멈춘다.
3. 확신도 미달은 검토 대기, 범위 밖은 기록만 하는 다른 경로로 보낸다. 모델은 부르지 않는다.

근거: docs/poc/05-dynamic-graph.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import copy
import re
import sys
import tomllib
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

RESERVED = {"OUT_OF_SCOPE", "REVIEW"}


class State(TypedDict, total=False):
    route: str
    confidence: float
    path: str


HANDLERS = {k: (lambda s, k=k: {"path": k}) for k in ("checklist", "qa_pairs", "concept_note", "code_note")}


def validate(cfg: dict) -> dict:
    routes = cfg.get("routes") or []
    names = [r.get("name", "") for r in routes]
    if not 1 <= len(routes) <= 10:
        raise ValueError("범주는 1~10개여야 해요")
    if len(set(names)) != len(names):
        raise ValueError("범주 이름이 겹쳐요")
    if any(not re.fullmatch(r"[A-Z][A-Z_]{1,30}", n) or n in RESERVED for n in names):
        raise ValueError("쓸 수 없는 범주 이름이에요")
    if any(r.get("handler") not in HANDLERS for r in routes):
        raise ValueError("등록되지 않은 처리기예요")
    t = cfg.get("threshold")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 <= t <= 1:
        raise ValueError("기준값은 0~1이어야 해요")
    return cfg


def build(cfg: dict, classify):
    validate(cfg)
    names = [r["name"] for r in cfg["routes"]]

    def gate(s: State) -> str:
        if s["confidence"] < cfg["threshold"]:
            return "REVIEW"
        return s["route"] if s["route"] in [*names, "OUT_OF_SCOPE"] else "REVIEW"

    g = StateGraph(State)
    g.add_node("classify", classify)
    g.add_node("REVIEW", lambda s: {"path": "review"})
    g.add_node("OUT_OF_SCOPE", lambda s: {"path": "log_only"})
    for r in cfg["routes"]:
        g.add_node(r["name"], HANDLERS[r["handler"]])
    g.add_edge(START, "classify")
    targets = [*names, "REVIEW", "OUT_OF_SCOPE"]
    g.add_conditional_edges("classify", gate, targets)
    for n in targets:
        g.add_edge(n, END)
    return g.compile()


def run(cfg: dict, route: str, confidence: float) -> str:
    return build(cfg, lambda s: {}).invoke({"route": route, "confidence": confidence})["path"]


def rejects(cfg: dict) -> bool:
    try:
        validate(cfg)
    except ValueError:
        return True
    return False


def main() -> int:
    base = tomllib.loads(Path(__file__).with_name("poc05_routes.toml").read_text(encoding="utf-8"))
    more = copy.deepcopy(base)
    more["routes"].append({"name": "CODE", "label": "실습·코드", "handler": "code_note"})

    def bad(**kw):
        c = copy.deepcopy(base)
        c["routes"][0].update({k: v for k, v in kw.items() if k != "threshold"})
        c.update({k: v for k, v in kw.items() if k == "threshold"})
        return rejects(c)

    checks = {
        "범주대로 처리": [run(base, n, 0.9) for n in ("TASK", "QNA", "CONCEPT")] == ["checklist", "qa_pairs", "concept_note"],
        "기준 미달은 검토 대기": run(base, "TASK", 0.49) == "review",
        "기준과 같으면 처리": run(base, "TASK", 0.5) == "checklist",
        "범위 밖은 기록만": run(base, "OUT_OF_SCOPE", 0.9) == "log_only",
        "설정에 없는 범주는 검토 대기": run(base, "CODE", 0.9) == "review",
        "설정에 더하면 바로 처리": run(more, "CODE", 0.9) == "code_note",
        "등록 안 된 처리기 거절": bad(handler="os.system"),
        "겹친 이름 거절": bad(name="QNA"),
        "예약된 이름 거절": bad(name="REVIEW"),
        "기준값 범위 거절": bad(threshold=1.5),
    }
    for name, ok in checks.items():
        print("통과" if ok else "실패", name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

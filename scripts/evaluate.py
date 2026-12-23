"""평가셋으로 라우팅을 채점하고 기록을 남긴다. 정리하는 처리기는 부르지 않는다.

하는 일
1. 라우터의 첫 답과, 한 번 더 읽은 뒤의 최종 처리를 따로 잰다.
2. result/eval/<시각>-<이름>/에 rows.jsonl, summary.json, report.html을 쓴다. 같은 이름의 앞선 평가와 비교한다.
3. holdout은 --open-holdout을 줘야 열리고, 한 번 열면 표시를 남겨 다시 열리지 않는다.

근거: docs/04-evaluation.md · D-0016

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from cue_route.cli import ROOT, ROUTERS, build_engine
from cue_route.graph import build_gate_graph
from cue_route.metrics import classification, handoff, threshold_table
from cue_route.models import OUT_OF_SCOPE, RouterItem, Segment
from cue_route.report import eval_html

THRESHOLDS = (0.3, 0.5, 0.7, 0.9)
OPENED = ROOT / "data/evalset/v1-holdout.opened.json"


def load(split: str) -> list[dict]:
    name = "v2" if split == "v2" else f"v1-{split}"
    lines = (ROOT / f"data/evalset/{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lines if x.strip()]


def to_item(row: dict) -> tuple[RouterItem, list[Segment]]:
    item = RouterItem(segment=Segment(id=row["id"], start=100, text=row["text"], lines=1), prev_text=row["prev"], next_text=row["next"])
    around = [Segment(id=f"{row['id']}-{k}", start=t, text=row[k], lines=1) for k, t in (("prev", 0), ("next", 200)) if row[k]]
    return item, around


def as_row(gold: dict, first, final, outcome) -> dict:
    return {"id": gold["id"], "text": gold["text"], "prev_text": gold["prev"], "next_text": gold["next"],
            "gold_route": gold["route"], "gold_action": gold["action"], "route": final.route, "action": outcome.action,
            "confidence": first.confidence, "joke": first.joke, "unclear": first.unclear, "refused": first.refused,
            "first_route": first.route, "handoff": outcome.handoff, "rechecked": outcome.rechecked, "rule": final.rule,
            "error": final.error, "model": final.model, "reason": final.reason, "note": gold["note"], "level": gold.get("level"), "kind": gold.get("kind")}


def previous(folder: Path, name: str) -> list[dict] | None:
    found = sorted(p for p in folder.glob(f"*-{name}") if (p / "rows.jsonl").is_file())
    return [json.loads(x) for x in (found[-1] / "rows.jsonl").read_text(encoding="utf-8").splitlines()] if found else None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--router", choices=ROUTERS, required=True)
    parser.add_argument("--split", choices=("dev", "holdout", "v2"), default="dev")
    parser.add_argument("--no-manual", action="store_true", help="매뉴얼을 지시문에 넣지 않는다")
    parser.add_argument("--no-recheck", action="store_true", help="한 번 더 읽기를 끈다")
    parser.add_argument("--router-model", default=None, help="claude_cli 라우터의 모델. 예: claude-haiku-5-5")
    parser.add_argument("--open-holdout", action="store_true")
    args = parser.parse_args()
    if args.split == "holdout" and (not args.open_holdout or OPENED.exists()):
        print("holdout은 --open-holdout으로 한 번만 열 수 있어요" if not OPENED.exists() else "holdout은 이미 열었어요")
        return 2
    load_dotenv(ROOT / ".env")
    os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    if args.router_model:
        os.environ["ROUTER_MODEL"] = args.router_model
    engine = build_engine(router=args.router, provider=os.environ.get("LLM_PROVIDER") or "claude_cli",
                          model=os.environ.get("LLM_MODEL") or None, route_only=args.no_recheck, use_manual=not args.no_manual)
    name = "-".join([args.split, args.router, *([args.router_model] if args.router_model else []), "bare" if args.no_manual else "manual", "once" if args.no_recheck else "recheck"])
    golds = load(args.split)
    pairs = [to_item(g) for g in golds]
    if args.split == "holdout":
        OPENED.write_text(json.dumps({"opened": time.strftime("%Y-%m-%d %H:%M"), "run": name}, ensure_ascii=False) + "\n", encoding="utf-8")
    started = time.monotonic()
    firsts = engine.router.classify([item for item, _ in pairs])
    route_seconds = time.monotonic() - started
    gate = build_gate_graph(engine.config, engine.recheck)
    with ThreadPoolExecutor(4) as pool:
        states = list(pool.map(gate.invoke, [{"item": i, "around": a, "decision": d} for (i, a), d in zip(pairs, firsts, strict=True)]))
    rows = [as_row(g, d, s["decision"], s["outcome"]) for g, d, s in zip(golds, firsts, states, strict=True)]
    labels = [*(r.name for r in engine.config.routes), OUT_OF_SCOPE]
    first_rows = [r | {"route": r["first_route"]} for r in rows]
    summary = {
        "title": f"{ {'dev': '조정용', 'holdout': 'holdout', 'v2': '2차 평가셋'}[args.split] } 라우팅 평가", "router": args.router,
        "model": next((d.model for d in firsts if d.model), None), "guide": "매뉴얼 없음" if args.no_manual else f"매뉴얼 판 {engine.manual_version}",
        "recheck": engine.llm.model if engine.llm else None, "config_version": engine.config.version,
        "route_seconds": round(route_seconds, 1), "seconds": round(time.monotonic() - started, 1),
        "errors": sum(r["error"] is not None for r in rows), "rechecked": sum(r["rechecked"] for r in rows),
        "classification_first": classification(first_rows, labels), "classification": classification(rows, labels), "handoff": handoff(rows),
        "thresholds": threshold_table(first_rows, THRESHOLDS, unclear_threshold=engine.config.unclear_threshold,
                                      joke_threshold=engine.config.joke_threshold,
                                      guard_joke={r.name for r in engine.config.routes if r.guard_joke})}
    if args.split == "v2":
        def part(key: str, value: str) -> dict:
            some = [r for r in rows if r[key] == value]
            scored = classification(some, labels)
            return {"n": len(some), "right": sum(r["action"] == r["gold_action"] and (r["action"] != "HANDLE" or r["route"] == r["gold_route"]) for r in some),
                    "accuracy": scored["accuracy"], "macro_f1": scored["macro_f1"]}

        summary["level"] = {v: part("level", v) for v in ("basic", "hard")}
        summary["kind"] = {v: part("kind", v)["right"] for v in sorted({r["kind"] for r in rows})}
    folder = ROOT / "result/eval"
    before = previous(folder, name)
    out = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}"
    out.mkdir(parents=True)
    (out / "rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    (out / "report.html").write_text(eval_html(rows, summary, before), encoding="utf-8", newline="\n")
    print(json.dumps({"name": name, "macro_f1_first": summary["classification_first"]["macro_f1"], "accuracy_first": summary["classification_first"]["accuracy"],
                      "macro_f1": summary["classification"]["macro_f1"], **{k: summary[k] for k in ("handoff", "errors", "rechecked", "route_seconds", "seconds", "model")}}, ensure_ascii=False))
    if args.split == "v2":
        print(json.dumps({"level": summary["level"], "kind": summary["kind"]}, ensure_ascii=False))
    print(out.relative_to(ROOT).as_posix())
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

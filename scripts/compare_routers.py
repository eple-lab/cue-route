"""같은 강의를 여러 라우터로 나눠 시간, 토큰, 비용, 결과를 비교한다. 정리는 하지 않는다.

하는 일
1. 지난 실행의 대본을 다시 읽어 실제와 같은 묶음 크기로 분류하고 한 번 더 읽는다.
2. 단계마다 쓴 토큰을 센다. 금액은 API 단가로 환산한 값이다(Claude CLI는 구독이라 실제 청구액이 아니다).
3. 라우터끼리 갈린 조각을 HTML로 남긴다. 실제 대본이 들어 있으므로 result/에만 둔다.

근거: docs/12-evaluation-log.md 8절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import argparse
import dataclasses
import html
import json
import os
import sys
import time
from collections import Counter

from dotenv import load_dotenv

from cue_route.cli import ROOT, build_engine
from cue_route.graph import run_pipeline
from cue_route.llm import make_llm
from cue_route.models import NoteOutput
from cue_route.ports import HandlerContext, HandlerResult
from cue_route.routers import make_router
from cue_route.routers.manual import load_manual
from cue_route.segment import split_segments
from cue_route.transcript import parse_transcript

CHOICES = {"decisions": ("decisions", None), "sonnet": ("claude_cli", "claude-sonnet-5-6"), "haiku": ("claude_cli", "claude-haiku-5-5")}
LUNA = {"input": 0.10, "cache_read": 0.01}  # gpt-6-luna, 100만 토큰당 달러 (2026-12-23 확인). Decisions는 출력을 받지 않는다
LABEL = {"TASK": "할 일·일정", "QNA": "질의응답", "CONCEPT": "개념·이론", "OUT_OF_SCOPE": "범위 밖", "REVIEW": "검토 대기"}


def cost(name: str, used: dict) -> float:
    return sum(used[k] * v for k, v in LUNA.items()) / 1e6 if name == "decisions" else used["cost_usd"]


def run(name: str, segments: list) -> dict:
    router, model = CHOICES[name]
    engine = build_engine(router="decisions", provider="claude_cli", model=os.environ.get("LLM_MODEL") or None, route_only=False)
    meters = dict(engine.meters)
    if router == "claude_cli":  # 다시 읽기는 모두 같은 모델로 해서 분류만 비교한다
        llm = make_llm("claude_cli", model)
        manual = load_manual(ROOT / "docs/manual/transcript-manual.md")
        engine = dataclasses.replace(engine, router=make_router(router, config=engine.config, manual=manual, llm=llm))
        meters["분류"] = llm.usage
    events, started, first = [], time.monotonic(), []

    def emit(event) -> None:
        first.append(time.monotonic() - started)
        events.append(event)

    fake = lambda group, ctx: HandlerResult(NoteOutput(title="-", body="-"))  # noqa: E731
    run_pipeline(segments, config=engine.config, router=engine.router, recheck=engine.recheck,
                 handlers={r.handler: fake for r in engine.config.routes}, emit=emit,
                 make_context=lambda r: HandlerContext(llm=engine.llm, segments=segments, uploaded_on=None, today=None, tools=()))
    seconds = time.monotonic() - started
    decisions = {e.decision.segment_id: e.decision for e in events if e.type == "decision"}
    outcomes = {e.outcome.segment_id: e.outcome for e in events if e.type == "outcome"}
    usage = {k: meters[k].snapshot() for k in ("분류", "다시 읽기")}
    return {"name": name, "seconds": round(seconds, 1), "first": round(first[0], 1), "usage": usage,
            "cost": {"분류": round(cost(name, usage["분류"]), 4), "다시 읽기": round(usage["다시 읽기"]["cost_usd"], 4)},
            "rechecked": sum(o.rechecked for o in outcomes.values()), "errors": sum(d.error is not None for d in decisions.values()),
            "counts": dict(Counter(o.route or o.action for o in outcomes.values())),
            "places": {k: o.route or o.action for k, o in outcomes.items()},
            "why": {k: f"{d.confidence:.2f}{' · 매뉴얼 ' + d.rule if d.rule else ''} · {d.reason}" for k, d in decisions.items()}}


def page(segments: list, runs: list[dict]) -> str:
    e = html.escape
    split = [s for s in segments if len({r["places"][s.id] for r in runs}) > 1]
    rows = "".join(f'<tr><td>{s.start // 60}:{s.start % 60:02d}</td><td>{e(s.text)}</td>' + "".join(
        f'<td><b>{LABEL.get(r["places"][s.id], r["places"][s.id])}</b><small>{e(r["why"][s.id])}</small></td>' for r in runs) + "</tr>" for s in split)
    head = "".join(f'<tr><th>{r["name"]}<td>{r["seconds"]}초<td>{r["first"]}초<td>${sum(r["cost"].values()):.4f}<td>{r["rechecked"]}<td>{e(", ".join(f"{LABEL.get(k, k)} {v}" for k, v in r["counts"].items()))}</tr>' for r in runs)
    return f"""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>라우터 비교</title>
<style>body{{font:15px/1.6 system-ui,"Malgun Gothic",sans-serif;margin:24px;color:#1d2430;background:#fff}}.w{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;min-width:900px;margin-bottom:28px}}th,td{{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid #dfe3ea}}thead th{{background:#f3f5f8}}small{{display:block;color:#5b6575}}.d td:nth-child(2){{width:34%}}</style>
<h1>같은 강의, 다른 라우터</h1><p>조각 {len(segments)}개 가운데 {len(split)}개에서 갈렸습니다. 금액은 API 단가로 환산한 값이고, Claude CLI는 구독이라 실제 청구액이 아닙니다.</p>
<div class=w><table><thead><tr><th>라우터<th>전체<th>첫 결과<th>환산 금액<th>다시 읽음<th>결과</tr></thead><tbody>{head}</tbody></table>
<table class=d><thead><tr><th>시각<th>조각{''.join(f'<th>{r["name"]}' for r in runs)}</tr></thead><tbody>{rows}</tbody></table></div></html>"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id", help="result/runs의 폴더 이름")
    parser.add_argument("--routers", nargs="+", choices=CHOICES, default=list(CHOICES))
    parser.add_argument("--out", default=None, help="이어서 쓸 폴더. 이미 잰 라우터는 다시 재지 않는다")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    segments = split_segments(parse_transcript((ROOT / "result/runs" / args.run_id / "transcript.txt").read_text(encoding="utf-8")))
    out = ROOT / "result/eval" / (args.out or f"{time.strftime('%Y%m%d-%H%M%S')}-compare")
    out.mkdir(parents=True, exist_ok=True)
    for name in args.routers:
        if not (out / f"{name}.json").exists():
            (out / f"{name}.json").write_text(json.dumps(run(name, segments), ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        done = json.loads((out / f"{name}.json").read_text(encoding="utf-8"))
        print(json.dumps({k: v for k, v in done.items() if k not in ("places", "why")}, ensure_ascii=False), flush=True)
    runs = [json.loads((out / f"{n}.json").read_text(encoding="utf-8")) for n in CHOICES if (out / f"{n}.json").exists()]
    (out / "report.html").write_text(page(segments, runs), encoding="utf-8", newline="\n")
    print((out / "report.html").relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""공개 데모에 넣을 결과를 녹화한다. 직접 쓴 대본만 쓴다.

하는 일
1. 데모 대본을 실제 모델로 정리한 기록과, 라우팅만 확인한 기록을 만든다.
2. 검토 대기 묶음은 사람이 고를 수 있는 범주마다 미리 정리해 둔다. 화면에서 고르면 그 결과를 보인다.
3. 남의 영상과 짝짓지 않게 영상 번호를 비운다.
4. 결과를 손으로 고치지 않는다. 이 저장소에서 쓰지 않는 낱말이 나오면 처음부터 다시 녹화한다(세 번까지).

근거: D-0014 · D-0011

이력
2026-12-24  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from cue_route.cli import ROOT, build_engine
from cue_route.graph import handle_group
from cue_route.models import REVIEW, Group, Lecture, Segment
from cue_route.ports import HandlerContext
from cue_route.runs import Runs
from cue_route.segment import split_segments
from cue_route.transcript import parse_transcript

OUT = ROOT / "web/src/demo"
BANNED = ("과" + "제", "교" + "재", "교" + "제")
UPLOADED = date(2026, 12, 16)


def record(name: str, title: str, route_only: bool) -> dict:
    engine = build_engine(router="decisions", provider="claude_cli", model=os.environ.get("LLM_MODEL") or None, route_only=route_only)
    text = (ROOT / "data/demo/transcript.txt").read_text(encoding="utf-8")
    cues = parse_transcript(text)
    with tempfile.TemporaryDirectory(prefix="cue-route-demo-") as folder:
        runs = Runs(Path(folder), engine)
        run_id = runs.start(Lecture(id="new", title=title, video_id="", uploaded_on=UPLOADED), text, cues, split_segments(cues))
        for _ in range(400):
            events, _, done = runs.events(run_id, 0)
            if done:
                break
            time.sleep(0.5)
        summary = runs.recent()[0].model_dump(mode="json")
    if events[-1]["type"] != "run_finished" or any(e["type"] == "result" and e["result"]["status"] == "failed" for e in events):
        raise RuntimeError("녹화가 온전히 끝나지 않았어요")
    events[0]["run_id"] = events[0]["lecture"]["id"] = summary["run_id"] = name
    events[-1].pop("usage", None)
    segments = [Segment.model_validate(s) for s in events[0]["segments"]]

    def pick(job: tuple) -> tuple:
        group_id, ids, route = job
        group = Group(id=group_id, route=route.name, segments=[s for s in segments if s.id in ids])
        made = handle_group(group, config=engine.config, handlers=engine.handlers, make_context=lambda r: HandlerContext(
            llm=engine.llm, segments=segments, uploaded_on=UPLOADED, today=date.today(), tools=tuple(r.tools)))
        return group_id, route.name, made.model_dump(mode="json")

    reviews = [] if route_only else [e["result"] for e in events if e["type"] == "result" and e["result"]["action"] == REVIEW]
    picks: dict[str, dict] = {r["group_id"]: {} for r in reviews}
    with ThreadPoolExecutor(3) as pool:
        for group_id, route, result in pool.map(pick, [(r["group_id"], r["segment_ids"], route) for r in reviews for route in engine.config.routes]):
            picks[group_id][route] = result
    return {"summary": summary, "events": events, "picks": picks}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    OUT.mkdir(parents=True, exist_ok=True)
    for name, title, route_only in (("demo", "데이터 분석 기획 (직접 쓴 예시 대본)", False), ("demo-routes", "데이터 분석 기획 (직접 쓴 예시 대본)", True)):
        for turn in range(1, 4):
            made = record(name, title, route_only)
            if not any(word in json.dumps(made, ensure_ascii=False) for word in BANNED):
                break
            print(f"{name}: 쓰지 않는 낱말이 있어 다시 녹화 ({turn})")
        else:
            print("세 번 모두 쓰지 않는 낱말이 나왔어요. 저장하지 않았어요")
            return 1
        (OUT / f"{name}.json").write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(name, made["summary"]["counts"], made["summary"]["seconds"], "초", {g: {k: v["status"] for k, v in p.items()} for g, p in made["picks"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

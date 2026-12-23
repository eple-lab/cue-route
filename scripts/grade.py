"""처리기가 만든 정리 결과를 채점한다. 채점기부터 시험한다.

하는 일
1. --check-judge: 답을 아는 결과 12건으로 채점기가 믿을 만한지 본다.
2. 기본: 평가셋에서 정리해야 하는 조각을 정답 범주의 처리기로 정리하고 네 기준으로 채점한다. 라우터의 실수는 섞지 않는다.
3. result/eval/<시각>-grade-…/에 rows.jsonl, summary.json, report.html을 쓴다.

근거: docs/04-evaluation.md 3~4절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from dotenv import load_dotenv
from evaluate import OPENED, load
from pydantic import TypeAdapter

from cue_route.cli import ROOT
from cue_route.config import load_config
from cue_route.grading import CRITERIA, grade, output_text
from cue_route.handlers import HANDLERS
from cue_route.llm import make_llm
from cue_route.models import Group, Output, Segment
from cue_route.ports import HandlerContext, LLMAuthError
from cue_route.tools import TOOLS

UPLOADED, TODAY = date(2026, 12, 16), date(2026, 12, 23)  # 다시 돌려도 같은 날짜가 나오게 고정한다
LABEL = {"format": "형식", "include": "담을 내용 빠짐", "exclude": "담으면 안 되는 내용", "grounded": "지어낸 것",
         "TASK": "할 일·일정", "QNA": "질의응답", "CONCEPT": "개념·이론"}


def source_of(row: dict) -> str:
    return "\n".join(x for x in (row["prev"], row["text"], row["next"]) if x)


def handle_and_grade(row: dict, config, maker, judge_llm) -> dict:
    segments = [Segment(id=f"s{n}", start=n * 20, text=t, lines=1) for n, t in enumerate((row["prev"], row["text"], row["next"])) if t]
    target = next(s for s in segments if s.id == "s1")
    route = next(r for r in config.routes if r.name == row["route"])
    context = HandlerContext(llm=maker, segments=segments, uploaded_on=UPLOADED, today=TODAY, tools=tuple(route.tools))
    out = {"id": row["id"], "route": row["route"], "source": source_of(row), "text": row["text"],
           "must_include": row["must_include"], "must_not_include": row["must_not_include"]}
    started = time.monotonic()
    try:
        done = HANDLERS[route.handler](Group(id="g001", route=route.name, segments=[target]), context)
        out |= {"output": done.output.model_dump(mode="json"), "warnings": list(done.warnings), "tool_calls": list(done.tool_calls),
                "seconds": round(time.monotonic() - started, 1)}
        return out | grade(judge_llm, route=row["route"], output=done.output, source=out["source"],
                           include=row["must_include"], exclude=row["must_not_include"])
    except LLMAuthError:
        raise
    except Exception as e:
        return out | {"passed": False, "error": type(e).__name__}


def check_judge(row: dict, judge_llm) -> dict:
    output = TypeAdapter(Output).validate_python(row["output"])
    try:
        found = grade(judge_llm, route=row["route"], output=output, source=row["source"], include=row["must_include"], exclude=row["must_not_include"])
    except LLMAuthError:
        raise
    except Exception as e:
        found = {"passed": None, "error": type(e).__name__}
    return row | {"text": row["source"]} | found


def report(title: str, rows: list[dict], lines: list[str]) -> str:
    e = lambda x: html.escape(str(x))  # noqa: E731
    body = []
    for r in rows:
        ok = r["passed"] == r.get("should_pass", True)
        bad = "".join(f"<li><b>{LABEL[k]}</b> {e(' / '.join(v))}</li>" for k, v in r.get("problems", {}).items() if v) or ("" if ok else e(r.get("error", "")))
        text = output_text(TypeAdapter(Output).validate_python(r["output"])) if r.get("output") else "(결과 없음)"
        expect = "" if "should_pass" not in r else f"<small>기대: {'통과' if r['should_pass'] else '실패'} · {e(r['note'])}</small>"
        body.append(f"<tr data-ok={int(ok)}><td>{e(r['id'])}<small>{LABEL[r['route']]}</small></td><td>{e(r['text'])}</td><td class=pre>{e(text)}</td>"
                    f"<td><b>{'통과' if r['passed'] else '실패'}</b>{expect}</td><td><ul>{bad}</ul></td></tr>")
    return f"""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(title)}</title>
<style>body{{font:15px/1.6 system-ui,"Malgun Gothic",sans-serif;margin:24px;color:#1d2430;background:#fff}}.wrap{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;min-width:900px}}th,td{{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid #dfe3ea}}th{{background:#f3f5f8;white-space:nowrap}}td:nth-child(2){{width:28%}}td:nth-child(3){{width:32%}}.pre{{white-space:pre-line}}small{{display:block;color:#5b6575}}ul{{margin:0;padding-left:18px}}tr[data-ok="0"]{{background:#fff1ee}}button{{font:inherit;padding:6px 14px;margin:0 6px 14px 0;border:1px solid #aab3c2;border-radius:6px;background:#fff;cursor:pointer}}button[aria-pressed=true]{{background:#0d9488;color:#fff}}</style>
<h1>{e(title)}</h1>{''.join(f'<p>{e(x)}</p>' for x in lines)}<button data-f="all">전체</button><button data-f="bad">{'기대와 다른 것만' if rows and 'should_pass' in rows[0] else '실패만'}</button>
<div class="wrap"><table><thead><tr><th>번호<th>원문<th>정리 결과<th>판정<th>문제</tr></thead><tbody>{''.join(body)}</tbody></table></div>
<script>const b=[...document.querySelectorAll("button")];function f(k){{document.querySelectorAll("tbody tr").forEach(r=>r.hidden=k=="bad"&&r.dataset.ok=="1");b.forEach(x=>x.setAttribute("aria-pressed",x.dataset.f==k))}}b.forEach(x=>x.onclick=()=>f(x.dataset.f));f("all")</script></html>"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-judge", action="store_true", help="채점기를 답을 아는 12건으로 시험한다")
    parser.add_argument("--split", choices=("dev", "holdout"), default="dev", help="holdout은 evaluate.py로 연 뒤 한 번만")
    parser.add_argument("--judge", default="openai:gpt-6.2-sol", help="채점 모델. 제공자:모델")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    judge_llm = make_llm(*args.judge.split(":", 1))
    if args.check_judge:
        cases = [json.loads(x) for x in (ROOT / "data/evalset/judge-cases.jsonl").read_text(encoding="utf-8").splitlines()]
        with ThreadPoolExecutor(6) as pool:
            rows = list(pool.map(lambda r: check_judge(r, judge_llm), cases))
        right = sum(r["passed"] is r["should_pass"] for r in rows)
        name, summary = "judge-check", {"judge": args.judge, "right": right, "total": len(rows)}
        title, lines = "채점기 시험", [f"{len(rows)}건 중 {right}건이 기대와 같습니다. 채점 모델: {args.judge}"]
    else:
        config = load_config(ROOT / "config/routes.toml", HANDLERS, TOOLS)
        maker = make_llm(os.environ.get("LLM_PROVIDER") or "claude_cli", os.environ.get("LLM_MODEL") or None)
        if args.split == "holdout":
            opened = json.loads(OPENED.read_text(encoding="utf-8")) if OPENED.exists() else None
            if opened is None or "graded" in opened:
                print("holdout은 evaluate.py로 먼저 열고, 한 번만 채점할 수 있어요")
                return 2
            OPENED.write_text(json.dumps(opened | {"graded": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False) + "\n", encoding="utf-8")
        golds = [r for r in load(args.split) if r["action"] == "HANDLE"]
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(lambda r: handle_and_grade(r, config, maker, judge_llm), golds))
        passed = Counter(r["route"] for r in rows if r["passed"])
        failed = Counter(c for r in rows for c in CRITERIA if r.get("problems", {}).get(c))
        summary = {"judge": args.judge, "maker": f"{maker.provider}:{maker.model}", "answered_model": getattr(maker, "answered_model", None),
                   "passed": sum(passed.values()), "total": len(rows), "by_route": {k: [passed[k], n] for k, n in Counter(r["route"] for r in rows).items()},
                   "failed_criteria": dict(failed), "errors": sum("error" in r for r in rows), "tool_calls": sum(len(r.get("tool_calls", [])) for r in rows)}
        name, title = f"grade-{args.split}", f"정리 결과 채점 ({'조정용' if args.split == 'dev' else 'holdout'})"
        lines = [f"{len(rows)}건 중 {summary['passed']}건 통과. 정리: {summary['maker']}, 채점: {args.judge}", " · ".join(f"{LABEL[k]} {a}/{b}" for k, (a, b) in summary["by_route"].items())]
    out = ROOT / "result/eval" / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}"
    out.mkdir(parents=True)
    (out / "rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    (out / "report.html").write_text(report(title, rows, lines), encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False))
    for r in rows:
        if r["passed"] != r.get("should_pass", True):
            print("다름" if "should_pass" in r else "실패", r["id"], r["route"], r.get("error", ""), {k: v for k, v in r.get("problems", {}).items() if v})
    print(out.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

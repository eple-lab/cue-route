"""PoC-07: 대본을 자르는 방법에 따라 라우팅이 얼마나 달라지는지 본다.

하는 일
1. 데모 대본을 자른다. length: 80자 이상 모아서 자르기. sentence: 말이 끝나는 줄마다 자르기.
   context: sentence와 같게 자르고, 바로 앞뒤 조각을 함께 보여 준다.
2. Decisions로 분류하고, 줄마다 정한 정답과 비교한다. 이웃한 같은 범주는 화면에서 한 묶음으로 본다.
3. result/poc/07-<시각>/에 rows.jsonl, summary.json, report.html을 쓴다.

근거: docs/poc/07-segment-compare.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).parent))
from poc04_transcript_merge import merge, parse  # noqa: E402
from poc06_decisions_router import LABEL, ask, gate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# 데모 대본 44줄의 정답. 숫자는 이어지는 줄 수, None은 사람에게 넘길 줄
GOLD = [r for route, n in [("OUT_OF_SCOPE", 4), ("CONCEPT", 14), ("QNA", 7), ("TASK", 3), (None, 3),
                           ("CONCEPT", 7), ("QNA", 2), ("TASK", 2), ("OUT_OF_SCOPE", 2)] for r in [route] * n]
END = re.compile(r"(다|요|죠|까)[.?!]*$|[.?!]$")


def by_sentence(cues: list[dict], high: int = 160, gap: int = 9) -> list[dict]:
    """줄이 말끝으로 끝나거나, 시간이 벌어지거나, 너무 길면 자른다."""
    out: list[dict] = []
    for i, c in enumerate(cues):
        prev = cues[i - 1] if i else None
        if (not out or END.search(prev["text"]) or c["t"] - prev["t"] > gap
                or len(out[-1]["text"]) + len(c["text"]) + 1 > high):
            out.append({"start": c["t"], "lines": 1, "text": c["text"]})
        else:
            out[-1]["text"] += " " + c["text"]
            out[-1]["lines"] += 1
    return out


CONTEXT = """
[앞뒤 보기]
글에는 [앞], [판단할 조각], [뒤]가 있다. [판단할 조각] 하나만 판단한다. [앞]과 [뒤]는 뜻을 이해하는 데만 쓴다.
앞에서 물은 것에 답하는 조각과, 바로 뒤에서 답하는 물음은 QNA다. 앞에서 말한 할 일을 이어 설명하는 조각은 TASK다."""


def with_context(segs: list[dict], i: int) -> str:
    around = lambda j: segs[j]["text"] if 0 <= j < len(segs) else "(없음)"  # noqa: E731
    return f"[앞] {around(i - 1)}\n[판단할 조각] {segs[i]['text']}\n[뒤] {around(i + 1)}"


def main() -> int:
    if not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY가 없어요. .env를 확인하세요")
        return 2
    cues = parse((ROOT / "data/demo/transcript.txt").read_text(encoding="utf-8"))
    assert len(cues) == len(GOLD), (len(cues), len(GOLD))
    client = OpenAI(timeout=20, max_retries=1)
    out = ROOT / "result" / "poc" / time.strftime("07-%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    e = html.escape
    summary, sections, logs = {}, [], []
    for name, title, segs in (("length", "길이로 자르기", merge(cues)), ("sentence", "말끝에서 자르기", by_sentence(cues)),
                              ("context", "말끝에서 자르고 앞뒤 함께 보기", by_sentence(cues))):
        with ThreadPoolExecutor(6) as pool:
            jobs = [(1, (s["start"], None, with_context(segs, i) if name == "context" else s["text"])) for i, s in enumerate(segs)]
            rows = list(pool.map(lambda j: ask(client, j, True, CONTEXT if name == "context" else ""), jobs))
        line, right, mixed, body = 0, 0, 0, []
        for s, r in zip(segs, rows):
            gold = GOLD[line:line + s["lines"]]
            pred = gate(r)
            hit = sum(g == pred for g in gold)
            right += hit
            mixed += len(set(gold)) > 1
            line += s["lines"]
            names = " + ".join(dict.fromkeys(LABEL[g] for g in gold))
            body.append(f"<tr data-ok={int(hit == len(gold))}><td>{s['start'] // 60}:{s['start'] % 60:02d}</td><td>{e(s['text'])}</td><td>{names}</td>"
                        f"<td><b>{LABEL[pred]}</b></td><td>{r.get('confidence', '거절')}</td><td>{r.get('joke', '-')}</td><td>{r.get('unclear', '-')}</td><td>{hit}/{len(gold)}</td></tr>")
            logs.append({"method": name, "start": s["start"], "lines": s["lines"], "gold": gold, "pred": pred} | {k: v for k, v in r.items() if k not in ("id", "turn", "gold", "text")} | {"text": s["text"]})
        assert line == len(GOLD)
        summary[name] = {"segments": len(segs), "mixed_segments": mixed, "lines_right": right, "lines_total": len(GOLD), "errors": sum("error" in r for r in rows)}
        sections.append(f"<h2>{title}: {len(segs)}조각, 맞은 줄 {right}/{len(GOLD)}, 정답이 섞인 조각 {mixed}개</h2><div class=wrap><table><thead><tr><th>시각<th>조각<th>정답<th>고른 곳<th>확신도<th>농담<th>뜻 모름<th>맞은 줄</tr></thead><tbody>{''.join(body)}</tbody></table></div>")
    (out / "rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in logs), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "report.html").write_text("""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>PoC-07 자르는 방법 비교</title>
<style>body{font:15px/1.5 system-ui,"Malgun Gothic",sans-serif;margin:24px;color:#1d2430;background:#fff}h2{font-size:18px;margin-top:28px}.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:860px}th,td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid #dfe3ea}th{background:#f3f5f8;white-space:nowrap}td:nth-child(2){min-width:280px}tr[data-ok="0"]{background:#fff1ee}button{font:inherit;padding:6px 14px;margin-right:6px;border:1px solid #aab3c2;border-radius:6px;background:#fff;cursor:pointer}button[aria-pressed=true]{background:#0d9488;color:#fff}</style>
<h1>PoC-07 자르는 방법 비교</h1><p>같은 데모 대본(직접 쓴 글)을 세 방법으로 자르고 같은 라우터로 나눴습니다. 붉은 줄은 정답과 다른 줄이 섞인 조각입니다.</p>
<button data-f="all">전체</button><button data-f="bad">다른 것만</button>""" + "".join(sections) + """
<script>const b=[...document.querySelectorAll("button")];function f(k){document.querySelectorAll("tbody tr").forEach(r=>r.hidden=k=="bad"&&r.dataset.ok=="1");b.forEach(x=>x.setAttribute("aria-pressed",x.dataset.f==k))}b.forEach(x=>x.onclick=()=>f(x.dataset.f));f("all")</script></html>""", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for r in logs:
        if r["method"] == "context":
            print(r["start"], r["gold"][0], r["pred"], r.get("route"), r.get("confidence", "거절"), r.get("joke"), r.get("unclear"), r["text"][:40])
    print(out.relative_to(ROOT).as_posix())
    return 1 if any(v["errors"] for v in summary.values()) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

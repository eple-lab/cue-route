"""평가셋 원본을 검사하고 조정용과 holdout으로 나눈다. 문장은 화면에 출력하지 않는다.

하는 일
1. 항목, 건수, 중복, 쓰지 않을 낱말을 검사한다. 하나라도 틀리면 파일을 쓰지 않는다.
2. 범주마다 앞뒤를 봐야 하는 것과 농담 말투를 두 묶음에 고르게 나눈다. 씨앗 값이 같으면 늘 같게 나뉜다.

근거: docs/04-evaluation.md 1절 · docs/decisions/0016-evalset-in-two-rounds.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

KEYS = {"id", "text", "prev", "next", "route", "action", "joke", "needs_context", "must_include", "must_not_include", "note"}
WANT = {("TASK", "HANDLE"): 10, ("QNA", "HANDLE"): 10, ("CONCEPT", "HANDLE"): 10, ("OUT_OF_SCOPE", "OUT_OF_SCOPE"): 10, (None, "REVIEW"): 8}
BANNED = re.compile("과" + "제|교" + "재|교" + "제")


def check(rows: list[dict]) -> list[str]:
    bad = []
    if Counter((r.get("route"), r.get("action")) for r in rows) != WANT:
        bad.append("범주별 건수가 달라요")
    if any(set(r) != KEYS for r in rows):
        bad.append("항목이 달라요")
    if len({r["id"] for r in rows}) != len(rows) or len({re.sub(r"\W", "", r["text"]) for r in rows}) != len(rows):
        bad.append("겹치는 번호나 문장이 있어요")
    if any(BANNED.search(json.dumps(r, ensure_ascii=False)) for r in rows):
        bad.append("쓰지 않을 낱말이 있어요")
    if any((r["action"] == "HANDLE") != bool(r["must_include"]) for r in rows):
        bad.append("꼭 담을 내용이 빠졌거나 잘못 들어 있어요")
    if any(not 40 <= len(r["text"]) <= 300 for r in rows):
        bad.append("길이가 벗어난 조각이 있어요")
    return bad


def split(rows: list[dict], seed: int = 20261223) -> tuple[list[dict], list[dict]]:
    rng, groups = random.Random(seed), defaultdict(list)
    for r in rows:
        groups[str(r["route"])].append(r)
    dev, hold = [], []
    for name in sorted(groups):
        items = sorted(groups[name], key=lambda r: r["id"])
        rng.shuffle(items)
        items.sort(key=lambda r: (r["needs_context"], r["joke"]))
        for i in range(0, len(items), 2):
            pair = items[i:i + 2]
            rng.shuffle(pair)
            dev.append(pair[0])
            hold.append(pair[1])
    return sorted(dev, key=lambda r: r["id"]), sorted(hold, key=lambda r: r["id"])


def main() -> int:
    source, folder = Path(sys.argv[1]), Path(sys.argv[2])
    rows = [json.loads(x) for x in source.read_text(encoding="utf-8").splitlines() if x.strip()]
    problems = check(rows)
    if problems:
        print("\n".join(problems))
        return 1
    for name, part in zip(("v1-dev", "v1-holdout"), split(rows)):
        (folder / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in part), encoding="utf-8", newline="\n")
        print(name, len(part), dict(Counter(str(r["route"]) for r in part)), "앞뒤 필요", sum(r["needs_context"] for r in part), "농담", sum(r["joke"] for r in part))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

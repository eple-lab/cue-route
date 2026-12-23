"""PoC-04: 붙여넣은 유튜브 대본을 읽고, 문장 중간에서 끊긴 줄을 분류할 만한 크기로 합친다.

하는 일
1. "0:06" 다음 줄에 글이 오는 모양과 "0:06 글" 모양을 모두 읽는다.
2. 문장이 끝나고 최소 길이를 넘으면 자른다. 최대 길이나 긴 공백에서도 자른다.
3. 빈 입력, 시간이 없는 입력, 시간이 거꾸로 가는 입력을 확인한다.

근거: docs/poc/04-transcript-merge.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
import sys

STAMP = re.compile(r"^\s*((?:\d{1,2}:)?\d{1,2}:[0-5]\d)(?:\s+(.*))?$")
MAX_INPUT = 200_000


def seconds(stamp: str) -> int:
    total = 0
    for part in stamp.split(":"):
        total = total * 60 + int(part)
    return total


def parse(text: str) -> list[dict]:
    if not text.strip():
        raise ValueError("대본이 비어 있어요")
    if len(text) > MAX_INPUT:
        raise ValueError("대본이 너무 길어요")
    cues: list[dict] = []
    for line in text.splitlines():
        found = STAMP.match(line)
        if found:
            cues.append({"t": seconds(found[1]), "text": (found[2] or "").strip()})
        elif line.strip():
            if not cues:
                raise ValueError("시간이 없는 대본이에요")
            cues[-1]["text"] = f"{cues[-1]['text']} {line.strip()}".strip()
    cues = [c for c in cues if c["text"]]
    if not cues:
        raise ValueError("시간만 있고 글이 없어요")
    if any(a["t"] > b["t"] for a, b in zip(cues, cues[1:])):
        raise ValueError("시간 순서가 맞지 않아요")
    return cues


def merge(cues: list[dict], low: int = 80, high: int = 300, gap: int = 25) -> list[dict]:
    out: list[dict] = []
    for i, c in enumerate(cues):
        prev = cues[i - 1] if i else None
        new = (not out or len(out[-1]["text"]) + len(c["text"]) + 1 > high or c["t"] - prev["t"] > gap
               or (len(out[-1]["text"]) >= low and re.search(r"[.?!]$", out[-1]["text"])))
        if new:
            out.append({"start": c["t"], "lines": 1, "text": c["text"]})
        else:
            out[-1]["text"] += " " + c["text"]
            out[-1]["lines"] += 1
    return out


def fails(text: str) -> bool:
    try:
        parse(text)
    except ValueError:
        return True
    return False


def main() -> int:
    two = "0:06\n표본을 여러 번 뽑으면 평균이\n0:14\n종 모양으로 모입니다.\n1:02:03\n다음 이야기로 갈게요."
    one = "0:06 표본을 여러 번 뽑으면 평균이\n0:14 종 모양으로 모입니다.\n1:02:03 다음 이야기로 갈게요."
    many = "\n".join(f"{i * 8 // 60}:{i * 8 % 60:02d}\n{'가' * 60}{'.' if i % 2 else ''}" for i in range(420))
    merged = merge(parse(many))
    checks = {
        "두 줄 모양": [c["t"] for c in parse(two)] == [6, 14, 3723],
        "한 줄 모양이 같은 결과": parse(one) == parse(two),
        "끊긴 문장 합치기": merge(parse(two))[0]["text"] == "표본을 여러 번 뽑으면 평균이 종 모양으로 모입니다.",
        "긴 공백에서 자르기": len(merge(parse(two))) == 2,
        "줄을 잃지 않음": sum(s["lines"] for s in merged) == 420,
        "최대 길이 지킴": max(len(s["text"]) for s in merged) <= 300,
        "빈 입력 거절": fails("  \n"),
        "시간 없는 입력 거절": fails("그냥 글"),
        "시간만 있는 입력 거절": fails("0:01\n0:05"),
        "거꾸로 가는 시간 거절": fails("0:10 가\n0:05 나"),
        "너무 긴 입력 거절": fails("0:01 " + "가" * MAX_INPUT),
    }
    for name, ok in checks.items():
        print("통과" if ok else "실패", name)
    print(f"420줄 -> {len(merged)}조각")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

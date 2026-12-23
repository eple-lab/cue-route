"""대본 줄을 말끝에서 잘라 분류 단위(조각)로 만든다.

하는 일
1. 줄이 말끝으로 끝나거나, 9초 넘게 비거나, 160자를 넘기면 자른다.
2. 물음으로 끝난 조각은 바로 이어지는 조각과 한 번만 붙인다. 물음과 답이 갈라지지 않게 한다.

근거: D-0018 · docs/poc/07-segment-compare.md

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from cue_route.models import Cue, Segment

END = re.compile(r"(다|요|죠|까)[.?!]*$|[.?!]$")
QUESTION = re.compile(r"(냐고\s*(물어보셨는데|올라왔네요|하시는데)|까요|나요|느냐|\?)[.?!…\"'”’)]*$")
GAP = 9
MAX_LEN = 160
MAX_QA_LEN = 240


def _text(cues: Sequence[Cue]) -> str:
    return " ".join(c.text for c in cues)


def split_segments(cues: Sequence[Cue]) -> list[Segment]:
    pieces: list[list[Cue]] = []
    for cue in cues:
        prev = pieces[-1][-1] if pieces else None
        if (prev is None or END.search(prev.text) or cue.t - prev.t > GAP
                or len(_text(pieces[-1])) + len(cue.text) + 1 > MAX_LEN):
            pieces.append([cue])
        else:
            pieces[-1].append(cue)

    joined: list[list[Cue]] = []
    i = 0
    while i < len(pieces):
        piece = pieces[i]
        nxt = pieces[i + 1] if i + 1 < len(pieces) else None
        if (nxt and QUESTION.search(piece[-1].text) and nxt[0].t - piece[-1].t <= GAP
                and len(_text(piece)) + len(_text(nxt)) + 1 <= MAX_QA_LEN):
            piece = piece + nxt
            i += 1
        joined.append(piece)
        i += 1

    return [
        Segment(id=f"s{n + 1:03d}", start=p[0].t, end=joined[n + 1][0].t if n + 1 < len(joined) else None,
                text=_text(p), lines=len(p))
        for n, p in enumerate(joined)
    ]

"""분류 매뉴얼을 읽고 라우터 지시문을 만든다.

하는 일
1. 매뉴얼에서 판과 규칙 번호를 뽑는다.
2. 범주(config)와 매뉴얼 1~5절로 지시문을 만든다. 모델에 필요 없는 근거 열과 링크는 뺀다.
3. use_manual=False면 config만으로 만든다(효과 비교용).

근거: docs/manual/transcript-manual.md · D-0019

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from cue_route.models import OUT_OF_SCOPE, AppConfig


@dataclass(frozen=True)
class Manual:
    version: str
    text: str
    rules: dict[str, str]  # 번호 -> 규칙 글


_VERSION = re.compile(r"^판\s*(\d+)", re.M)
_ROW = re.compile(r"^\|\s*(\d+\.\d+)\s*\|(.*)\|\s*$", re.M)
_BOLD = re.compile(r"^\*\*(\d+\.\d+)\s+(.*)$", re.M)  # "**1.6 우선순위:** ..."
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_REF = re.compile(r"\s*\((?:D-\d+|PoC-\d+)\)")


def _plain(text: str) -> str:
    return _REF.sub("", _LINK.sub(r"\1", text)).replace("**", "")


def load_manual(path: str | Path) -> Manual:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise ValueError("매뉴얼 파일을 읽지 못했어요") from None
    version = _VERSION.search(text)
    rules = {n: _plain(" · ".join(c.strip() for c in rest.split("|")[:-1])) for n, rest in _ROW.findall(text)}
    rules |= {n: _plain(rest).strip() for n, rest in _BOLD.findall(text)}
    if not version or not rules:
        raise ValueError("매뉴얼에서 판이나 규칙을 찾지 못했어요")
    return Manual(version.group(1), text, rules)


def _rules_text(text: str) -> str:
    """1~5절만. 표의 마지막 열(근거)은 뺀다."""
    out, inside, drop = [], False, False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = bool(re.match(r"## [1-5]\.", line))
        if not inside:
            continue
        if line.startswith("|"):
            cells = line.strip().strip("|").split("|")
            if "근거" == cells[-1].strip():
                drop = True
            line = "|" + "|".join(cells[:-1] if drop else cells) + "|"
        else:
            drop = False
        out.append(_plain(line))
    return "\n".join(out).strip()


def instructions(config: AppConfig, manual: Manual, use_manual: bool = True) -> str:
    routes = "\n".join(f"- {r.name} ({r.label}): {r.description}" for r in config.routes)
    order = " > ".join(r.name for r in config.routes)
    parts = [
        "강의 영상 대본의 조각을 범주 하나로 분류한다.",
        "글에는 [앞], [판단할 조각], [뒤]가 있다. [판단할 조각]만 분류하고 [앞]과 [뒤]는 뜻을 이해하는 데만 쓴다.",
        f"[범주]\n{routes}\n- {OUT_OF_SCOPE} (범위 밖): 위 범주 어디에도 들지 않는 말",
        f"한 조각에 둘 이상이면 이 순서로 고른다: {order}",
    ]
    if use_manual:
        parts.append(
            "[분류 매뉴얼]\n" + _rules_text(manual.text)
            + "\n\n매뉴얼에 없는 범주는 위 [범주]의 설명을 따른다. 검토 대기(REVIEW)는 고르지 않는다. "
              "사람에게 넘길 경우면 가장 가까운 범주를 고르고 뜻 모름을 높인다.")
    return "\n\n".join(parts)

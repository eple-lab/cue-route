"""정리 결과의 숫자가 원문에 있는지 코드로 확인한다.

하는 일
1. 결과와 원문에서 숫자를 뽑는다. 한국어 숫자 말("구십구", "영 점 오", "세 개")도 같은 값으로 본다.
2. 원문에 없는 값을 결과에 쓴 모양 그대로 돌려준다.
3. 원문은 넉넉하게, 결과는 좁게 읽는다. "이번", "이 개념" 같은 말을 숫자로 잘못 잡지 않기 위해서다.

근거: docs/05-security.md 2절 · docs/04-evaluation.md 3절

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import re

from cue_route.tools.dates import sino_to_int

_UNIT = (r"(?:퍼센트|프로|%|시간|가지|단계|월|일|년|분|시|초|원|개|번|명|배|점|도|주|쪽|장|차|위|강|"
         r"살|권|층|회|달)")
_DIGITS = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)((?:[천만억](?!큼))*)")
_SINO = "영공일이삼사오육칠팔구십백천만억"
_DECIMAL = re.compile(
    rf"(?<![가-힣])([{_SINO}]+)\s*점\s*([영공일이삼사오육칠팔구]+)(?=$|[^가-힣]|{_UNIT}|[이가을를은는의로])")
_WORD = re.compile(rf"(?<![가-힣])([{_SINO}]+|유|시)(\s*)(?={_UNIT})({_UNIT})")
_NOT_NUMBERS = {"만일", "일일", "이일", "오일", "이월", "만점", "백분"}  # 붙여 쓰면 보통 낱말이다
_NATIVE = {"한": 1, "첫": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8,
           "아홉": 9, "열": 10, "열한": 11, "열두": 12, "스무": 20, "서른": 30, "마흔": 40, "쉰": 50}
_NATIVE_RE = re.compile(
    r"(?<![가-힣])(" + "|".join(sorted(_NATIVE, key=len, reverse=True)) +
    r")\s*(?:번째|가지|시간|단계|개|번|명|시|달|살|배|권|장|칸|줄|마디)")
_DAY_WORDS = {"하루": 1, "이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5, "엿새": 6, "이레": 7,
              "여드레": 8, "아흐레": 9, "열흘": 10, "보름": 15}
_DAY_RE = re.compile(r"(?<![가-힣])(" + "|".join(_DAY_WORDS) + ")")


def _numbers(text: str, lenient: bool) -> list[tuple[float, str]]:
    """(값, 글에 적힌 모양) 목록. lenient는 원문을 읽을 때 True."""
    found: list[tuple[float, str]] = []
    for m in _DIGITS.finditer(text):
        value = float(m[1].replace(",", ""))
        for ch in m[2]:
            value *= {"천": 1000, "만": 10_000, "억": 100_000_000}[ch]
        found.append((value, m[0].strip()))

    def decimal(m: re.Match) -> str:
        whole = sino_to_int(m[1])
        if whole is None or m[1] == "이":
            return m[0]
        frac = "".join(str(sino_to_int(c)) for c in m[2])
        found.append((float(f"{whole}.{frac}"), m[0]))
        return " / "

    rest = _DECIMAL.sub(decimal, text)
    for m in _WORD.finditer(rest):
        word, space, unit = m[1], m[2], m[3]
        value = {"유": 6, "시": 10}.get(word) if word in ("유", "시") else sino_to_int(word)
        if value is None or word + space + unit in _NOT_NUMBERS or (word in ("유", "시") and unit != "월"):
            continue
        if len(word) == 1 and word not in "십백천":
            # 한 글자 숫자 말은 보통 낱말과 헷갈린다.
            clear = unit in ("퍼센트", "%") or (not space and unit in ("일", "월", "년"))
            if not clear and not (lenient and word != "이"):
                continue
        found.append((float(value), word))
    for m in _NATIVE_RE.finditer(rest):
        value = _NATIVE[m[1]]
        if lenient or (value >= 2 and not m[0].endswith("가지")):
            found.append((float(value), m[1]))
    found += [(float(_DAY_WORDS[m[1]]), m[1]) for m in _DAY_RE.finditer(rest)]
    return found


def find_ungrounded_numbers(output_text: str, source_text: str) -> list[str]:
    """output_text의 숫자 가운데 source_text에 없는 것. 같은 값은 한 번만."""
    source = {value for value, _ in _numbers(source_text or "", lenient=True)}
    missing: dict[float, str] = {}
    for value, shown in _numbers(output_text or "", lenient=False):
        if value not in source:
            missing.setdefault(value, shown)
    return list(missing.values())

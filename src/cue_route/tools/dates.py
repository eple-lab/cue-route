"""한국어 상대 날짜를 영상 올린 날 기준으로 계산한다.

하는 일
1. "내일", "다음 주 화요일", "삼월 둘째 주 토요일", "사흘 뒤" 같은 말을 날짜로 바꾼다.
2. 모르는 말, 없는 날짜, 뜻이 갈리는 말은 None이다. 날짜를 짐작해서 만들지 않는다.
3. 모델을 부르지 않는 순수 계산이다. 주는 월요일에 시작한다.

근거: 매뉴얼 2.4 · 2.5 · D-0013 · D-0019

이력
2026-12-23  eple-lab (Claude)  처음 작성
"""
from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

from pydantic import BaseModel, ConfigDict, Field

SINO_DIGITS = {"영": 0, "공": 0, "일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
SINO_SMALL = {"십": 10, "백": 100, "천": 1000}
SINO_BIG = {"만": 10_000, "억": 100_000_000}


def sino_to_int(word: str) -> int | None:
    """"구십구" → 99. 숫자 말이 아니면 None."""
    total = section = 0
    digit: int | None = None
    for ch in word:
        if ch in SINO_DIGITS:
            if digit is not None:
                return None
            digit = SINO_DIGITS[ch]
        elif ch in SINO_SMALL:
            section += (1 if digit is None else digit) * SINO_SMALL[ch]
            digit = None
        elif ch in SINO_BIG:
            total += (section + (digit or 0) or 1) * SINO_BIG[ch]
            section, digit = 0, None
        else:
            return None
    return total + section + (digit or 0) if word else None


_NUM = r"(?:\d{1,4}|[일이삼사오육칠팔구십]{1,4})"
_MONTH = r"(?:\d{1,2}|유|시|십[일이]?|[일이삼사오육칠팔구])"
_WEEKDAYS = "월화수목금토일"
_DAY_WORDS = {"하루": 1, "이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5, "엿새": 6, "이레": 7,
              "여드레": 8, "아흐레": 9, "열흘": 10, "보름": 15}
_WEEK_WORDS = {"한": 1, "두": 2, "세": 3, "네": 4}
_NTH = {"첫": 1, "첫째": 1, "첫번째": 1, "둘째": 2, "두번째": 2, "셋째": 3, "세번째": 3,
        "넷째": 4, "네번째": 4, "다섯째": 5, "다섯번째": 5}
_LEFT = r"(?<![가-힣\d])"

# 날짜 말을 뺀 나머지가 여기 있는 말뿐일 때만 계산한다. 모르는 꾸밈말("이틀 전", "쯤", "이후")이 남으면 None.
_MARK = "\x00"  # 계산에 쓴 자리
_ALLOWED = re.compile(
    r"(?:\x00|\s|[.,!~()·]|전까지|까지|부터|에서|에|은|는|도|의|요|이에요|예요|입니다|"
    r"중으로|중에|중|안으로|안에|내로|마감|자정|정오|오전|오후|새벽|아침|점심|저녁|낮|밤|"
    r"(?:\d{1,2}|열[한두]?|[한두세네]|다섯|여섯|일곱|여덟|아홉)\s*시(?:\s*(?:\d{1,2}\s*분|반))?)*")
_DAY_BEFORE = re.compile(r"(?<=\x00)\s*(?:의\s*)?(?:전\s*날|하루\s*전)")


def _number(word: str, month: bool = False) -> int | None:
    if word.isdigit():
        return int(word)
    if month and word in ("유", "시"):
        return 6 if word == "유" else 10
    return sino_to_int(word)


def _safe_date(year: int, month: int | None, day: int | None) -> date | None:
    try:
        return date(year, month, day)
    except (ValueError, TypeError):
        return None


def _shift_month(base: date, offset: int) -> tuple[int, int]:
    index = base.year * 12 + base.month - 1 + offset
    return index // 12, index % 12 + 1


def _month_day(m: re.Match, base: date) -> date | None:
    month, day = _number(m["m"], month=True), _number(m["d"])
    if m["y"] or m["rel_year"]:
        year = int(m["y"]) if m["y"] else base.year + (m["rel_year"] == "내년")
        found = _safe_date(year, month, day)
    else:
        # 올린 날 이후 가장 가까운 해. 2월 29일은 몇 해 뒤일 수 있다.
        candidates = (_safe_date(base.year + i, month, day) for i in range(9))
        found = next((d for d in candidates if d and d >= base), None)
    # 요일을 함께 말했는데 맞지 않으면 어느 쪽이 맞는지 알 수 없다.
    if found and m["w"] and _WEEKDAYS[found.weekday()] != m["w"]:
        return None
    return found


def _nth_weekday(m: re.Match, base: date) -> date | None:
    month = _number(m["m"], month=True)
    weekday, nth = _WEEKDAYS.index(m["w"]), _NTH[m["n"].replace(" ", "")]
    for year in (base.year, base.year + 1):
        first = _safe_date(year, month, 1)
        if first is None:
            return None
        found = first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))
        if found.month != month:
            return None
        if found >= base:
            return found
    return None


def _month_offset(m: re.Match, base: date) -> date | None:
    offset = {"이번": 0, "이": 0, "다음": 1, "다다음": 2}[m["rel"]]
    year, month = _shift_month(base, offset)
    day = calendar.monthrange(year, month)[1] if m["d"] is None else _number(m["d"])
    return _safe_date(year, month, day)


def _week_day(m: re.Match, base: date) -> date:
    offset = {"이번": 0, "다음": 1, "다다음": 2}[m["rel"] or "다음"]
    monday = base - timedelta(days=base.weekday())
    return monday + timedelta(weeks=offset, days=_WEEKDAYS.index(m["w"]))


def _later(base: date, days: int | None) -> date | None:
    if days is None:
        return None
    try:
        return base + timedelta(days=days)
    except OverflowError:
        return None


# 위에서부터 찾고, 찾은 자리는 지운다. 긴 표현이 먼저다.
_PATTERNS = [
    (re.compile(_LEFT + rf"(?P<m>{_MONTH})\s*월\s*(?P<n>첫\s*번째|두\s*번째|세\s*번째|네\s*번째|다섯\s*번째|"
                r"첫째|둘째|셋째|넷째|다섯째|첫)\s*주\s*(?P<w>[월화수목금토일])요일"), _nth_weekday),
    (re.compile(_LEFT + rf"(?:(?:(?P<y>\d{{4}})\s*년|(?P<rel_year>올해|내년))\s*)?(?P<m>{_MONTH})\s*월\s*(?P<d>{_NUM})\s*일"
                r"(?:\s*\(?(?P<w>[월화수목금토일])요일\)?)?"), _month_day),
    (re.compile(_LEFT + rf"(?P<rel>이번|다다음|다음|이)\s*달\s*(?:말일|말|(?P<d>{_NUM})\s*일)"), _month_offset),
    (re.compile(_LEFT + r"(?:(?P<rel>이번|다다음|다음)\s*주|차주|내주|담주)\s*(?P<w>[월화수목금토일])요일"), _week_day),
    (re.compile(r"(?<![가-힣])(?:이번\s*)?([월화수목금토일])요일"),
     lambda m, base: _later(base, (_WEEKDAYS.index(m[1]) - base.weekday()) % 7)),
    (re.compile(_LEFT + rf"({'|'.join(_DAY_WORDS)})\s*(?:뒤|후)"),
     lambda m, base: _later(base, _DAY_WORDS[m[1]])),
    (re.compile(_LEFT + r"(\d{1,4}|일|이|삼|사|한|두|세|네)\s*주(?:일)?\s*(?:뒤|후)"),
     lambda m, base: _later(base, 7 * (_WEEK_WORDS.get(m[1]) or _number(m[1])))),
    (re.compile(_LEFT + rf"({_NUM})\s*일\s*(?:뒤|후)"), lambda m, base: _later(base, _number(m[1]))),
    (re.compile(_LEFT + r"(?:내일\s*모레|모레)"), lambda m, base: _later(base, 2)),
    (re.compile(_LEFT + r"글피"), lambda m, base: _later(base, 3)),
    (re.compile(_LEFT + r"내일(?!배움)"), lambda m, base: _later(base, 1)),
    (re.compile(_LEFT + r"오늘(?!날)"), lambda m, base: _later(base, 0)),
]


def resolve_date(text: str, base: date | None) -> date | None:
    """text에 든 날짜 표현 하나를 base 기준으로 계산한다. 알 수 없으면 None."""
    if base is None or not text or len(text) > 100:
        return None
    rest = text.replace(_MARK, "?")
    found: list[date | None] = []
    for pattern, compute in _PATTERNS:
        found += [compute(m, base) for m in pattern.finditer(rest)]
        rest = pattern.sub(_MARK, rest)
    rest, before = _DAY_BEFORE.subn("", rest)
    if before > 1 or not _ALLOWED.fullmatch(rest) or len(set(found)) != 1:
        return None
    day = found[0]
    return _later(day, -before) if day else None


class ResolveDateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=100)


def run_resolve_date(args: ResolveDateInput, ctx, group) -> str:
    found = resolve_date(args.text, ctx.uploaded_on)
    return found.isoformat() if found else "계산할 수 없어요. 날짜를 만들지 마세요."

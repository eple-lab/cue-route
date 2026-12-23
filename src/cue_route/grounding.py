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
_MAGNITUDES = {"십": 10, "백": 100, "천": 1000, "만": 10_000, "억": 100_000_000}
_CHUNK = r"\d+(?:,\d{3})*(?:\.\d+)?(?:[십백천만억](?!큼))"
# "3만 5천"은 한 수다.
_DIGITS = re.compile(rf"(?:{_CHUNK}+\s*)*\d+(?:,\d{{3}})*(?:\.\d+)?(?:[천만억](?!큼))*|(?:{_CHUNK}+\s*)+")
_PART = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)([십백천만억]*)")
_SINO = "영공일이삼사오육칠팔구십백천만억"
_DECIMAL = re.compile(
    rf"(?<![가-힣])([{_SINO}]+)\s*점\s*([영공일이삼사오육칠팔구]+)(?=$|[^가-힣]|{_UNIT}|[이가을를은는의로])")
_DECIMAL_SAID = re.compile(  # 원문의 "영 점 오면", "영 점 오보다"처럼 말이 붙은 소수
    rf"(?<![가-힣])([영공일이삼사오육칠팔구십]+)\s*점\s*([영공일이삼사오육칠팔구]+)(?=면|보다|라|에|만|까지|부터|정도|하고)")
_NEAR = re.compile(  # "일에 가까울수록", "백에 하나". 원문에서만 읽는다
    r"(?<![가-힣])([영공일](?=에\s*(?:가까|수렴))|[십백천만]+(?=에\s*(?:하나|둘|셋|한|두|세)))")
_LIST_NUMBER = re.compile(  # 결과의 목록 번호("2. ", "**2. 배깅**")와 이름 속 숫자("Seq2Seq")
    r"(?m)^\s*(?:[*#■•-]+\s*)?\d{1,2}[.)]\s+|(?<=[A-Za-z])\d+(?=[A-Za-z])")
_PERCENT = re.compile(rf"((?:\d[\d,.]*|[{_SINO}]+(?:\s*점\s*[{_SINO}]+)?)\s*(?:%|퍼센트|프로))")
_WORD = re.compile(rf"(?<![가-힣])([{_SINO}]+|유|시)(\s*)(?={_UNIT})({_UNIT})")
_NOT_NUMBERS = {"만일", "일일", "이일", "오일", "이월", "만점", "백분", "천장"}  # 붙여 쓰면 보통 낱말이다
_SPLIT_SINO = re.compile(  # "삼만 오천"의 띄어쓰기
    rf"(?<![가-힣])([{_SINO}]*[백천만억])\s+(?=[일이삼사오육칠팔구]?[십백천만])")
_TENS = {"열": 10, "스물": 20, "스무": 20, "서른": 30, "마흔": 40, "쉰": 50, "예순": 60, "일흔": 70,
         "여든": 80, "아흔": 90}
_ONES = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9}
_NATIVE_RE = re.compile(
    rf"(?<![가-힣])(?:(?P<tens>{'|'.join(_TENS)})\s?(?P<ones>{'|'.join(_ONES)})?|(?P<one>{'|'.join(_ONES)}|첫))"
    r"\s*(?P<unit>번째|가지|시간|단계|개|번|명|시|달|살|배|권|장|칸|줄|마디)")
# 자막은 띄어쓰기가 빠지기도 한다("데이터가네 개면"). 원문에서만 읽는다
_GLUED = re.compile(
    rf"(?<=[가이은는을를도만의에와과로])(?P<one>{'|'.join(_ONES)})\s+(?:번째|가지|시간|단계|개|번|명|달|살|배|권|장|칸|줄|마디)")
_COUNT_WORDS = {"하나": 1, "둘": 2, "셋": 3, "넷": 4}
_COUNTED = re.compile(r"(?<![가-힣])(하나|둘|셋|넷)(?=로|의|를|을|만|가|이|씩|밖)")  # "개수를 하나로". 원문에서만 읽는다
_OPERATOR = r"(?:빼기|더하기|곱하기|나누기|마이너스|플러스)"
_OPERAND = re.compile(  # "일 빼기 피"의 "일". 원문에서만 읽는다.
    rf"(?<![가-힣])([{_SINO}]+)(?=\s*{_OPERATOR})|{_OPERATOR}\s*([{_SINO}]+)(?![가-힣])")
_DAY_WORDS = {"하루": 1, "이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5, "엿새": 6, "이레": 7,
              "여드레": 8, "아흐레": 9, "열흘": 10, "보름": 15}
_DAY_RE = re.compile(r"(?<![가-힣])(" + "|".join(_DAY_WORDS) + ")")


def _numbers(text: str, lenient: bool) -> list[tuple[float, str]]:
    """(값, 글에 적힌 모양) 목록. lenient는 원문을 읽을 때 True."""
    found: list[tuple[float, str]] = []
    for m in _DIGITS.finditer(text):
        value = 0.0
        for number, magnitudes in _PART.findall(m[0]):
            part = float(number.replace(",", ""))
            for ch in magnitudes:
                part *= _MAGNITUDES[ch]
            value += part
        found.append((value, m[0].strip()))

    def decimal(m: re.Match) -> str:
        whole = sino_to_int(m[1])
        if whole is None or m[1] == "이":
            return m[0]
        frac = "".join(str(sino_to_int(c)) for c in m[2])
        found.append((float(f"{whole}.{frac}"), m[0]))
        return " / "

    rest = _DIGITS.sub(" / ", text)  # "5천 원"의 "천"을 따로 세지 않는다
    rest = _DECIMAL.sub(decimal, _SPLIT_SINO.sub(r"\1", rest))
    if lenient:
        rest = _DECIMAL_SAID.sub(decimal, rest)
        found += [(float(sino_to_int(m[1]) or 0), m[1]) for m in _NEAR.finditer(rest)]
    for m in _WORD.finditer(rest):
        word, space, unit = m[1], m[2], m[3]
        value = {"유": 6, "시": 10}.get(word) if word in ("유", "시") else sino_to_int(word)
        if value is None or word + space + unit in _NOT_NUMBERS or (word in ("유", "시") and unit != "월"):
            continue
        after = rest[m.end():]
        if not space and ((word + unit == "십분" and re.match(r"\s*(?:활용|이해|발휘|공감|가능|고려)", after))
                          or (word + unit == "사일" and after.startswith("로"))):
            continue
        if len(word) == 1 and word not in "십백천":
            # 한 글자 숫자 말은 보통 낱말과 헷갈린다.
            clear = unit in ("퍼센트", "%") or (not space and unit in ("일", "월", "년"))
            if not clear and not (lenient and word != "이"):
                continue
        found.append((float(value), word))
    for m in _NATIVE_RE.finditer(rest):
        if m["tens"]:
            value = _TENS[m["tens"]] + _ONES.get(m["ones"], 0)
        else:
            value = _ONES.get(m["one"], 1)  # "첫"은 1
        if lenient or (value >= 2 and m["unit"] != "가지"):
            found.append((float(value), m[0][:-len(m["unit"])].strip()))
    if lenient:
        found += [(float(_ONES[m["one"]]), m["one"]) for m in _GLUED.finditer(rest)]
        found += [(float(_COUNT_WORDS[m[1]]), m[1]) for m in _COUNTED.finditer(rest)]
        for m in _OPERAND.finditer(rest):
            value = sino_to_int(m[1] or m[2])
            if value is not None:
                found.append((float(value), m[0]))
    found += [(float(_DAY_WORDS[m[1]]), m[1]) for m in _DAY_RE.finditer(rest)]
    return found


def find_ungrounded_numbers(output_text: str, source_text: str) -> list[str]:
    """output_text의 숫자 가운데 source_text에 없는 것. 같은 값은 한 번만."""
    source = {value for value, _ in _numbers(source_text or "", lenient=True)}
    # "60%"를 0.6으로, "0.47"을 47%로 적는 것은 같은 수다
    percents = [m[1] for m in _PERCENT.finditer(source_text or "")]
    source |= {round(value / 100, 6) for p in percents for value, _ in _numbers(p, lenient=True)}
    shown_percents = {value for m in _PERCENT.finditer(output_text or "") for value, _ in _numbers(m[1], lenient=True)}
    source |= {value for value in shown_percents if round(value / 100, 6) in {round(v, 6) for v in source}}
    output = _LIST_NUMBER.sub("", output_text or "")
    # "제곱"이라고 말한 것을 식으로 적은 "^2"는 새 숫자가 아니다.
    for spoken, power in (("세제곱", r"\^\s*3"), ("제곱", r"\^\s*2")):
        if spoken in (source_text or ""):
            output = re.sub(power + r"(?!\d)", "", output)
    missing: dict[float, str] = {}
    for value, shown in _numbers(output, lenient=False):
        if value not in source:
            missing.setdefault(value, shown)
    return list(missing.values())

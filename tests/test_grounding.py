"""원문에 없는 숫자 찾기 테스트."""
import pytest

from cue_route.grounding import find_ungrounded_numbers as find


@pytest.mark.parametrize("output, source", [
    ("99%", "구십구 퍼센트예요"),
    ("3일 안에", "삼일 안에 올려요"),
    ("3일", "사흘이면 돼요"),
    ("0.5", "영 점 오로 둬요"),
    ("100분", "백 분 정도"),
    ("3개", "세 개만 고르세요"),
    ("구십구 퍼센트", "99% 정도"),
    ("30,000원", "삼만 원"),
    ("3만 원", "30000원"),
    ("99.9%", "구십구 점 구 퍼센트"),
    ("12월 18일", "십이월 십팔일"),
    ("5번", "오 번 문제"),
    ("1단계", "첫 단계예요"),
    ("", ""),
])
def test_grounded(output, source):
    assert find(output, source) == []


@pytest.mark.parametrize("output", [
    "이번 주에 다시 봐요", "이 개념이 중요해요", "이 점이 달라요", "두 가지 방법", "만약 만일 그렇다면",
    "일일 점검", "한 번 해 보세요", "오일 가격", "<script>alert()</script>", "가" * 100_000,
])
def test_plain_words_are_not_numbers(output):
    assert find(output, "") == []


def test_ungrounded():
    assert find("30개를 30번, 0.7", "세 개") == ["30", "0.7"]
    assert find("삼십 퍼센트", "이번 주") == ["삼십"]
    assert find("세 개", "두 개") == ["세"]
    assert find("2번", "이번 주") == ["2"]


@pytest.mark.parametrize("output, source", [
    ("3만 5천 원", "삼만 오천 원"),
    ("35,000원", "3만 5천 원"),
    ("삼만 오천 원", "35000원"),
    ("25명", "스물다섯 명"),
    ("32개", "서른두 개"),
    ("천장을 봐요", ""),
    ("십분 활용해요", ""),
    ("사일로를 없애요", ""),
    ("1 - p", "일 빼기 피"),
    ("x^2", "엑스 제곱"),
])
def test_grounded_compound(output, source):
    assert find(output, source) == []


@pytest.mark.parametrize("output, source, missing", [
    ("3만 5천 원", "삼만 원", ["3만 5천"]),
    ("25명", "스무 명, 다섯 명", ["25"]),
    ("천 장", "", ["천"]),
    ("십분 뒤", "", ["십"]),
    ("x^2", "엑스", ["2"]),
    ("2개", "엑스 제곱", ["2"]),
])
def test_compound_still_caught(output, source, missing):
    assert find(output, source) == missing


@pytest.mark.parametrize(("output", "source"), [
    ("1. 데이터를 나눕니다\n2. 돌아가며 검증합니다\n3. 평균을 냅니다", "데이터를 나눠 돌아가며 검증하고 평균을 내요"),
    ("0.5면 동전 던지기 수준", "그게 영 점 오면 동전 던지기예요"),
    ("0.05보다 작으면 기각", "영 점 영오보다 작으면 기각해요"),
    ("1에 가까울수록 좋다", "일에 가까울수록 좋아요"),
    ("0에 가까우면 나쁘다", "영에 가까우면 나빠요"),
    ("100개 중 하나", "그런 건 백에 하나예요"),
    ("0.6 × 0.3", "비율은 60%이고 합격률은 30%예요"),
    ("**2. 배깅** 여러 번 뽑는다", "배깅은 여러 번 뽑아요"),
    ("Seq2Seq 구조", "시퀀스 투 시퀀스 구조예요"),
    ("군집을 1개로 두면", "군집의 개수를 하나로 설정을 해 봅니다"),
    ("데이터가 네 개면 자유도는 세 개", "데이터가네 개면요 몇 개예요 세 개밖에 없는 거죠"),
    ("0.4만큼", "사십 퍼센트예요"),
    ("47%가 됩니다", "나누면 0.47이 나와요"),
])
def test_ways_of_saying_numbers_are_not_false_alarms(output, source):
    assert find(output, source) == []


@pytest.mark.parametrize(("output", "source"), [
    ("1. 90점을 넘겨야 합니다", "점수를 넘겨야 해요"), ("0.7이면 좋다", "영 점 오면 보통이에요"),
    ("0.7이 나온다", "비율은 60%예요"), ("52%가 됩니다", "나누면 0.47이 나와요"), ("0.6이다", "60명이에요"), ("네 개다", "그냥 여러 개예요"),
    ("2개다", "하나로 해요"),
    ("1에 가까울수록 좋다", "그 일에 집중하세요"), ("3개로 나눈다", "여러 개로 나눠요")])
def test_made_up_numbers_are_still_found(output, source):
    assert find(output, source)

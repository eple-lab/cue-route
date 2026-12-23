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

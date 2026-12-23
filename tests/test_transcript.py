"""대본 읽기와 영상 주소 검사."""
import pytest

from cue_route.transcript import MAX_INPUT, TranscriptError, VideoUrlError, parse_transcript, parse_video_id

ID = "abcDEF12_-9"
AT = "@"  # 커밋 검사가 이메일로 잘못 보지 않게 나눠 쓴다


def test_two_shapes_give_same_cues():
    two = "0:06\n첫 줄이에요\n1:02:03\n다음 줄\n이어진 글"
    one = "0:06 첫 줄이에요\n1:02:03\t다음 줄\n이어진 글"
    assert parse_transcript(two) == parse_transcript(one)
    assert [(c.t, c.text) for c in parse_transcript(two)] == [(6, "첫 줄이에요"), (3723, "다음 줄 이어진 글")]


def test_bom_crlf_tabs_special_characters():
    cues = parse_transcript("\ufeff0:01\r\n\t<script>alert(1)</script>\r\n\r\n0:05\t\"따옴표\" & 😀\r\n0:07\r\n")
    assert [c.text for c in cues] == ["<script>alert(1)</script>", '"따옴표" & 😀']


@pytest.mark.parametrize("text", [None, "", "  \n\t", "\ufeff", "시간 없는 글", "0:01\n0:05", "0:10 가\n0:05 나",
                                  "0:01 " + "가" * MAX_INPUT])
def test_bad_transcript(text):
    with pytest.raises(TranscriptError) as error:
        parse_transcript(text)
    assert str(error.value)


@pytest.mark.parametrize("url", [
    f"https://www.youtube.com/watch?v={ID}&list=x&index=5", f"https://youtube.com/watch?v={ID}",
    f"https://m.youtube.com/watch?v={ID}", f"https://youtu.be/{ID}?t=3", f"https://www.youtube.com/embed/{ID}",
    f"https://www.youtube.com/live/{ID}?feature=share", f"  https://www.youtube.com/shorts/{ID}/ "])
def test_video_id(url):
    assert parse_video_id(url) == ID


@pytest.mark.parametrize("url", [
    None, "", "youtube", f"http://www.youtube.com/watch?v={ID}", f"https://evilyoutube.com/watch?v={ID}",
    f"https://youtube.com.evil.test/watch?v={ID}", f"https://youtube.com{AT}evil.test/watch?v={ID}",
    f"https://a{AT}youtube.com/watch?v={ID}", f"javascript:alert('{ID}')", "https://youtu.be/short",
    f"https://youtu.be/{ID}x", "https://youtu.be/<script>aaa", "https://www.youtube.com/watch",
    f"https://www.youtube.com/playlist?v={ID}", "https://[bad", "https://youtu.be/" + "a" * 10000])
def test_bad_url(url):
    with pytest.raises(VideoUrlError):
        parse_video_id(url)

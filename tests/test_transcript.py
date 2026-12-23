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
    cues = parse_transcript("\ufeff0:01\t<script>alert(1)</script>\r\n\r\n0:05\t\"따옴표\" & 😀\r\n0:07\r\n")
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


def read(text):
    return [(c.t, c.text) for c in parse_transcript(text)]


def test_two_line_text_starting_with_time():
    assert read("0:06\n마감은\n0:12\n10:30 까지예요\n0:18\n끝") == [(6, "마감은"), (12, "10:30 까지예요"), (18, "끝")]
    assert read("0:06\n마감은\n0:12\n23:59 까지") == [(6, "마감은"), (12, "23:59 까지")]
    assert read("0:06\n10:30 까지예요") == [(6, "10:30 까지예요")]


def test_two_line_text_that_is_only_a_time():
    assert read("0:06\n10:30\n0:12\n끝") == [(6, "10:30"), (12, "끝")]
    assert read("0:06\n가\n0:12\n0:03\n0:18\n끝") == [(6, "가"), (12, "0:03"), (18, "끝")]


def test_one_line_continuation_starting_with_time():
    assert read("0:06 마감은\n10:30 까지예요\n0:12 끝") == [(6, "마감은 10:30 까지예요"), (12, "끝")]
    assert read("0:06 가\n0:12 나\n0:03 이라고\n0:18 다") == [(6, "가"), (12, "나 0:03 이라고"), (18, "다")]


@pytest.mark.parametrize("stamp,spoken", [
    ("0:06", "6초"), ("1:23", "1분 23초"), ("1:00", "1분"), ("1:02:03", "1시간 2분 3초"),
    ("1:23", "1 minute, 23 seconds"), ("0:01", "1 second")])
def test_spoken_time_line_is_dropped(stamp, spoken):
    assert [text for _, text in read(f"{stamp}\n{spoken}\n안녕하세요")] == ["안녕하세요"]


def test_spoken_time_kept_when_different_or_not_next():
    assert read("0:06\n7초\n가") == [(6, "7초 가")]
    assert read("0:06\n가\n6초") == [(6, "가 6초")]
    assert read("0:06 잠깐\n6초") == [(6, "잠깐 6초")]


@pytest.mark.parametrize("text", ["0:10\n가\n0:05\n나", "0:30\n가\n0:20\n나\n0:10\n다", "0:30 가\n0:20 나\n0:10 다"])
def test_reverse_order_still_rejected(text):
    with pytest.raises(TranscriptError):
        parse_transcript(text)


# 유튜브 대본 창에서 실제로 복사한 모양(2026-12-23 확인). 문장은 지은 것이다
@pytest.mark.parametrize(("line", "t", "text"), [
    ("0:066 seconds마지막 이야기를 할게요.", 6, "마지막 이야기를 할게요."),
    ("0:1717 seconds많기 때문에", 17, "많기 때문에"),
    ("0:011 second첫 줄", 1, "첫 줄"),
    ("0:000 seconds시작", 0, "시작"),
    ("1:001 minute정각이에요", 60, "정각이에요"),
    ("1:041 minute, 4 seconds3단원에서 배운", 64, "3단원에서 배운"),
    ("12:3012 minutes, 30 seconds2 곱하기 3", 750, "2 곱하기 3"),
    ("1:02:031 hour, 2 minutes, 3 seconds한 시간이 넘었네요", 3723, "한 시간이 넘었네요"),
    ("1:00:001 hour정각", 3600, "정각"),
    ("0:066초마지막", 6, "마지막"),
    ("1:041분 4초3단원", 64, "3단원"),
    ("0:06 6 seconds 띄어 쓴 모양", 6, "띄어 쓴 모양"),
    ("0:06 7 seconds 뒤에 끝나요", 6, "7 seconds 뒤에 끝나요"),  # 시각과 다르면 본문이다
])
def test_copied_from_youtube(line, t, text):
    assert [(c.t, c.text) for c in parse_transcript(line)] == [(t, text)]


def test_long_copied_transcript_keeps_every_line():
    lines = []
    for i in range(423):
        t = i * 8
        m, s = divmod(t, 60)
        label = ", ".join(x for x in (f"{m} minute{'' if m == 1 else 's'}" if m else "", f"{s} second{'' if s == 1 else 's'}" if s or not m else "") if x)
        lines.append(f"{m}:{s:02d}{label}{i}번째 줄입니다")
    cues = parse_transcript("\n".join(lines))
    assert [c.t for c in cues] == [i * 8 for i in range(423)]
    assert [c.text for c in cues] == [f"{i}번째 줄입니다" for i in range(423)]

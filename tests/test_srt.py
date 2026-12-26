from persian_dub_studio.core.srt import (
    compare_structures,
    format_srt,
    merge_short_segments,
    parse_srt_text,
    sec_to_srt_time,
    srt_time_to_sec,
)

SAMPLE = """1
00:00:01,000 --> 00:00:03,500
Hello world.

2
00:00:04,000 --> 00:00:06,000
Second line.
"""


def test_time_roundtrip():
    assert srt_time_to_sec("00:01:02,250") == 62.25
    assert sec_to_srt_time(62.25) == "00:01:02,250"
    assert srt_time_to_sec("0:00:05.5") == 5.5


def test_parse_and_format():
    cues = parse_srt_text(SAMPLE)
    assert len(cues) == 2
    assert cues[0]["english_text"] == "Hello world."
    assert cues[1]["start_time"] == 4.0
    out = format_srt(cues, "english_text")
    again = parse_srt_text(out)
    assert [c["english_text"] for c in again] == [c["english_text"] for c in cues]
    assert again[1]["end_time"] == cues[1]["end_time"]


def test_parse_tolerates_bom_and_crlf():
    raw = "\ufeff" + SAMPLE.replace("\n", "\r\n")
    cues = parse_srt_text(raw, text_key="persian_text")
    assert len(cues) == 2
    assert cues[0]["persian_text"] == "Hello world."


def test_merge_short_segments():
    cues = [
        {"start_time": 0.0, "end_time": 0.4, "english_text": "Hi"},
        {"start_time": 0.5, "end_time": 1.8, "english_text": "there"},
        {"start_time": 5.0, "end_time": 7.0, "english_text": "Later"},
    ]
    merged = merge_short_segments(cues)
    assert len(merged) == 2
    assert merged[0]["english_text"] == "Hi there"
    assert merged[0]["end_time"] == 1.8


def test_compare_structures():
    a = parse_srt_text(SAMPLE)
    b = parse_srt_text(SAMPLE.replace("00:00:04,000", "00:00:04,500"))
    diffs = compare_structures(a, b)
    assert any("start differs" in d for d in diffs)
    assert compare_structures(a, a) == []

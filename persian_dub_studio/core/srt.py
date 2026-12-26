"""Pure-Python SRT parse / write. Segment count and timestamps are never altered."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

_SRT_TIME_RE = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")


def srt_time_to_sec(ts: str) -> float:
    m = _SRT_TIME_RE.search(ts)
    if not m:
        raise ValueError(f"Invalid SRT timestamp: {ts!r}")
    h, mi, s, ms = m.groups()
    return int(h) * 3600 + int(mi) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000.0


def sec_to_srt_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    total_ms = int(round(sec * 1000))
    h, rem = divmod(total_ms, 3600000)
    mi, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"


def parse_srt_text(raw: str, text_key: str = "english_text") -> List[Dict[str, Any]]:
    """Robust .srt text reader → sorted list of segment dicts."""
    raw = (raw or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n", raw.strip())

    segments: List[Dict[str, Any]] = []
    for block in blocks:
        lines = [line for line in block.split("\n") if line.strip() != ""]
        if len(lines) < 2:
            continue

        time_line = None
        text_lines: List[str] = []
        for i, line in enumerate(lines):
            if "-->" in line:
                time_line = line
                text_lines = lines[i + 1 :]
                break
        if time_line is None:
            continue

        try:
            start_str, end_str = [p.strip() for p in time_line.split("-->")]
            start = srt_time_to_sec(start_str)
            end = srt_time_to_sec(end_str)
        except Exception:
            continue

        text = " ".join(t.strip() for t in text_lines if t.strip())
        if not text or end <= start:
            continue
        segments.append({text_key: text, "start_time": start, "end_time": end})

    segments.sort(key=lambda s: s["start_time"])
    return segments


def parse_srt_file(path: str, text_key: str = "english_text") -> List[Dict[str, Any]]:
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    return parse_srt_text(raw, text_key=text_key)


def format_srt(segments: List[Dict[str, Any]], text_key: str) -> str:
    out: List[str] = []
    for i, seg in enumerate(segments, start=1):
        text = str(seg.get(text_key, "")).strip()
        out.append(str(i))
        out.append(f"{sec_to_srt_time(seg['start_time'])} --> {sec_to_srt_time(seg['end_time'])}")
        out.append(text)
        out.append("")
    return "\n".join(out)


def write_srt_file(path: str, segments: List[Dict[str, Any]], text_key: str) -> str:
    content = format_srt(segments, text_key)
    Path(path).write_text(content, encoding="utf-8")
    return path


def merge_short_segments(
    segments: List[Dict[str, Any]],
    *,
    text_key: str = "english_text",
    min_duration: float = 0.9,
    max_gap: float = 0.55,
    max_chars: int = 180,
) -> List[Dict[str, Any]]:
    """Merge tiny ASR fragments into readable cues (keeps timestamps monotonic)."""
    if not segments:
        return []

    merged: List[Dict[str, Any]] = [dict(segments[0])]
    for seg in segments[1:]:
        prev = merged[-1]
        prev_dur = prev["end_time"] - prev["start_time"]
        gap = seg["start_time"] - prev["end_time"]
        combined_len = len(prev.get(text_key, "")) + len(seg.get(text_key, "")) + 1
        if prev_dur < min_duration and gap <= max_gap and combined_len <= max_chars:
            prev["english_text" if text_key == "english_text" else text_key] = (
                prev.get(text_key, "").rstrip() + " " + seg.get(text_key, "").lstrip()
            ).strip()
            prev["end_time"] = max(prev["end_time"], seg["end_time"])
        else:
            merged.append(dict(seg))
    return merged


def compare_structures(a: List[Dict[str, Any]], b: List[Dict[str, Any]]) -> List[str]:
    """Return human-readable differences in cue count / timing between two SRTs."""
    diffs: List[str] = []
    if len(a) != len(b):
        diffs.append(f"cue count mismatch: {len(a)} vs {len(b)}")
    for i, (x, y) in enumerate(zip(a, b)):
        if abs(float(x["start_time"]) - float(y["start_time"])) > 0.01:
            diffs.append(f"cue {i + 1}: start differs")
        if abs(float(x["end_time"]) - float(y["end_time"])) > 0.01:
            diffs.append(f"cue {i + 1}: end differs")
    return diffs

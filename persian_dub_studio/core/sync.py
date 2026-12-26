"""Deterministic dubbing timeline planner (pure logic, fully unit-tested).

Every Persian cue is placed at the original cue start. Speech is time-warped
inside a hard intelligibility window ``[speed_min, speed_max]``; if a cue is
still too long it is trimmed at the next cue start with a short fade instead of
overlapping the next speaker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class PlacedClip:
    index: int
    start: float
    end: float
    target: float
    natural: float
    tempo: float
    mode: str  # fit | clamped | trimmed | empty
    warn: str = ""


@dataclass
class TimelinePlan:
    items: List[PlacedClip] = field(default_factory=list)
    total_duration: float = 0.0

    @property
    def warnings(self) -> List[str]:
        return [f"cue {i.index + 1}: {i.warn}" for i in self.items if i.warn]

    def counts(self) -> dict:
        out: dict = {}
        for item in self.items:
            out[item.mode] = out.get(item.mode, 0) + 1
        return out


def plan_timeline(
    cues: List[dict],
    natural_durations: List[float],
    video_duration: float,
    *,
    speed_min: float = 0.90,
    speed_max: float = 1.12,
    min_clip: float = 0.12,
) -> TimelinePlan:
    """Compute placement + tempo for each cue without ever crossing cue boundaries."""
    speed_min = max(0.5, float(speed_min))
    speed_max = max(speed_min, float(speed_max))
    total = max(float(video_duration or 0.0), 0.0)
    items: List[PlacedClip] = []

    for i, cue in enumerate(cues):
        start = max(0.0, float(cue["start_time"]))
        end = max(start + min_clip, float(cue["end_time"]))
        if video_duration and video_duration > 0:
            end = min(end, max(start + min_clip, video_duration))
        natural = float(natural_durations[i]) if i < len(natural_durations) else 0.0
        if natural <= 1e-4:
            items.append(PlacedClip(i, start, start, end - start, 0.0, 1.0, "empty", "no audio generated"))
            continue

        next_start = None
        if i + 1 < len(cues):
            next_start = max(start + min_clip, float(cues[i + 1]["start_time"]))
        slot_end = end
        if next_start is not None:
            slot_end = min(slot_end, next_start) if next_start > start + min_clip else slot_end
        target = max(min_clip, slot_end - start)

        ideal = natural / target
        if ideal <= 1.0 + 0.005:
            tempo = 1.0
        else:
            tempo = max(speed_min, min(speed_max, ideal))
        fitted = natural / tempo
        mode = "fit"
        warn = ""
        if fitted > target + 0.02:
            mode = "trimmed"
            warn = f"speech {fitted:.2f}s exceeds slot {target:.2f}s (speed clamped at {tempo:.2f}x)"
        elif ideal > speed_max + 0.01:
            mode = "clamped"
            warn = f"speed clamped to {tempo:.2f}x (ideal {ideal:.2f}x)"

        items.append(PlacedClip(i, start, start + target, target, natural, tempo, mode, warn))

    if total <= 0.0 and items:
        total = max(item.start + item.target for item in items)
    return TimelinePlan(items=items, total_duration=total)


def build_speech_track(
    clips: List["object"],
    plan: TimelinePlan,
    sample_rate: int,
    *,
    fade_ms: int = 12,
):
    """Mix time-warped clips into a full-length mono float32 track."""
    import numpy as np

    total_samples = max(1, int(round(plan.total_duration * sample_rate)))
    track = np.zeros(total_samples, dtype=np.float32)
    fade = max(1, int(sample_rate * fade_ms / 1000))

    for clip, item in zip(clips, plan.items):
        data = np.asarray(clip, dtype=np.float32)
        if data.size == 0 or item.mode == "empty":
            continue
        speed = item.tempo if item.tempo > 0 else 1.0
        if abs(speed - 1.0) > 1e-3:
            n_out = max(1, int(round(len(data) / speed)))
            x_old = np.linspace(0.0, 1.0, len(data), endpoint=False)
            x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
            data = np.interp(x_new, x_old, data).astype(np.float32)
        max_len = max(1, int(round(item.target * sample_rate)))
        if data.size > max_len:
            data = data[:max_len].copy()
            n_fade = min(fade, data.size)
            data[-n_fade:] *= np.linspace(1.0, 0.0, n_fade, dtype=np.float32)
        offset = int(round(item.start * sample_rate))
        if offset >= total_samples:
            continue
        end = min(total_samples, offset + data.size)
        track[offset:end] += data[: end - offset]

    peak = float(np.max(np.abs(track))) if track.size else 0.0
    if peak > 0.98:
        track *= 0.98 / peak
    return track

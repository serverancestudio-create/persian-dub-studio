import numpy as np

from persian_dub_studio.core.sync import build_speech_track, plan_timeline


def test_plan_fit_and_clamped():
    cues = [
        {"start_time": 0.0, "end_time": 2.0},
        {"start_time": 3.0, "end_time": 4.0},
    ]
    plan = plan_timeline(cues, [1.8, 5.0], 10.0, speed_min=0.9, speed_max=1.12)
    assert plan.items[0].mode == "fit"
    assert plan.items[0].tempo == 1.0
    assert plan.items[1].mode == "trimmed"
    assert plan.items[1].tempo == 1.12
    assert plan.items[1].warn


def test_plan_never_crosses_next_cue():
    cues = [
        {"start_time": 0.0, "end_time": 2.0},
        {"start_time": 1.5, "end_time": 3.0},
    ]
    plan = plan_timeline(cues, [1.9, 1.0], 5.0)
    first, second = plan.items
    assert first.start + first.target <= second.start + 1e-6
    assert second.start >= 1.5


def test_plan_empty_and_total():
    cues = [{"start_time": 0.0, "end_time": 1.0}]
    plan = plan_timeline(cues, [0.0], 0.0)
    assert plan.items[0].mode == "empty"
    assert plan.total_duration == 1.0


def test_build_speech_track_places_audio_without_overlap():
    sr = 8000
    cues = [
        {"start_time": 0.0, "end_time": 1.0},
        {"start_time": 1.2, "end_time": 2.2},
    ]
    tone = np.ones(int(0.5 * sr), dtype=np.float32) * 0.5
    clips = [tone, tone]
    plan = plan_timeline(cues, [c.size / sr for c in clips], 2.5)
    track = build_speech_track(clips, plan, sr)
    assert track.size == int(2.5 * sr)
    assert np.max(np.abs(track)) > 0.2
    assert np.max(np.abs(track[int(1.05 * sr):int(1.15 * sr)])) < 1e-4


def test_build_speech_track_trims_overlong_clip():
    sr = 8000
    cues = [{"start_time": 0.0, "end_time": 1.0}]
    clip = np.ones(int(3.0 * sr), dtype=np.float32) * 0.4
    plan = plan_timeline(cues, [clip.size / sr], 1.0, speed_min=1.0, speed_max=1.12)
    track = build_speech_track([clip], plan, sr)
    assert track.size == sr
    assert abs(float(track[-1])) < 0.05

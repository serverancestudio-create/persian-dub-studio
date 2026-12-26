from pathlib import Path

import numpy as np

from persian_dub_studio.core.audio import read_wav, resample, trim_silence, write_wav
from persian_dub_studio.core.checkpoint import CheckpointManager, PipelineStage


def test_wav_roundtrip(tmp_path: Path):
    samples = np.sin(np.linspace(0, 6.28, 1000)).astype(np.float32) * 0.5
    path = tmp_path / "a.wav"
    write_wav(path, samples, 16000)
    got, sr = read_wav(path)
    assert sr == 16000
    assert got.shape[0] == samples.shape[0]
    assert np.max(np.abs(got - samples)) < 0.01


def test_resample_and_trim():
    ramp = np.ones(22050, dtype=np.float32) * 0.5
    out = resample(ramp, 22050, 16000)
    assert abs(out.size - 16000) <= 2
    silence = np.zeros(1000, dtype=np.float32)
    tone = np.ones(2000, dtype=np.float32) * 0.3
    trimmed = trim_silence(np.concatenate([silence, tone, silence]), 8000)
    assert 2000 <= trimmed.size <= 2600


def test_checkpoint_lifecycle(tmp_path: Path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"fake")
    mgr = CheckpointManager(str(video), str(tmp_path))
    assert mgr.state is None
    assert not mgr.can_resume_from(PipelineStage.TRANSCRIBE)
    mgr.reset("en", "amir")
    en = mgr.english_srt()
    en.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
    mgr.save_transcribe(str(en), 1, "en", "amir")
    assert mgr.can_resume_from(PipelineStage.TRANSCRIBE)
    assert not mgr.can_resume_from(PipelineStage.SYNTHESIZE)
    assert mgr.has_valid_file(str(en))
    # reload from disk
    again = CheckpointManager(str(video), str(tmp_path))
    assert again.state.stage == PipelineStage.TRANSCRIBE
    assert again.state.cue_count == 1

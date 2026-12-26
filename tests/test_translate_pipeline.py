from pathlib import Path

import numpy as np

import persian_dub_studio.core.pipeline as pipeline_mod
from persian_dub_studio.core.config import Settings
from persian_dub_studio.core.pipeline import DubbingPipeline, cue_fingerprint
from persian_dub_studio.core.render import MediaInfo
from persian_dub_studio.core.translate import NllbTranslator, source_code, split_for_translation, translate_segments


class _FakeTranslator:
    batch_size = 2

    def translate_batch(self, texts):
        return [f"tarjome {t}" for t in texts]


def test_source_code_mapping():
    assert source_code("en") == "eng_Latn"
    assert source_code("de") == "deu_Latn"
    assert source_code("unknown") == "eng_Latn"


def test_split_for_translation_keeps_all_text():
    text = "First sentence. " * 40
    parts = split_for_translation(text, max_chars=100)
    assert len(parts) > 1
    assert all(len(p) <= 100 for p in parts)
    assert parts[0].startswith("First sentence.")


def test_translate_segments_preserves_count_and_timing():
    segments = [
        {"start_time": 0.0, "end_time": 1.5, "english_text": "Hello"},
        {"start_time": 2.0, "end_time": 3.0, "english_text": "World"},
    ]
    out = translate_segments(segments, _FakeTranslator())
    assert len(out) == 2
    assert out[0]["persian_text"] == "tarjome Hello"
    assert out[1]["start_time"] == 2.0
    assert "persian_text" not in segments[0]


def test_nllb_decode_strips_lang_tokens():
    t = NllbTranslator.__new__(NllbTranslator)

    class _SP:
        def decode(self, tokens):
            return " ".join(tokens)

    t._sp = _SP()
    t.tgt_lang = "pes_Arab"
    assert t._decode(["pes_Arab", "salam", "</s>"]) == "salam"


def test_cue_fingerprint_changes():
    a = [{"start_time": 0, "end_time": 1, "persian_text": "a"}]
    b = [{"start_time": 0, "end_time": 1, "persian_text": "b"}]
    assert cue_fingerprint(a) != cue_fingerprint(b)


def test_pipeline_preflight_reports_missing_video(tmp_path: Path):
    p = DubbingPipeline(str(tmp_path / "missing.mp4"), Settings())
    assert any("not found" in problem for problem in p.preflight())


def test_pipeline_with_mocked_stages(tmp_path: Path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"0000")
    monkeypatch.setattr(pipeline_mod, "find_ffmpeg", lambda: "/usr/bin/ffmpeg")
    monkeypatch.setattr(pipeline_mod, "missing_models", lambda *a, **k: [])
    monkeypatch.setattr(
        pipeline_mod, "probe_media",
        lambda path: MediaInfo(path=path, duration=4.0, width=1280, height=720, fps=25.0, has_audio=True, has_video=True),
    )
    monkeypatch.setattr(pipeline_mod, "transcribe_video", lambda *a, **k: [
        {"start_time": 0.0, "end_time": 1.5, "english_text": "Hello"},
        {"start_time": 2.0, "end_time": 3.5, "english_text": "World"},
    ])
    monkeypatch.setattr(pipeline_mod, "require_model", lambda *a, **k: tmp_path)
    monkeypatch.setattr(pipeline_mod, "NllbTranslator", lambda *a, **k: _FakeTranslator())
    monkeypatch.setattr(pipeline_mod, "synthesize_segments", lambda segs, *a, **k: (
        [np.ones(int(22050 * 0.4), dtype=np.float32) * 0.3, np.ones(int(22050 * 0.5), dtype=np.float32) * 0.3], 22050
    ))
    monkeypatch.setattr(pipeline_mod, "render_dubbed_video", lambda *a, **k: str(tmp_path / "clip_persian_dub.mp4"))

    logs = []
    p = DubbingPipeline(str(video), Settings(), output_dir=str(tmp_path), resume=False,
                        log=lambda lvl, msg: logs.append((lvl, msg)))
    result = p.run()
    assert result.cues == 2
    assert Path(result.persian_srt).is_file()
    assert Path(result.english_srt).is_file()
    assert "tarjome Hello" in Path(result.persian_srt).read_text(encoding="utf-8")
    assert any(level == "success" for level, _ in logs)

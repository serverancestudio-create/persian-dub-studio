from pathlib import Path

import pytest

from persian_dub_studio.core.config import Settings, load_settings, save_settings
from persian_dub_studio.core.exceptions import ModelMissingError
from persian_dub_studio.core.models import (
    SPECS,
    model_status,
    require_model,
    resolve_model,
    voice_model_key,
)


def test_settings_roundtrip(tmp_path: Path):
    path = tmp_path / "config.json"
    s = Settings(voice="ganji", beam_size=4, speed_min=0.85, speed_max=1.2, threads=3)
    save_settings(s, path)
    loaded = load_settings(path)
    assert loaded.voice == "ganji"
    assert loaded.beam_size == 4
    assert loaded.speed_min == 0.85
    assert loaded.threads == 3


def test_settings_normalizes_bad_values(tmp_path: Path):
    s = Settings(voice="nope", beam_size=99, speed_min=0.1, speed_max=99, threads=-4)
    n = s.normalized()
    assert n.voice == "amir"
    assert 1 <= n.beam_size <= 8
    assert n.speed_min >= 0.75
    assert n.speed_max <= 1.5
    assert n.threads == 0


def test_corrupt_config_falls_back(tmp_path: Path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_settings(path).voice == "amir"


def test_model_discovery_from_env(tmp_path: Path, monkeypatch):
    model_dir = tmp_path / "nllb-200-distilled-600M-ct2-int8"
    model_dir.mkdir()
    (model_dir / "model.bin").write_bytes(b"x" * 2048)
    (model_dir / "sentencepiece.bpe.model").write_bytes(b"y" * 2048)
    monkeypatch.setenv("PDS_MODELS_DIR", str(tmp_path))
    assert resolve_model("nllb") == model_dir
    rows = {r["key"]: r for r in model_status()}
    assert rows["nllb"]["found"] is True
    assert resolve_model("vad") is None or rows["vad"]["kind"] == "file"


def test_require_model_error(monkeypatch, tmp_path: Path):
    from persian_dub_studio.core.models import ModelSpec

    monkeypatch.setitem(SPECS, "ghost", ModelSpec(
        key="ghost", title_fa="x", title_en="Ghost", kind="folder",
        dir_names=("does-not-exist-anywhere",), required_patterns=("model.bin",),
    ))
    with pytest.raises(ModelMissingError) as err:
        require_model("ghost")
    assert "fetch_models.py" in err.value.format()


def test_voice_model_key():
    assert voice_model_key("ganji") == "voice_ganji"
    assert voice_model_key("bogus") == "voice_amir"

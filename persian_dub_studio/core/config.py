"""User settings persisted as plain JSON (no keyring / network involved)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict

from persian_dub_studio.core.exceptions import ConfigError
from persian_dub_studio.utils.paths import user_data_dir

CONFIG_FILE = user_data_dir() / "config.json"

VOICES = {
    "amir": {
        "id": "amir",
        "label_fa": "امیر — صدای مردانه",
        "label_en": "Amir — male voice",
        "dir_name": "vits-piper-fa_IR-amir-medium",
        "archive": "vits-piper-fa_IR-amir-medium.tar.bz2",
    },
    "ganji": {
        "id": "ganji",
        "label_fa": "گنجی — صدای زنانه",
        "label_en": "Ganji — female voice",
        "dir_name": "vits-piper-fa_IR-ganji-medium",
        "archive": "vits-piper-fa_IR-ganji-medium.tar.bz2",
    },
}

SOURCE_LANGUAGES = [
    ("auto", "تشخیص خودکار", "Auto detect"),
    ("en", "انگلیسی", "English"),
    ("fa", "فارسی", "Persian"),
    ("de", "آلمانی", "German"),
    ("fr", "فرانسوی", "French"),
    ("es", "اسپانیایی", "Spanish"),
    ("ar", "عربی", "Arabic"),
    ("tr", "ترکی", "Turkish"),
    ("ru", "روسی", "Russian"),
]


@dataclass
class Settings:
    # Translation / ASR
    source_language: str = "auto"
    voice: str = "amir"
    beam_size: int = 2
    threads: int = 0  # 0 = automatic
    # Timing
    speed_min: float = 0.90
    speed_max: float = 1.12
    # Output
    output_dir: str = ""
    keep_original_audio: bool = False
    original_volume: float = 0.10
    burn_subtitles: bool = False
    # Optional per-model directory overrides: {"nllb": "/path", "whisper": "...", ...}
    model_paths: Dict[str, str] = field(default_factory=dict)

    def normalized(self) -> "Settings":
        s = Settings(**{**asdict(self)})
        s.voice = s.voice if s.voice in VOICES else "amir"
        s.source_language = s.source_language or "auto"
        s.beam_size = max(1, min(8, int(s.beam_size or 2)))
        s.threads = max(0, int(s.threads or 0))
        s.speed_min = max(0.75, min(1.0, float(s.speed_min or 0.9)))
        s.speed_max = max(1.0, min(1.5, float(s.speed_max or 1.12)))
        s.original_volume = max(0.0, min(1.0, float(s.original_volume if s.original_volume is not None else 0.1)))
        if not isinstance(s.model_paths, dict):
            s.model_paths = {}
        return s

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self.normalized())

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Settings":
        base = cls()
        for key in asdict(base):
            if key in data and data[key] is not None:
                setattr(base, key, data[key])
        return base.normalized()


def load_settings(path: Path | str = CONFIG_FILE) -> Settings:
    p = Path(path)
    if not p.exists():
        return Settings()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ConfigError("config.json must contain a JSON object")
        return Settings.from_dict(data)
    except ConfigError:
        raise
    except Exception as exc:  # corrupt config should never brick the app
        return Settings()


def save_settings(settings: Settings, path: Path | str = CONFIG_FILE) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(settings.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp, p)
    return p

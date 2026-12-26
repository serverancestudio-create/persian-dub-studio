"""Offline model registry: discovery, verification and status reporting.

All models are plain local folders. Nothing in this module touches the network;
``scripts/fetch_models.py`` performs optional downloads / local copies.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from persian_dub_studio.core.config import VOICES
from persian_dub_studio.core.exceptions import ModelMissingError
from persian_dub_studio.utils.paths import app_root, models_cache_dir

NLLB_DIR_NAME = "nllb-200-distilled-600M-ct2-int8"
WHISPER_DIR_NAME = "sherpa-onnx-whisper-base"
VAD_FILE_NAME = "silero_vad.onnx"

_NLLB_BASE = "https://huggingface.co/JustFrederik/nllb-200-distilled-600M-ct2-int8/resolve/main/"
_ASR_BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
_TTS_BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"

@dataclass(frozen=True)
class ModelSpec:
    key: str
    title_fa: str
    title_en: str
    kind: str  # "folder" | "file"
    dir_names: tuple[str, ...]
    required_patterns: tuple[str, ...] = ()
    approx_mb: int = 0
    fetch: tuple[tuple[str, str], ...] = ()  # (filename, url)
    library_paths: tuple[Path, ...] = ()
    archives: tuple[str, ...] = ()
    description_fa: str = ""
    description_en: str = ""


SPECS: Dict[str, ModelSpec] = {
    "nllb": ModelSpec(
        key="nllb",
        title_fa="مترجم NLLB-200 (۶۰۰M فشرده)",
        title_en="NLLB-200 distilled 600M (int8)",
        kind="folder",
        dir_names=(NLLB_DIR_NAME,),
        required_patterns=("model.bin", "sentencepiece.bpe.model"),
        approx_mb=600,
        fetch=(
            ("config.json", _NLLB_BASE + "config.json"),
            ("sentencepiece.bpe.model", _NLLB_BASE + "sentencepiece.bpe.model"),
            ("shared_vocabulary.txt", _NLLB_BASE + "shared_vocabulary.txt"),
            ("tokenizer.json", _NLLB_BASE + "tokenizer.json"),
            ("model.bin", _NLLB_BASE + "model.bin"),
        ),
        library_paths=(
            Path.home() / "AI_MODELS" / "05_Translation_NLLB" / NLLB_DIR_NAME,
        ),
        description_fa="ترجمهٔ کاملاً آفلاین انگلیسی → فارسی با کیفیت بالا (CTranslate2 int8، حدود ۶۰۰ مگابایت)",
        description_en="Fully offline English→Persian translation (CTranslate2 int8, ~600 MB)",
    ),
    "whisper": ModelSpec(
        key="whisper",
        title_fa="تبدیل گفتار به متن Whisper Base",
        title_en="Whisper Base speech recognizer",
        kind="folder",
        dir_names=(WHISPER_DIR_NAME,),
        required_patterns=("*encoder*.onnx", "*decoder*.onnx", "tokens.txt"),
        approx_mb=200,
        archives=("sherpa-onnx-whisper-base.tar.bz2",),
        fetch=(("sherpa-onnx-whisper-base.tar.bz2", _ASR_BASE + "sherpa-onnx-whisper-base.tar.bz2"),),
        description_fa="تشخیص گفتار آفلاین با Whisper Base (سازگار با sherpa-onnx، دسکتاپ و اندروید)",
        description_en="Offline speech recognition with Whisper Base (sherpa-onnx, desktop + Android)",
    ),
    "vad": ModelSpec(
        key="vad",
        title_fa="تشخیص فعالیت صوتی Silero VAD",
        title_en="Silero VAD voice activity detector",
        kind="file",
        dir_names=(VAD_FILE_NAME,),
        required_patterns=("silero_vad.onnx",),
        approx_mb=1,
        fetch=(("silero_vad.onnx", _ASR_BASE + "silero_vad.onnx"),),
        description_fa="بخش‌بندی هوشمند گفتار برای زیرنویس دقیق‌تر (۶۰۰ کیلوبایت)",
        description_en="Smart speech segmentation for accurate cues (~600 KB)",
    ),
    "voice_amir": ModelSpec(
        key="voice_amir",
        title_fa="صدای فارسی «امیر»",
        title_en="Persian voice “Amir” (male)",
        kind="folder",
        dir_names=(VOICES["amir"]["dir_name"],),
        required_patterns=("*.onnx", "tokens.txt"),
        approx_mb=65,
        archives=(VOICES["amir"]["archive"],),
        fetch=((VOICES["amir"]["archive"], _TTS_BASE + VOICES["amir"]["archive"]),),
        description_fa="صدای مردانهٔ فارسی Piper (VITS، آفلاین، سریع روی CPU)",
        description_en="Persian male Piper voice (VITS, offline, fast on CPU)",
    ),
    "voice_ganji": ModelSpec(
        key="voice_ganji",
        title_fa="صدای فارسی «گنجی»",
        title_en="Persian voice “Ganji” (female)",
        kind="folder",
        dir_names=(VOICES["ganji"]["dir_name"],),
        required_patterns=("*.onnx", "tokens.txt"),
        approx_mb=65,
        archives=(VOICES["ganji"]["archive"],),
        fetch=((VOICES["ganji"]["archive"], _TTS_BASE + VOICES["ganji"]["archive"]),),
        description_fa="صدای زنانهٔ فارسی Piper (VITS، آفلاین، سریع روی CPU)",
        description_en="Persian female Piper voice (VITS, offline, fast on CPU)",
    ),
}

def _matches(directory: Path, patterns: Iterable[str]) -> bool:
    for pattern in patterns:
        if not any(directory.glob(pattern)):
            return False
    return True


def _search_roots() -> List[Path]:
    roots: List[Path] = []
    env_dir = os.environ.get("PDS_MODELS_DIR")
    if env_dir:
        roots.append(Path(env_dir).expanduser())
    roots.append(app_root() / "models")
    roots.append(Path.cwd() / "models")
    roots.append(models_cache_dir())
    return roots


def candidate_paths(key: str, overrides: Optional[Dict[str, str]] = None) -> List[Path]:
    spec = SPECS[key]
    out: List[Path] = []

    if overrides and overrides.get(key):
        override = Path(overrides[key]).expanduser()
        out.append(override)
        if spec.kind == "folder":
            out.extend(override / name for name in spec.dir_names)

    for root in _search_roots():
        out.extend(root / name for name in spec.dir_names)

    if spec.kind == "folder":
        out.extend(spec.library_paths)

    seen: set[str] = set()
    unique: List[Path] = []
    for p in out:
        if str(p) not in seen:
            seen.add(str(p))
            unique.append(p)
    return unique


def resolve_model(key: str, overrides: Optional[Dict[str, str]] = None) -> Optional[Path]:
    """Return the first valid local path for ``key`` (folder or file), else ``None``."""
    spec = SPECS[key]
    for path in candidate_paths(key, overrides):
        try:
            if spec.kind == "file":
                if path.is_file() and path.stat().st_size > 1024:
                    return path
            elif path.is_dir() and _matches(path, spec.required_patterns):
                return path
        except OSError:
            continue
    return None


def require_model(key: str, overrides: Optional[Dict[str, str]] = None) -> Path:
    path = resolve_model(key, overrides)
    if path is None:
        spec = SPECS[key]
        raise ModelMissingError(
            f"Model '{spec.title_en}' ({key}) was not found locally.",
            hint=(
                "Copy the model folder into ./models/ or ~/.cache/persian-dub-studio/models/ "
                "or run: python scripts/fetch_models.py --from-laptop (or --download)."
            ),
        )
    return path


def _dir_size_mb(path: Path) -> float:
    try:
        if path.is_file():
            return path.stat().st_size / (1024 * 1024)
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / (1024 * 1024)
    except OSError:
        return 0.0


def model_status(overrides: Optional[Dict[str, str]] = None) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for key, spec in SPECS.items():
        path = resolve_model(key, overrides)
        rows.append(
            {
                "key": key,
                "title_fa": spec.title_fa,
                "title_en": spec.title_en,
                "kind": spec.kind,
                "found": path is not None,
                "path": str(path) if path else "",
                "size_mb": round(_dir_size_mb(path), 1) if path else 0.0,
                "approx_mb": spec.approx_mb,
                "description_fa": spec.description_fa,
                "description_en": spec.description_en,
            }
        )
    return rows


def all_models_ready(overrides: Optional[Dict[str, str]] = None, voice: str = "amir") -> bool:
    keys = ["nllb", "whisper", "vad", f"voice_{voice if voice in VOICES else 'amir'}"]
    return all(resolve_model(k, overrides) is not None for k in keys)


def missing_models(overrides: Optional[Dict[str, str]] = None, voice: str = "amir") -> List[str]:
    keys = ["nllb", "whisper", "vad", f"voice_{voice if voice in VOICES else 'amir'}"]
    return [k for k in keys if resolve_model(k, overrides) is None]


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def find_in_dir(directory: Path, pattern: str) -> Optional[Path]:
    """First matching file inside ``directory`` (sorted for determinism)."""
    hits = sorted(p for p in directory.rglob(pattern) if p.is_file())
    return hits[0] if hits else None


def voice_model_key(voice: str) -> str:
    return f"voice_{voice if voice in VOICES else 'amir'}"

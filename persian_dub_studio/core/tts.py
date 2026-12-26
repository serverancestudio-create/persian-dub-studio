"""Offline Persian voice synthesis with Piper (VITS) via sherpa-onnx."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from persian_dub_studio.core.audio import resample, trim_silence
from persian_dub_studio.core.exceptions import ModelMissingError, SynthesisError
from persian_dub_studio.core.models import find_in_dir, require_model, voice_model_key

LogFn = Callable[[str, str], None]
ProgressFn = Callable[[int], None]

_TAG_RE = re.compile(r"<[^>]+>")
_SPACES_RE = re.compile(r"\s+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?؟…;؛:])\s+")
_ZERO_WIDTH = "\u200b\u200c\u200d\u200e\u200f\ufeff"


def clean_persian_text(text: str) -> str:
    """Normalise subtitle text for TTS: strip tags, collapse spaces, fix bidi noise."""
    text = _TAG_RE.sub(" ", text or "")
    text = text.replace("\u200c", " ")  # ZWNJ reads as a clean word gap in Piper
    for ch in _ZERO_WIDTH:
        text = text.replace(ch, "")
    text = text.replace("ي", "ی").replace("ك", "ک")
    return _SPACES_RE.sub(" ", text).strip()


def split_tts_text(text: str, max_chars: int = 180) -> List[str]:
    """Split long Persian sentences so the VITS model stays stable."""
    text = clean_persian_text(text)
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    parts: List[str] = []
    for sentence in _SENTENCE_SPLIT.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        while len(sentence) > max_chars:
            cut = sentence.rfind(" ", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            parts.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            parts.append(sentence)
    return parts or [text[:max_chars]]


class PiperVoice:
    """Lazy-loaded sherpa-onnx OfflineTts wrapper for a single Persian voice."""

    def __init__(
        self,
        voice: str = "amir",
        *,
        threads: int = 2,
        overrides: Optional[Dict[str, str]] = None,
    ) -> None:
        self.voice = voice if voice in ("amir", "ganji") else "amir"
        self.threads = max(1, int(threads or 2))
        self.overrides = overrides
        self.model_dir: Path = require_model(voice_model_key(self.voice), overrides)
        self._tts: Any = None
        self._sample_rate = 22050

    @property
    def sample_rate(self) -> int:
        self._load()
        return self._sample_rate

    def _load(self) -> None:
        if self._tts is not None:
            return
        import sherpa_onnx

        model_file = find_in_dir(self.model_dir, "*.onnx")
        tokens = find_in_dir(self.model_dir, "tokens.txt")
        if not model_file or not tokens:
            raise ModelMissingError(
                f"Persian voice model is incomplete in {self.model_dir}",
                hint="Expected *.onnx and tokens.txt (Piper VITS voice).",
            )
        espeak = self.model_dir / "espeak-ng-data"
        if not espeak.is_dir():
            maybe = find_in_dir(self.model_dir, "phontab")
            espeak = maybe.parent if maybe else self.model_dir
        lexicon = find_in_dir(self.model_dir, "*.txt")
        # Prefer a dedicated lexicon file when the voice ships one.
        candidate = self.model_dir / f"{self.voice}.lexicon"
        lexicon_path = str(candidate) if candidate.is_file() else ""
        vits = sherpa_onnx.OfflineTtsVitsModelConfig(
            model=str(model_file),
            lexicon=lexicon_path,
            tokens=str(tokens),
            data_dir=str(espeak),
            noise_scale=0.667,
            noise_scale_w=0.8,
            length_scale=1.0,
        )
        model_cfg = sherpa_onnx.OfflineTtsModelConfig(
            vits=vits, num_threads=self.threads, debug=False, provider="cpu"
        )
        config = sherpa_onnx.OfflineTtsConfig(model=model_cfg, max_num_sentences=1)
        try:
            self._tts = sherpa_onnx.OfflineTts(config)
            self._sample_rate = int(self._tts.sample_rate) or 22050
        except Exception as exc:
            raise SynthesisError(f"Failed to load Persian voice '{self.voice}': {exc}") from exc

    def synthesize(self, text: str, speed: float = 1.0) -> Tuple[np.ndarray, int]:
        """Synthesize text → (float32 mono samples, sample_rate)."""
        self._load()
        parts = split_tts_text(text)
        if not parts:
            return np.zeros(0, dtype=np.float32), self._sample_rate
        pieces: List[np.ndarray] = []
        gap = np.zeros(int(self._sample_rate * 0.06), dtype=np.float32)
        for part in parts:
            try:
                audio = self._tts.generate(part, sid=0, speed=float(speed))
                samples = np.asarray(audio.samples, dtype=np.float32)
            except Exception as exc:
                raise SynthesisError(f"TTS failed for part: {part[:60]!r} - {exc}") from exc
            if samples.size:
                if pieces:
                    pieces.append(gap)
                pieces.append(samples)
        if not pieces:
            return np.zeros(0, dtype=np.float32), self._sample_rate
        merged = np.concatenate(pieces).astype(np.float32)
        return trim_silence(merged, self._sample_rate), self._sample_rate


def synthesize_segments(
    segments: List[Dict[str, Any]],
    voice: str,
    *,
    threads: int = 2,
    speed: float = 1.0,
    overrides: Optional[Dict[str, str]] = None,
    log: Optional[LogFn] = None,
    progress: Optional[ProgressFn] = None,
    check_cancel: Optional[Callable[[], None]] = None,
) -> Tuple[List[np.ndarray], int]:
    """Synthesize every cue; returns (clips, sample_rate) with one clip per cue."""
    def _log(level: str, msg: str) -> None:
        if log:
            log(level, msg)

    engine = PiperVoice(voice, threads=threads, overrides=overrides)
    sr = engine.sample_rate
    clips: List[np.ndarray] = []
    total = len(segments)
    _log("info", f"Loading Persian voice '{voice}' ({sr} Hz) …")
    for i, seg in enumerate(segments):
        if check_cancel:
            check_cancel()
        text = str(seg.get("persian_text", ""))
        if not clean_persian_text(text):
            clips.append(np.zeros(0, dtype=np.float32))
        else:
            samples, cur_sr = engine.synthesize(text, speed=speed)
            if cur_sr != sr:
                samples = resample(samples, cur_sr, sr)
            clips.append(samples)
        if progress:
            progress(int(100 * (i + 1) / max(1, total)))
        if (i + 1) % 10 == 0 or i + 1 == total:
            _log("info", f"Synthesized {i + 1}/{total} cues …")
    return clips, sr

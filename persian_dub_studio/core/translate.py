"""Fully offline English → Persian translation with NLLB-200 distilled 600M.

Uses the CTranslate2 int8 model already present on the machine (no network,
no API key, no transformers dependency). SentencePiece handles the NLLB
vocabulary; language codes are forced via source prefix + target prefix.
"""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from persian_dub_studio.core.exceptions import ModelMissingError, TranslationError
from persian_dub_studio.core.models import require_model

# NLLB-200 FLORES-200 language codes for supported source languages.
NLLB_LANG_CODES: Dict[str, str] = {
    "en": "eng_Latn",
    "fa": "pes_Arab",
    "de": "deu_Latn",
    "fr": "fra_Latn",
    "es": "spa_Latn",
    "ar": "arb_Arab",
    "tr": "tur_Latn",
    "ru": "rus_Cyrl",
    "it": "ita_Latn",
    "pt": "por_Latn",
    "nl": "nld_Latn",
    "zh": "zho_Hans",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "hi": "hin_Deva",
    "ur": "urd_Arab",
}
TARGET_LANG = "pes_Arab"

_SENT_SPLIT = re.compile(r"(?<=[.!?؟…;؛:])\s+")


def source_code(lang: str) -> str:
    return NLLB_LANG_CODES.get((lang or "en").strip().lower(), "eng_Latn")


def split_for_translation(text: str, max_chars: int = 420) -> List[str]:
    """Split very long cues at sentence boundaries so NLLB never truncates."""
    text = " ".join(text.split())
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    parts: List[str] = []
    for sentence in _SENT_SPLIT.split(text):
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


class NllbTranslator:
    """Offline CTranslate2 NLLB translator (lazy loaded, thread-safe)."""

    def __init__(
        self,
        model_dir: Optional[str | Path] = None,
        *,
        src_lang: str = "eng_Latn",
        tgt_lang: str = TARGET_LANG,
        threads: int = 0,
        beam_size: int = 2,
        batch_size: int = 16,
        overrides: Optional[Dict[str, str]] = None,
    ) -> None:
        self.model_dir = Path(model_dir) if model_dir else require_model("nllb", overrides)
        self.src_lang = src_lang
        self.tgt_lang = tgt_lang
        self.beam_size = max(1, int(beam_size or 2))
        self.batch_size = max(1, int(batch_size or 16))
        self.threads = int(threads or 0)
        self._translator: Any = None
        self._sp: Any = None
        self._lock = threading.Lock()
        self._cache: Dict[str, str] = {}

    # ── model lifecycle ────────────────────────────────────────────────
    def _load(self) -> None:
        if self._translator is not None:
            return
        with self._lock:
            if self._translator is not None:
                return
            model_file = self.model_dir / "model.bin"
            sp_file = self.model_dir / "sentencepiece.bpe.model"
            if not model_file.is_file() or not sp_file.is_file():
                raise ModelMissingError(
                    f"NLLB model files are incomplete in {self.model_dir}",
                    hint="Expected model.bin and sentencepiece.bpe.model.",
                )
            try:
                import ctranslate2
                import sentencepiece as spm
            except ImportError as exc:  # pragma: no cover - dependency guard
                raise TranslationError(
                    "ctranslate2 / sentencepiece are not installed.\n"
                    "Install with:  pip install ctranslate2 sentencepiece"
                ) from exc
            self._sp = spm.SentencePieceProcessor(model_file=str(sp_file))
            self._translator = ctranslate2.Translator(
                str(self.model_dir),
                device="cpu",
                compute_type="int8",
                intra_threads=self.threads or 0,
                inter_threads=1,
            )

    # ── translation ─────────────────────────────────────────────────────
    def _encode(self, text: str) -> List[str]:
        pieces = self._sp.encode(text, out_type=str)
        return [self.src_lang, *pieces, "</s>"]

    def _decode(self, tokens: List[str]) -> str:
        if tokens and tokens[0] == self.tgt_lang:
            tokens = tokens[1:]
        if tokens and tokens[-1] == "</s>":
            tokens = tokens[:-1]
        return self._sp.decode(tokens).strip()

    def translate_batch(self, texts: List[str]) -> List[str]:
        """Translate a batch, preserving order and length exactly."""
        if not texts:
            return []
        self._load()
        if self._translator is None or self._sp is None:
            raise TranslationError("Translation engine failed to initialise")

        results: List[str] = [""] * len(texts)
        pending: List[int] = []
        for i, text in enumerate(texts):
            key = (text or "").strip()
            if not key:
                results[i] = ""
            elif key in self._cache:
                results[i] = self._cache[key]
            else:
                pending.append(i)

        for start in range(0, len(pending), self.batch_size):
            indices = pending[start : start + self.batch_size]
            chunk = [" ".join((texts[i] or "").split()) for i in indices]
            encoded = [self._encode(t) for t in chunk]
            try:
                out = self._translator.translate_batch(
                    encoded,
                    target_prefix=[[self.tgt_lang]] * len(encoded),
                    beam_size=self.beam_size,
                    max_decoding_length=min(512, max(48, max(len(t) for t in chunk) * 3)),
                    max_batch_size=self.batch_size,
                    repetition_penalty=1.05,
                    no_repeat_ngram_size=0,
                )
            except Exception as exc:  # retry one-by-one for resilience
                for i, enc in zip(indices, encoded):
                    try:
                        single = self._translator.translate_batch(
                            [enc],
                            target_prefix=[[self.tgt_lang]],
                            beam_size=self.beam_size,
                            max_decoding_length=256,
                        )
                        translated = self._decode(single[0].hypotheses[0])
                    except Exception as inner:
                        raise TranslationError(f"NLLB translation failed: {inner}") from exc
                    clean = " ".join((texts[i] or "").split())
                    results[i] = translated
                    if clean:
                        self._cache[clean] = translated
                continue

            for i, item in zip(indices, out):
                hypotheses = getattr(item, "hypotheses", None) or []
                if not hypotheses:
                    raise TranslationError(f"Empty translation for cue {i + 1}")
                translated = self._decode(hypotheses[0])
                results[i] = translated
                clean = " ".join((texts[i] or "").split())
                if clean:
                    self._cache[clean] = translated
        return results

    def translate_text(self, text: str) -> str:
        text = (text or "").strip()
        if not text:
            return ""
        parts = split_for_translation(text)
        translated_parts = self.translate_batch(parts)
        return " ".join(p.strip() for p in translated_parts if p.strip())

    def translate_texts(self, texts: List[str]) -> List[str]:
        """Translate arbitrary lines while keeping one output per input line."""
        expanded: List[str] = []
        owners: List[int] = []
        for i, text in enumerate(texts):
            parts = split_for_translation(text)
            if not parts:
                continue
            for part in parts:
                expanded.append(part)
                owners.append(i)
        translated = self.translate_batch(expanded)
        buckets: Dict[int, List[str]] = {}
        for owner, tr in zip(owners, translated):
            buckets.setdefault(owner, []).append(tr)
        out: List[str] = []
        for i in range(len(texts)):
            out.append(" ".join(p for p in buckets.get(i, []) if p).strip())
        return out


def translate_segments(
    segments: List[Dict[str, Any]],
    translator: NllbTranslator,
    *,
    log=None,
    progress=None,
) -> List[Dict[str, Any]]:
    """Translate ``english_text`` of each segment into ``persian_text``.

    The cue count and timestamps are never modified, so TTS alignment stays
    deterministic.
    """
    if not segments:
        return []
    texts = [str(s.get("english_text", "")) for s in segments]
    started = time.time()
    step = max(1, translator.batch_size)
    translated: List[str] = []
    for start in range(0, len(texts), step):
        batch = texts[start : start + step]
        translated.extend(translator.translate_batch([t for t in batch]))
        if log:
            log("info", f"Translating cues {min(start + step, len(texts))}/{len(texts)} …")
        if progress:
            progress(min(99, int(100 * (start + step) / max(1, len(texts)))))
    out: List[Dict[str, Any]] = []
    for seg, fa in zip(segments, translated):
        item = dict(seg)
        item["persian_text"] = (fa or "").strip()
        out.append(item)
    if log:
        log("success", f"Translated {len(out)} cues in {time.time() - started:.1f}s (offline NLLB)")
    return out

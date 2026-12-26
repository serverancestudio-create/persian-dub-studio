"""Offline speech recognition: Silero VAD + Whisper Base via sherpa-onnx."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from persian_dub_studio.core.exceptions import ModelMissingError, TranscriptionError
from persian_dub_studio.core.models import find_in_dir, require_model
from persian_dub_studio.core.srt import merge_short_segments
from persian_dub_studio.utils.ffmpeg_tools import find_ffmpeg

LogFn = Callable[[str, str], None]
ProgressFn = Callable[[int], None]

_WHISPER_LANGS = {
    "auto": "en",
    "en": "en",
    "fa": "fa",
    "de": "de",
    "fr": "fr",
    "es": "es",
    "ar": "ar",
    "tr": "tr",
    "ru": "ru",
    "it": "it",
    "pt": "pt",
    "nl": "nl",
    "zh": "zh",
    "ja": "ja",
    "ko": "ko",
    "hi": "hi",
    "ur": "ur",
}


def extract_audio_16k(video_path: str, out_wav: Optional[str] = None) -> str:
    """Extract a mono 16 kHz PCM WAV from any video using ffmpeg."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise TranscriptionError(
            "ffmpeg is required to extract audio.",
            hint="Install ffmpeg or place ffmpeg next to the application.",
        )
    if out_wav is None:
        fd, out_wav = tempfile.mkstemp(suffix="_16k.wav")
        os.close(fd)
    cmd = [
        ffmpeg, "-y", "-loglevel", "error", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", out_wav,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
    if proc.returncode != 0 or not os.path.isfile(out_wav):
        raise TranscriptionError(f"ffmpeg audio extraction failed: {proc.stderr.strip()[:300]}")
    return out_wav


def _read_wav_fast(path: str) -> Tuple[np.ndarray, int]:
    import wave

    with wave.open(path, "rb") as wf:
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
        channels = wf.getnchannels()
        width = wf.getsampwidth()
    if width != 2:
        raise TranscriptionError("Expected 16-bit PCM WAV from ffmpeg")
    data = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return np.ascontiguousarray(data, dtype=np.float32), rate


def detect_speech(
    samples: np.ndarray,
    sample_rate: int,
    vad_model: str | Path,
    *,
    threads: int = 1,
    threshold: float = 0.5,
    max_speech: float = 15.0,
) -> List[Tuple[float, float, np.ndarray]]:
    """Run Silero VAD and return (start_sec, end_sec, samples) speech segments."""
    import sherpa_onnx

    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model = str(vad_model)
    config.silero_vad.threshold = threshold
    config.silero_vad.min_silence_duration = 0.40
    config.silero_vad.min_speech_duration = 0.20
    config.silero_vad.max_speech_duration = max_speech
    config.sample_rate = 16000
    config.num_threads = max(1, threads)

    vad = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=120)
    window = config.silero_vad.window_size
    sr = 16000
    segments: List[Tuple[float, float, np.ndarray]] = []

    for offset in range(0, len(samples), window):
        vad.accept_waveform(samples[offset : offset + window])
        while not vad.empty():
            seg = vad.front
            start = seg.start / float(sr)
            clip = np.asarray(seg.samples, dtype=np.float32)
            if clip.size > 0:
                segments.append((start, start + clip.size / float(sr), clip))
            vad.pop()

    vad.flush()
    while not vad.empty():
        seg = vad.front
        start = seg.start / float(sr)
        clip = np.asarray(seg.samples, dtype=np.float32)
        if clip.size > 0:
            segments.append((start, start + clip.size / float(sr), clip))
        vad.pop()

    segments.sort(key=lambda item: item[0])
    return segments


def _fallback_segments(samples: np.ndarray, sample_rate: int, chunk_sec: float = 12.0):
    step = int(sample_rate * chunk_sec)
    out = []
    for offset in range(0, len(samples), step):
        clip = samples[offset : offset + step]
        if clip.size < sample_rate // 4:
            continue
        if float(np.sqrt(np.mean(clip * clip))) < 0.002:
            continue
        start = offset / sample_rate
        out.append((start, start + clip.size / sample_rate, clip))
    return out


def build_recognizer(
    whisper_dir: str | Path,
    *,
    language: str = "en",
    threads: int = 2,
):
    """Create a sherpa-onnx offline Whisper recognizer from a local model folder."""
    import sherpa_onnx

    folder = Path(whisper_dir)
    encoder = find_in_dir(folder, "*encoder*.onnx")
    decoder = find_in_dir(folder, "*decoder*.onnx")
    tokens = find_in_dir(folder, "tokens.txt")
    if not encoder or not decoder or not tokens:
        raise ModelMissingError(
            f"Whisper model files are incomplete in {folder}",
            hint="Expected *encoder*.onnx, *decoder*.onnx and tokens.txt.",
        )
    lang_code = _WHISPER_LANGS.get((language or "auto").lower(), "en")
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=str(encoder),
        decoder=str(decoder),
        tokens=str(tokens),
        language=lang_code,
        task="transcribe",
        num_threads=max(1, threads),
        decoding_method="greedy_search",
        debug=False,
    )


def transcribe_audio(
    wav_path: str,
    whisper_dir: str | Path,
    vad_model: str | Path,
    *,
    language: str = "auto",
    threads: int = 2,
    log: Optional[LogFn] = None,
    progress: Optional[ProgressFn] = None,
) -> List[Dict[str, Any]]:
    """Transcribe a 16 kHz WAV into ``[{start_time, end_time, english_text}]``."""
    def _log(level: str, msg: str) -> None:
        if log:
            log(level, msg)

    samples, sample_rate = _read_wav_fast(wav_path)
    if samples.size == 0:
        raise TranscriptionError("The extracted audio track is empty.")
    if sample_rate != 16000:
        raise TranscriptionError(f"Expected 16 kHz audio, got {sample_rate} Hz")

    _log("info", "Detecting speech regions (Silero VAD) …")
    try:
        segments = detect_speech(samples, sample_rate, vad_model, threads=threads)
    except Exception as exc:
        _log("warning", f"VAD unavailable ({exc}); using fixed windows.")
        segments = _fallback_segments(samples, sample_rate)
    if not segments:
        segments = [(0.0, samples.size / sample_rate, samples)]
    _log("info", f"VAD found {len(segments)} speech regions")

    _log("info", "Loading Whisper Base (offline, sherpa-onnx) …")
    recognizer = build_recognizer(whisper_dir, language=language, threads=threads)

    cues: List[Dict[str, Any]] = []
    total = len(segments)
    for i, (start, end, clip) in enumerate(segments):
        stream = recognizer.create_stream()
        stream.accept_waveform(16000, clip)
        recognizer.decode_stream(stream)
        text = (stream.result.text or "").strip()
        if text and end - start > 0.08:
            cues.append({"start_time": float(start), "end_time": float(end), "english_text": text})
        if progress:
            progress(int(100 * (i + 1) / max(1, total)))
        if (i + 1) % 10 == 0 or i + 1 == total:
            _log("info", f"Transcribed {i + 1}/{total} regions …")

    if not cues:
        raise TranscriptionError(
            "No speech was recognized. Check the audio track and source language."
        )
    merged = merge_short_segments(cues)
    if len(merged) < len(cues):
        _log("info", f"Merged short fragments: {len(cues)} → {len(merged)} cues")
    return merged


def transcribe_video(
    video_path: str,
    whisper_dir: str | Path,
    vad_model: str | Path,
    *,
    language: str = "auto",
    threads: int = 2,
    work_dir: Optional[str] = None,
    log: Optional[LogFn] = None,
    progress: Optional[ProgressFn] = None,
) -> List[Dict[str, Any]]:
    wav = os.path.join(work_dir or tempfile.gettempdir(), f"pds_asr_{os.getpid()}.wav")
    extract_audio_16k(video_path, wav)
    try:
        return transcribe_audio(
            wav, whisper_dir, vad_model, language=language, threads=threads, log=log, progress=progress
        )
    finally:
        try:
            os.remove(wav)
        except OSError:
            pass

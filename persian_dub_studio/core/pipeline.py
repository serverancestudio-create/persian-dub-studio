"""Deterministic, fully-offline dubbing pipeline with stage checkpoints.

Stages: Transcribe → Translate → Synthesize → Render.
No network access is performed at any point.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from persian_dub_studio.core.checkpoint import CheckpointManager, PipelineStage
from persian_dub_studio.core.config import Settings
from persian_dub_studio.core.exceptions import (
    CancelledError,
    ModelMissingError,
    SourceError,
    SynthesisError,
    TranslationError,
)
from persian_dub_studio.core.models import (
    missing_models,
    require_model,
    voice_model_key,
)
from persian_dub_studio.core.render import default_output_path, probe_media, render_dubbed_video
from persian_dub_studio.core.srt import (
    compare_structures,
    merge_short_segments,
    parse_srt_file,
    write_srt_file,
)
from persian_dub_studio.core.sync import build_speech_track, plan_timeline
from persian_dub_studio.core.transcribe import transcribe_video
from persian_dub_studio.core.translate import NllbTranslator, source_code, translate_segments
from persian_dub_studio.core.tts import synthesize_segments
from persian_dub_studio.core.audio import write_wav
from persian_dub_studio.utils.device import resolve_threads
from persian_dub_studio.utils.ffmpeg_tools import find_ffmpeg

LogFn = Callable[[str, str], None]
ProgressFn = Callable[[int, str], None]
StageFn = Callable[[int, str], None]


def _noop_log(level: str, msg: str) -> None:
    pass


def _noop_progress(value: int, status: str = "") -> None:
    pass


def _noop_stage(index: int, label: str) -> None:
    pass


@dataclass
class DubbingResult:
    output_video: str
    persian_srt: str
    english_srt: str
    cues: int
    duration: float
    timeline_summary: str
    timeline_warnings: List[str]


class DubbingPipeline:
    """Runs the four offline stages and persists a checkpoint after each one."""

    def __init__(
        self,
        video_path: str,
        settings: Settings,
        *,
        srt_en: Optional[str] = None,
        srt_fa: Optional[str] = None,
        output_dir: Optional[str] = None,
        resume: bool = True,
        log: LogFn = _noop_log,
        progress: ProgressFn = _noop_progress,
        stage: StageFn = _noop_stage,
    ) -> None:
        self.video_path = os.path.abspath(video_path)
        self.settings = settings.normalized()
        self.srt_en = os.path.abspath(srt_en) if srt_en else None
        self.srt_fa = os.path.abspath(srt_fa) if srt_fa else None
        self.output_dir = os.path.abspath(output_dir) if output_dir else (self.settings.output_dir or None)
        self.resume = resume
        self._log = log
        self._progress = progress
        self._stage = stage
        self._cancelled = False
        self.threads = resolve_threads(self.settings.threads)
        self.checkpoint = CheckpointManager(self.video_path, self.output_dir)
        self._fa_srt_final = ""
        self._en_srt_final = ""

    # ── control ────────────────────────────────────────────────────────
    def cancel(self) -> None:
        self._cancelled = True

    def _check_cancel(self) -> None:
        if self._cancelled:
            raise CancelledError("Dubbing cancelled by user.")

    def _emit(self, percent: int, status: str) -> None:
        self._progress(max(0, min(100, int(percent))), status)

    def preflight(self) -> List[str]:
        """Return blocking problems (empty list = ready)."""
        problems: List[str] = []
        if not os.path.isfile(self.video_path):
            problems.append(f"Video file not found: {self.video_path}")
        if not find_ffmpeg():
            problems.append("ffmpeg not found (needed for audio extraction and rendering)")
        if self.srt_fa is None:
            missing = missing_models(self.settings.model_paths, self.settings.voice)
            for key in missing:
                problems.append(f"Offline model missing: {key} — run scripts/fetch_models.py")
        return problems

    # ── main entry ─────────────────────────────────────────────────────
    def run(self) -> DubbingResult:
        problems = self.preflight()
        if problems:
            raise ModelMissingError(
                "The offline pipeline is not ready:\n- " + "\n- ".join(problems),
                hint="Run: python scripts/fetch_models.py --from-laptop  (copies the local NLLB model + downloads Whisper/Piper once)",
            )

        self._log("info", f"Processing: {Path(self.video_path).name}")
        info = probe_media(self.video_path)
        if info.duration <= 0:
            raise SourceError("Could not determine video duration.")
        if not info.has_audio and self.srt_fa is None and self.srt_en is None:
            raise SourceError("The video has no audio track and no subtitle was supplied.")
        self._log(
            "info",
            f"Media: {info.width}x{info.height} @ {info.fps:.2f}fps, {info.duration:.1f}s, audio={'yes' if info.has_audio else 'no'}",
        )

        en_segments = self._stage_transcribe(info)
        fa_segments = self._stage_translate(en_segments)
        speech_wav, plan_summary, plan_warnings = self._stage_synthesize(fa_segments, info)
        output = self._stage_render(speech_wav, fa_segments)
        self._emit(100, "Done")
        return DubbingResult(
            output_video=output,
            persian_srt=self._fa_srt_final,
            english_srt=self._en_srt_final,
            cues=len(fa_segments),
            duration=info.duration,
            timeline_summary=plan_summary,
            timeline_warnings=plan_warnings,
        )

    # ── Stage 1 ────────────────────────────────────────────────────────
    def _stage_transcribe(self, info) -> List[Dict[str, Any]]:
        self._check_cancel()
        self._stage(1, "Transcribe")
        self._emit(4, "Preparing speech recognition …")

        if self.srt_en:
            self._log("info", f"Using supplied English SRT: {Path(self.srt_en).name}")
            segments = parse_srt_file(self.srt_en, text_key="english_text")
            if not segments:
                raise SourceError("The supplied English SRT contains no valid cues.")
            target = self.checkpoint.english_srt()
            target.parent.mkdir(parents=True, exist_ok=True)
            write_srt_file(str(target), segments, "english_text")
            self._en_srt_final = str(target)
            self.checkpoint.save_transcribe(str(target), len(segments), self.settings.source_language, self.settings.voice)
            return segments

        state = self.checkpoint.state
        if self.resume and state and self.checkpoint.has_valid_file(state.en_srt_path):
            segments = parse_srt_file(state.en_srt_path, text_key="english_text")
            if segments:
                self._log("success", f"Resuming: reusing {len(segments)} transcribed cues.")
                self._en_srt_final = state.en_srt_path
                return segments

        self.checkpoint.reset(self.settings.source_language, self.settings.voice)
        whisper_dir = require_model("whisper", self.settings.model_paths)
        vad_model = require_model("vad", self.settings.model_paths)
        self._log("info", "Running offline Whisper Base + Silero VAD …")
        work_dir = str(self.checkpoint.dir)
        Path(work_dir).mkdir(parents=True, exist_ok=True)
        segments = transcribe_video(
            self.video_path,
            whisper_dir,
            vad_model,
            language=self.settings.source_language,
            threads=self.threads,
            work_dir=work_dir,
            log=self._log,
            progress=lambda p: self._emit(4 + int(20 * p / 100), "Transcribing speech …"),
        )
        self._check_cancel()
        self._log("success", f"Transcription complete: {len(segments)} cues")
        srt_path = self.checkpoint.english_srt()
        write_srt_file(str(srt_path), segments, "english_text")
        self._en_srt_final = str(srt_path)
        self.checkpoint.save_transcribe(str(srt_path), len(segments), self.settings.source_language, self.settings.voice)
        return segments

    # ── Stage 2 ────────────────────────────────────────────────────────
    def _stage_translate(self, en_segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        self._check_cancel()
        self._stage(2, "Translate")
        self._emit(26, "Translating with offline NLLB-200 …")

        if self.srt_fa:
            self._log("info", f"Using supplied Persian SRT: {Path(self.srt_fa).name}")
            fa_segments = parse_srt_file(self.srt_fa, text_key="persian_text")
            diffs = compare_structures(en_segments, fa_segments)
            if diffs:
                raise SourceError(
                    "The Persian SRT structure does not match the English cues: " + "; ".join(diffs[:5]),
                    hint="Keep the same cue count and timestamps as the original subtitle.",
                )
            merged = [dict(e, persian_text=f.get("persian_text", "")) for e, f in zip(en_segments, fa_segments)]
            srt_path = self.checkpoint.persian_srt()
            write_srt_file(str(srt_path), merged, "persian_text")
            self._fa_srt_final = str(srt_path)
            self.checkpoint.save_translate(str(srt_path), len(merged), self.settings.source_language, self.settings.voice)
            return merged

        state = self.checkpoint.state
        if self.resume and state and self.checkpoint.has_valid_file(state.fa_srt_path):
            fa_segments = parse_srt_file(state.fa_srt_path, text_key="persian_text")
            if len(fa_segments) == len(en_segments):
                self._log("success", f"Resuming: reusing {len(fa_segments)} translated cues.")
                merged = [dict(e, persian_text=f.get("persian_text", "")) for e, f in zip(en_segments, fa_segments)]
                self._fa_srt_final = state.fa_srt_path
                return merged

        nllb_dir = require_model("nllb", self.settings.model_paths)
        translator = NllbTranslator(
            nllb_dir,
            src_lang=source_code(self.settings.source_language),
            threads=self.threads,
            beam_size=self.settings.beam_size,
            overrides=self.settings.model_paths,
        )
        self._log("info", "Loading NLLB-200 distilled 600M (int8, CTranslate2) …")
        translated = translate_segments(
            en_segments,
            translator,
            log=self._log,
            progress=lambda p: self._emit(26 + int(18 * p / 100), "Translating to Persian …"),
        )
        self._check_cancel()
        if len(translated) != len(en_segments):
            raise TranslationError("Translation changed the cue count; aborting to protect timing.")
        srt_path = self.checkpoint.persian_srt()
        write_srt_file(str(srt_path), translated, "persian_text")
        self._fa_srt_final = str(srt_path)
        self.checkpoint.save_translate(str(srt_path), len(translated), self.settings.source_language, self.settings.voice)
        return translated

    # ── Stage 3 ────────────────────────────────────────────────────────
    def _stage_synthesize(self, fa_segments: List[Dict[str, Any]], info):
        self._check_cancel()
        self._stage(3, "Voice Synthesis")
        self._emit(46, "Synthesizing Persian speech (Piper, offline) …")

        clips, sr = synthesize_segments(
            fa_segments,
            self.settings.voice,
            threads=self.threads,
            overrides=self.settings.model_paths,
            log=self._log,
            progress=lambda p: self._emit(46 + int(24 * p / 100), "Synthesizing Persian voice …"),
            check_cancel=self._check_cancel,
        )
        self._check_cancel()
        durations = [c.size / float(sr) for c in clips]
        plan = plan_timeline(
            fa_segments,
            durations,
            info.duration,
            speed_min=self.settings.speed_min,
            speed_max=self.settings.speed_max,
        )
        for warning in plan.warnings[:8]:
            self._log("warning", f"Timing: {warning}")
        summary = " | ".join(f"{mode}: {count}" for mode, count in plan.counts().items())
        self._log("info", f"Timing plan → {summary}")

        if not any(c.size for c in clips):
            raise SynthesisError("No Persian audio could be synthesized.")

        track = build_speech_track(clips, plan, sr)
        wav_path = self.checkpoint.speech_wav()
        wav_path.parent.mkdir(parents=True, exist_ok=True)
        write_wav(str(wav_path), track, sr)
        self.checkpoint.save_synthesize(str(wav_path), self.settings.voice)
        self._log("success", f"Speech track ready ({plan.total_duration:.1f}s, {sr} Hz)")
        return str(wav_path), summary, plan.warnings

    # ── Stage 4 ────────────────────────────────────────────────────────
    def _stage_render(self, speech_wav: str, fa_segments: List[Dict[str, Any]]) -> str:
        self._check_cancel()
        self._stage(4, "Render")
        self._emit(76, "Compositing the final video (ffmpeg) …")

        output = default_output_path(self.video_path, self.output_dir)
        info = probe_media(self.video_path)
        burn = None
        if self.settings.burn_subtitles and self._fa_srt_final:
            burn = str(Path(self._fa_srt_final).resolve())
        out = render_dubbed_video(
            self.video_path,
            speech_wav,
            output,
            keep_original_audio=self.settings.keep_original_audio,
            original_volume=self.settings.original_volume,
            has_original_audio=info.has_audio,
            burn_subtitles=burn,
            threads=self.threads,
            log=self._log,
            progress=lambda p, s: self._emit(76 + int(20 * p / 100), s),
            check_cancel=self._check_cancel,
        )
        self.checkpoint.save_render(
            out,
            {
                "cues": len(fa_segments),
                "voice": self.settings.voice,
                "keep_original_audio": self.settings.keep_original_audio,
                "burn_subtitles": bool(burn),
            },
        )
        self._log("success", f"Dubbed video ready → {out}")
        return out


def cue_fingerprint(segments: List[Dict[str, Any]]) -> str:
    payload = "|".join(
        f"{s.get('start_time')}-{s.get('end_time')}-{s.get('persian_text', '')}" for s in segments
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]

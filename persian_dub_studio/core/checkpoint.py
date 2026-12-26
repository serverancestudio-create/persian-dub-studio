"""Stage checkpoints: stop, edit subtitles, resume without re-running earlier work."""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


class PipelineStage:
    NONE = "none"
    TRANSCRIBE = "transcribe"
    TRANSLATE = "translate"
    SYNTHESIZE = "synthesize"
    RENDER = "render"
    DONE = "done"


STAGE_ORDER = [
    PipelineStage.TRANSCRIBE,
    PipelineStage.TRANSLATE,
    PipelineStage.SYNTHESIZE,
    PipelineStage.RENDER,
    PipelineStage.DONE,
]


@dataclass
class CheckpointState:
    video_path: str
    stage: str = PipelineStage.NONE
    language: str = "auto"
    voice: str = "amir"
    en_srt_path: str = ""
    fa_srt_path: str = ""
    speech_wav_path: str = ""
    output_path: str = ""
    cue_count: int = 0
    render_meta: Dict[str, object] = field(default_factory=dict)


class CheckpointManager:
    """Small JSON state machine next to the output file."""

    def __init__(self, video_path: str, output_dir: Optional[str] = None) -> None:
        self.video_path = str(Path(video_path).resolve())
        base = Path(output_dir) if output_dir else Path(self.video_path).parent
        self.dir = base / f".pds_checkpoint_{Path(self.video_path).stem}"
        self.state_file = self.dir / "state.json"
        self.state: Optional[CheckpointState] = None
        self.load()

    # ── persistence ────────────────────────────────────────────────────
    def load(self) -> Optional[CheckpointState]:
        if not self.state_file.is_file():
            return None
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            state = CheckpointState(**data)
            if state.video_path == self.video_path:
                self.state = state
                return state
        except Exception:
            pass
        return None

    def save(self) -> Path:
        if self.state is None:
            raise RuntimeError("CheckpointManager has no state to save")
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self.state), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.state_file)
        return self.state_file

    def _ensure_state(self, language: str, voice: str) -> CheckpointState:
        if self.state is None:
            self.state = CheckpointState(video_path=self.video_path)
        self.state.language = language
        self.state.voice = voice
        return self.state

    # ── stage helpers ──────────────────────────────────────────────────
    def english_srt(self) -> Path:
        return self.dir / "english.srt"

    def persian_srt(self) -> Path:
        return self.dir / "persian.srt"

    def speech_wav(self) -> Path:
        return self.dir / "speech.wav"

    def reset(self, language: str = "auto", voice: str = "amir") -> None:
        if self.dir.is_dir():
            shutil.rmtree(self.dir, ignore_errors=True)
        self.state = None
        self._ensure_state(language, voice)
        self.save()

    def save_transcribe(self, en_srt: str, cue_count: int, language: str, voice: str) -> None:
        state = self._ensure_state(language, voice)
        state.en_srt_path = str(en_srt)
        state.cue_count = cue_count
        state.stage = PipelineStage.TRANSCRIBE
        self.save()

    def save_translate(self, fa_srt: str, cue_count: int, language: str, voice: str) -> None:
        state = self._ensure_state(language, voice)
        state.fa_srt_path = str(fa_srt)
        state.cue_count = cue_count
        state.stage = PipelineStage.TRANSLATE
        self.save()

    def save_synthesize(self, wav_path: str, voice: str) -> None:
        assert self.state is not None
        self.state.speech_wav_path = str(wav_path)
        self.state.voice = voice
        self.state.stage = PipelineStage.SYNTHESIZE
        self.save()

    def save_render(self, output_path: str, meta: Optional[Dict[str, object]] = None) -> None:
        assert self.state is not None
        self.state.output_path = str(output_path)
        self.state.render_meta = meta or {}
        self.state.stage = PipelineStage.RENDER
        self.save()
        self.state.stage = PipelineStage.DONE
        self.save()

    def can_resume_from(self, stage: str) -> bool:
        if not self.state or self.state.stage == PipelineStage.NONE:
            return False
        try:
            return STAGE_ORDER.index(self.state.stage) >= STAGE_ORDER.index(stage)
        except ValueError:
            return False

    def has_valid_file(self, path: str) -> bool:
        try:
            p = Path(path)
            return p.is_file() and p.stat().st_size > 0
        except OSError:
            return False

    def summary(self) -> str:
        if not self.state:
            return "no checkpoint"
        s = self.state
        return (
            f"stage={s.stage} cues={s.cue_count} "
            f"en_srt={'yes' if s.en_srt_path else 'no'} "
            f"fa_srt={'yes' if s.fa_srt_path else 'no'} "
            f"speech={'yes' if s.speech_wav_path else 'no'} "
            f"output={'yes' if s.output_path else 'no'}"
        )

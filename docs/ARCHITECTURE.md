# Architecture

## Data flow

```
video ──► probe_media (ffprobe) ──► extract_audio_16k (ffmpeg)
      ──► detect_speech (Silero VAD, sherpa-onnx)
      ──► transcribe_audio (Whisper Base, sherpa-onnx)  ──► english.srt
      ──► NllbTranslator (CTranslate2 int8, SentencePiece) ──► persian.srt
      ──► PiperVoice.synthesize (VITS fa_IR) ──► plan_timeline ──► speech.wav
      ──► render_dubbed_video (ffmpeg) ──► *_persian_dub.mp4
```

## Module map (desktop)

| Module | Responsibility |
|---|---|
| `core/config.py` | `Settings` dataclass, JSON persistence, voice catalog |
| `core/models.py` | Offline model registry: discovery order, required files, status |
| `core/transcribe.py` | VAD segmentation + Whisper Base decoding → cue list |
| `core/translate.py` | NLLB-200 CTranslate2 translator; keeps line count identical |
| `core/tts.py` | Piper Persian synthesis, Persian text normalisation, sentence splitting |
| `core/sync.py` | Deterministic timeline planner + track mixer (pure functions) |
| `core/render.py` | ffprobe metadata + ffmpeg mux / optional subtitle burn |
| `core/checkpoint.py` | Stage state machine persisted in `.pds_checkpoint_<stem>/state.json` |
| `core/pipeline.py` | Orchestrates 4 stages with callbacks (log/progress/stage) |
| `ui/` | PySide6 interface: responsive grid, painted stepper, drop zone, log console |
| `cli.py` | `pds` command line: run, models, doctor, translate, status |

## Invariants

1. **Cue count is sacred.** Translation never merges, splits, reorders or drops cues; any mismatch aborts before synthesis.
2. **No cue overlap.** `plan_timeline` never places speech past the next cue start; excess audio is clamped then soft-faded.
3. **Intelligibility window.** Speech tempo stays inside `[speed_min, speed_max]` (default 0.90–1.12×).
4. **Resumability.** Each stage writes its artifact before advancing the checkpoint.
5. **Zero network.** Nothing under `persian_dub_studio/` imports network libraries.

## Responsive UI

- `MainWindow._apply_responsive` switches between a two-column grid (≥ 1080 px) and a stacked layout (< 1080 px).
- `FlowLayout` wraps button/chip rows using available width (RTL aware).
- `Stepper`, `BrandMark`, `DropIcon` are vector-painted in `paintEvent`, so they stay crisp at any DPI/scale.
- All content lives inside a `QScrollArea`, so nothing is clipped on small laptop screens.

## Android

Same stage order: `Asr.kt` (VAD + Whisper) → `Nllb.kt` (NLLB ONNX, greedy decode) → Piper TTS inside `Dubber.kt` → `Sync.kt` timeline planner → Media3 `Transformer` render. UI is Jetpack Compose with `BoxWithConstraints` (wide ≥ 760 dp: two panes; otherwise stacked).

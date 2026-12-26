# Changelog

## 4.0.0 — Offline Edition

- Replaced online services (Gemini / Google Translate / edge-tts) with fully local engines:
  - translation: **NLLB-200 distilled 600M int8** via CTranslate2 + SentencePiece
  - speech recognition: **Whisper Base** + Silero VAD via sherpa-onnx
  - speech synthesis: **Piper Persian** voices (Amir / Ganji) via sherpa-onnx
- New responsive, RTL-first PySide6 interface (painted stepper, drop zone, model health card, live log).
- Unified pipeline shared by Linux, Windows and Android editions.
- Android app rewritten around local models (no INTERNET permission, Jetpack Compose UI).
- Deterministic timeline planner with intelligibility clamps (unit-tested).
- Added `pds doctor`, `pds models`, `pds translate` and model fetch script.
- 26 unit tests, GitHub Actions CI and release workflows for all three targets.

## 3.3.3

- Online pipeline (Gemini/Google translation, edge-tts) with checkpoint resume.

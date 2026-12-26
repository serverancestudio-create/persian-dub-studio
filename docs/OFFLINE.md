# Why fully offline?

- **Privacy:** video, audio and subtitles never leave the machine.
- **Reliability:** works on flights, field laptops, air-gapped labs and slow networks.
- **Cost:** zero API fees, unlimited runs.
- **Reproducibility:** pinned model files mean identical output every time.

## Verification

```bash
grep -rEn 'requests|urllib|http://|https://|socket' persian_dub_studio/ || echo "no network code"
```

Only `scripts/fetch_models.py` and documentation links contain URLs.

## What runs locally

| Task | Runtime | Model |
|---|---|---|
| Speech detection | sherpa-onnx | Silero VAD |
| Speech-to-text | sherpa-onnx | Whisper Base |
| EN→FA translation | CTranslate2 (desktop) / ONNX Runtime (Android) | NLLB-200 distilled 600M int8 |
| Persian speech | sherpa-onnx | Piper VITS `fa_IR` (Amir / Ganji) |
| Mux / encode | ffmpeg (desktop) / Media3 Transformer (Android) | — |

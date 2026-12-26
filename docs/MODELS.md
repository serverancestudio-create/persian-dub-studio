# Offline models

All models live in one folder (default `~/.cache/persian-dub-studio/models/`, or `./models/`, or `$PDS_MODELS_DIR`).

| Key | Folder / file | Size | Source |
|---|---|---|---|
| `nllb` | `nllb-200-distilled-600M-ct2-int8/` (`model.bin`, `sentencepiece.bpe.model`, `config.json`, …) | ~600 MB | `JustFrederik/nllb-200-distilled-600M-ct2-int8` (Hugging Face) |
| `whisper` | `sherpa-onnx-whisper-base/` (`*encoder*.onnx`, `*decoder*.onnx`, `tokens.txt`) | ~200 MB | k2-fsa sherpa-onnx ASR release |
| `vad` | `silero_vad.onnx` | 0.6 MB | k2-fsa sherpa-onnx ASR release |
| `voice_amir` | `vits-piper-fa_IR-amir-medium/` | ~65 MB | k2-fsa sherpa-onnx TTS release |
| `voice_ganji` | `vits-piper-fa_IR-ganji-medium/` | ~65 MB | k2-fsa sherpa-onnx TTS release |

## Discovery order

1. `$PDS_MODELS_DIR`
2. `<app>/models/` and `<cwd>/models/`
3. `~/.cache/persian-dub-studio/models/`
4. Known local archive paths (e.g. the developer laptop's `AI_MODELS_Organized/05_Translation_NLLB/`)

## Preparing models

```bash
python scripts/fetch_models.py --from-laptop   # symlink/copy the local NLLB model
python scripts/fetch_models.py --download      # Whisper Base, Silero VAD, Piper voices, NLLB fallback
python scripts/fetch_models.py --all --copy    # full self-contained copy
```

The application itself never downloads models.

## Android

Copy the same folders into `Android/data/ir.persian.dubstudio/files/models/` and add the ONNX export of NLLB:

```
models/nllb-200-distilled-600M-onnx/
  encoder_model_quantized.onnx
  decoder_model_quantized.onnx
  tokenizer.json
```

(From `Xenova/nllb-200-distilled-600M` on Hugging Face; the tokenizer is identical to the desktop files.)

## Licenses

- NLLB-200: CC-BY-NC 4.0 (Meta) — research / non-commercial use.
- Whisper: MIT (OpenAI).
- Piper voices: MIT / CC-BY (see upstream model cards).
- Silero VAD: MIT.
- sherpa-onnx: Apache-2.0.

# Persian Dub Studio — Android (offline)

Jetpack Compose UI + sherpa-onnx (Whisper Base ASR, Piper Persian TTS, Silero VAD)
+ ONNX Runtime (NLLB-200 distilled 600M translation) + Media3 Transformer muxing.

**No INTERNET permission.** Models are copied once to:

```
Android/data/ir.persian.dubstudio/files/models/
├── sherpa-onnx-whisper-base/
├── vits-piper-fa_IR-amir-medium/
├── vits-piper-fa_IR-ganji-medium/
├── silero_vad.onnx
└── nllb-200-distilled-600M-onnx/
    ├── encoder_model_quantized.onnx
    ├── decoder_model_quantized.onnx
    └── tokenizer.json
```

## Build

```bash
cd android
mkdir -p app/libs
# download the latest sherpa-onnx AAR from k2-fsa/sherpa-onnx releases into app/libs/
gradle :app:assembleDebug
```

The `Build Android APK` GitHub Action performs these steps automatically and uploads `app-debug.apk`.

## UI

Adaptive: two panes on tablets (`>= 760dp`), stacked cards on phones, RTL Persian,
same visual language as the desktop edition (midnight navy + gold/teal accents).

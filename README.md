<div align="center">

# 🎙️ Persian Dub Studio — Offline Edition

**دوبلهٔ خودکار ویدیو: انگلیسی → فارسی، ۱۰۰٪ آفلاین و روی دستگاه خودتان**

[![Version](https://img.shields.io/badge/version-4.0.0-e3b65a.svg)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-26%20passed-3ddc97.svg)](tests/)
[![Offline](https://img.shields.io/badge/network-0%20requests-3ddc97.svg)](#)

</div>

![Main window](docs/screenshots/desktop-main.png)

---

## ✨ چرا این پروژه؟

| | |
|---|---|
| 🔒 **۱۰۰٪ آفلاین** | هیچ درخواست شبکه‌ای، هیچ کلید API، هیچ ارسال داده به سرور. مناسب محتوای حساس و اینترنت ضعیف. |
| 🧠 **مدل‌های واقعی روی دستگاه** | Whisper Base (sherpa-onnx) + **NLLB-200 distilled 600M int8** (CTranslate2) + صداهای فارسی **Piper** (VITS) + ffmpeg. |
| 🖥️ **سه پلتفرم** | دسکتاپ **لینوکس** و **ویندوز** (PySide6) + **اندروید** (Kotlin/Compose) با یک خط تولید مشترک. |
| 📐 **رابط کاربری حرفه‌ای و واکنش‌گرا** | چیدمان RTL فارسی، استپر چهارمرحله‌ای، کارت‌های شیشه‌ای، تایپوگرافی تمیز؛ بدون خراب شدن ظاهر یا منطق در هر اندازهٔ نمایشگر (از نت‌بوک ۱۳ اینچ تا ۴K). |
| ⏱️ **همگام‌سازی دقیق** | محدودهٔ سرعت گفتار (قابل تنظیم)، برش نرم در پایان اسلات، بدون هم‌پوشانی بخش‌ها؛ برنامه‌ریز تایم‌لاین کاملاً قطعی و تست‌شده. |
| 💾 **چک‌پوینت مرحله‌ای** | توقف، ویرایش زیرنویس فارسی و ادامه از همان مرحله بدون اجرای مجدد مراحل قبلی. |
| 🧩 **قابل حمل** | همهٔ مدل‌ها در یک پوشه؛ مسیرها خودکار پیدا می‌شوند (`./models`، کش، یا متغیر `PDS_MODELS_DIR`). |

---

## 📸 نماها

| اجرای پردازش | پایان کار | چیدمان فشرده (لپ‌تاپ کوچک) | تنظیمات |
|---|---|---|---|
| ![](docs/screenshots/desktop-running.png) | ![](docs/screenshots/desktop-done.png) | ![](docs/screenshots/desktop-compact.png) | ![](docs/screenshots/desktop-settings.png) |

---

## 🏗️ معماری

```
                 ┌─────────────────────── Offline, on-device ───────────────────────┐
Video ─► ffmpeg ─► Silero VAD ─► Whisper Base ─► NLLB-200 600M int8 ─► Piper Persian ─► Mixer ─► MP4
        16kHz       (speech)     (ASR, EN text)   (EN→FA translation)  (FA speech)     (ffmpeg)
                             │                                                  │
                             └────── checkpoint after every stage (.pds_checkpoint_*) ──────┘
```

| Stage | Engine | Output |
|---|---|---|
| 1 · Transcribe | Silero VAD + Whisper Base (sherpa-onnx) | `english.srt` |
| 2 · Translate | NLLB-200 distilled 600M, CTranslate2 int8 | `persian.srt` |
| 3 · Synthesize | Piper Persian (Amir / Ganji) via sherpa-onnx + deterministic timeline | `speech.wav` |
| 4 · Render | ffmpeg (`-c:v copy`, AAC 192k) | `movie_persian_dub.mp4` |

Desktop shares the exact model files with Android: Whisper Base, Silero VAD, Piper `fa_IR` voices, and NLLB-200 (CTranslate2 int8 on desktop, ONNX quantized on Android).

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/MODELS.md](docs/MODELS.md) · [docs/OFFLINE.md](docs/OFFLINE.md)

---

## 🚀 شروع سریع (دسکتاپ: لینوکس / ویندوز)

```bash
git clone <this-repo> persian-dub-studio-offline
cd persian-dub-studio-offline

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"

# ffmpeg را نصب کنید (apt install ffmpeg / winget install Gyan.FFmpeg)

# مدل‌ها را یک‌بار آماده کنید (کپی از آرشیو محلی یا دانلود رسمی):
python scripts/fetch_models.py --from-laptop    # استفاده از مدل NLLB موجود روی همین سیستم
python scripts/fetch_models.py --download       # دریافت Whisper Base، Silero VAD و صداهای Piper

python run.py                                   # رابط گرافیکی
```

### CLI

```bash
pds doctor                                  # وضعیت ffmpeg و مدل‌های آفلاین
pds models                                  # فهرست مدل‌ها
pds translate "Welcome back to the show."   # تست ترجمهٔ آفلاین NLLB
pds run movie.mp4                           # دوبلهٔ کامل
pds run movie.mp4 --voice ganji --keep-original --burn-subs
pds run movie.mp4 --en-srt english.srt      # رد کردن Whisper
pds run movie.mp4 --fa-srt persian.srt      # دوبلهٔ مستقیم از زیرنویس فارسی
pds status movie.mp4 && pds clear-checkpoint movie.mp4
```

---

## 📱 نسخهٔ اندروید

```bash
cd android
# فایل sherpa-onnx.aar را در app/libs/ بگذارید (workflow گیت‌هاب این کار را خودکار می‌کند)
gradle :app:assembleDebug
```

The Android app has **no INTERNET permission**. Copy the model folders once to
`Android/data/ir.persian.dubstudio/files/models/` — see [android/README.md](android/README.md).

---

## 🧪 تست‌ها

```bash
pytest -q          # 26 unit tests: SRT, timeline planner, checkpoint, models, config, pipeline
```

---

## 📦 ساخت نسخه‌های قابل توزیع

| Target | Command | CI workflow |
|---|---|---|
| Linux | `packaging/build_linux.sh` | `.github/workflows/build-linux.yml` |
| Windows | `packaging/build_windows.ps1` | `.github/workflows/build-windows.yml` |
| Android | `gradle :app:assembleDebug` | `.github/workflows/build-android.yml` |

---

## 🔐 حریم خصوصی و آفلاین‌بودن

- هیچ کد مسیری شبکه‌ای در خط تولید وجود ندارد (بدون `requests`/`urllib` در `persian_dub_studio/`).
- مدل‌ها فقط از دیسک محلی خوانده می‌شوند.
- فقط اسکریپت اختیاری `scripts/fetch_models.py` (یک‌بار برای آماده‌سازی مدل‌ها) از شبکه استفاده می‌کند.

## 📄 لایسنس

MIT — [LICENSE](LICENSE). مدل‌های شخص ثالث تابع لایسنس خود هستند ([docs/MODELS.md](docs/MODELS.md)).

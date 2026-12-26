"""Render documentation screenshots headlessly (QT_QPA_PLATFORM=offscreen)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from persian_dub_studio.ui.app import create_app  # noqa: E402
from persian_dub_studio.ui.main_window import MainWindow  # noqa: E402
from persian_dub_studio.ui.settings_dialog import SettingsDialog  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def _demo_fill(w: MainWindow) -> None:
    w.drop_zone.title.setText("the_last_letter_1080p.mp4")
    w.drop_zone.subtitle.setText("۰۴:۳۲ · ۱۹۲۰×۱۰۸۰ · ۲۴۸ مگابایت — برای تغییر ویدیو کلیک کنید")
    w.stat_duration.set_value("۰۴:۳۲")
    w.stat_resolution.set_value("۱۹۲۰×۱۰۸۰")
    w.stat_cues.set_value("۳۸")
    w.pick_video_btn.setText("تغییر ویدیو")
    w.srt_chip_en.setText("EN: the_last_letter.en.srt  ✕")
    w.srt_chip_en.setVisible(True)
    for level, msg in [
        ("info", "ویدیو بارگذاری شد: the_last_letter_1080p.mp4 (۰۴:۳۲)"),
        ("info", "استخراج صدا با ffmpeg و تشخیص گفتار با Silero VAD …"),
        ("success", "۳۸ بخش گفتاری شناسایی شد — Whisper Base آفلاین"),
        ("info", "بارگذاری NLLB-200 distilled 600M (int8) روی CPU"),
        ("success", "ترجمهٔ ۳۸ بخش در ۴۲٫۶ ثانیه انجام شد"),
        ("info", "تولید صدای فارسی با Piper — صدای امیر (۲۲۰۵۰ هرتز)"),
        ("info", "همگام‌سازی: fit: ۳۱ | clamped: ۵ | trimmed: ۲"),
    ]:
        w._log(level, msg)


def main() -> int:
    app = create_app(["pds"])

    w = MainWindow()
    w.resize(1360, 880)
    w.show()
    app.processEvents()
    _demo_fill(w)
    app.processEvents()
    w.grab().save(str(OUT / "desktop-main.png"))

    # running state
    w.stepper.set_stage(2)
    w.progress_bar.setValue(64)
    w.percent_label.setText("۶۴٪")
    w.status_label.setText("تولید صدای فارسی برای بخش ۲۴ از ۳۸ …")
    w._set_running(True)
    app.processEvents()
    w.grab().save(str(OUT / "desktop-running.png"))

    # finished state
    w._set_running(False)
    w.stepper.set_done()
    w.progress_bar.setValue(100)
    w.percent_label.setText("۱۰۰٪")
    w.status_label.setText("دوبله با موفقیت کامل شد")
    w.result_summary.setText(
        "خروجی: ~/Videos/the_last_letter_1080p_persian_dub.mp4\n"
        "تعداد بخش‌ها: ۳۸ · مدت: ۰۴:۳۲ · همگام‌سازی: fit: ۳۱ | clamped: ۵ | trimmed: ۲"
    )
    w.result_card.setVisible(True)
    app.processEvents()
    w.grab().save(str(OUT / "desktop-done.png"))

    # compact layout (13-inch laptop)
    w.resize(980, 760)
    app.processEvents()
    w.grab().save(str(OUT / "desktop-compact.png"))

    dialog = SettingsDialog(w.settings, w)
    dialog.show()
    app.processEvents()
    dialog.grab().save(str(OUT / "desktop-settings.png"))
    dialog.close()
    print("screenshots written:", sorted(p.name for p in OUT.glob("*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

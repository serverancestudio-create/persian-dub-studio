"""Main window: responsive, RTL, professional dark UI for offline dubbing."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QDateTime, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from persian_dub_studio import __edition__, __version__
from persian_dub_studio.core.checkpoint import CheckpointManager
from persian_dub_studio.core.config import SOURCE_LANGUAGES, VOICES, Settings, load_settings, save_settings
from persian_dub_studio.core.models import missing_models, model_status, voice_model_key
from persian_dub_studio.core.render import MediaInfo, probe_media
from persian_dub_studio.ui import styles
from persian_dub_studio.ui.settings_dialog import SettingsDialog
from persian_dub_studio.ui.widgets import (
    BrandMark,
    Card,
    DropZone,
    FlowLayout,
    LogConsole,
    ModelStatusRow,
    StatChip,
    Stepper,
    fa_digits,
)
from persian_dub_studio.ui.worker import PipelineWorker

BREAKPOINT = 1080


def _format_duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return fa_digits(f"{h}:{m:02d}:{s:02d}")
    return fa_digits(f"{m:02d}:{s:02d}")


def _format_size(path: str) -> str:
    try:
        mb = os.path.getsize(path) / (1024 * 1024)
    except OSError:
        return ""
    if mb >= 1024:
        return fa_digits(f"{mb / 1024:.1f} گیگابایت")
    return fa_digits(f"{mb:.1f} مگابایت")

class MainWindow(QMainWindow):
    """Persian Dub Studio main window (offline edition)."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"Persian Dub Studio {__version__} — {__edition__}")
        self.setMinimumSize(900, 620)
        self.resize(1280, 840)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.settings: Settings = load_settings()
        if self.settings.threads == 0:
            self.settings.threads = 0
        self.video_path: Optional[str] = None
        self.srt_en: Optional[str] = None
        self.srt_fa: Optional[str] = None
        self.media_info: Optional[MediaInfo] = None
        self.worker: Optional[PipelineWorker] = None
        self.result = None
        self._layout_mode = ""
        self._current_stage = 0

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        body_wrap = QWidget()
        body_wrap_layout = QVBoxLayout(body_wrap)
        body_wrap_layout.setContentsMargins(18, 16, 18, 16)
        body_wrap_layout.setSpacing(0)
        root.addWidget(body_wrap, 1)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body_wrap_layout.addWidget(self.scroll, 1)

        content = QWidget()
        self.scroll.setWidget(content)
        self.grid = QGridLayout(content)
        self.grid.setContentsMargins(2, 2, 2, 10)
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(16)

        self.main_col = self._build_main_column()
        self.sidebar = self._build_sidebar()

        root.addWidget(self._build_footer())

        self._refresh_models()
        self._apply_responsive(self.width())
        self._log("info", f"Persian Dub Studio {__version__} — حالت آفلاین آماده است")

    # ── header / footer ────────────────────────────────────────────────
    def _build_header(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("headerBar")
        bar.setMinimumHeight(78)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(22, 12, 22, 12)
        lay.setSpacing(14)

        lay.addWidget(BrandMark(48))
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title = QLabel("پرشین داب استودیو")
        title.setObjectName("brandTitle")
        sub = QLabel(f"دوبلهٔ خودکار انگلیسی → فارسی · نسخهٔ {__version__}")
        sub.setObjectName("brandSub")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        lay.addLayout(title_col)
        lay.addStretch(1)

        self.offline_pill = QLabel("● ۱۰۰٪ آفلاین")
        self.offline_pill.setObjectName("pillOffline")
        self.offline_pill.setToolTip("هیچ داده‌ای از دستگاه شما خارج نمی‌شود.")
        lay.addWidget(self.offline_pill)

        self.model_pill = QLabel("مدل‌ها: بررسی…")
        self.model_pill.setObjectName("pillGold")
        lay.addWidget(self.model_pill)

        self.settings_btn = QPushButton("تنظیمات")
        self.settings_btn.setObjectName("ghost")
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.clicked.connect(self._open_settings)
        lay.addWidget(self.settings_btn)
        return bar

    def _build_footer(self) -> QWidget:
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(24, 6, 24, 8)
        left = QLabel("موتور آفلاین: Whisper Base · NLLB-200 distilled · Piper Persian · ffmpeg")
        left.setObjectName("muted")
        right = QLabel("Persian Dub Studio — Offline Edition")
        right.setObjectName("muted")
        lay.addWidget(left)
        lay.addStretch(1)
        lay.addWidget(right)
        return wrap

    # ── main column ────────────────────────────────────────────────────
    def _build_main_column(self) -> QWidget:
        col = QWidget()
        lay = QVBoxLayout(col)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        # 1) input card
        input_card = Card()
        head = QHBoxLayout()
        head.setSpacing(8)
        section = QLabel("ورودی پروژه")
        section.setObjectName("sectionTitle")
        kicker = QLabel("STEP 01 · INPUT")
        kicker.setObjectName("kicker")
        head.addWidget(section)
        head.addStretch(1)
        head.addWidget(kicker)
        input_card.body().addLayout(head)

        self.drop_zone = DropZone()
        self.drop_zone.clicked.connect(self._pick_video)
        self.drop_zone.fileDropped.connect(self._on_video_dropped)
        input_card.body().addWidget(self.drop_zone)

        self.actions_holder = QWidget()
        self.actions_flow = FlowLayout(self.actions_holder, margin=0, h_spacing=8, v_spacing=8)
        self.pick_video_btn = QPushButton("انتخاب ویدیو")
        self.pick_video_btn.setObjectName("primary")
        self.pick_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pick_video_btn.clicked.connect(self._pick_video)
        self.pick_en_btn = QPushButton("＋ زیرنویس انگلیسی (اختیاری)")
        self.pick_fa_btn = QPushButton("＋ زیرنویس فارسی (اختیاری)")
        for b in (self.pick_video_btn, self.pick_en_btn, self.pick_fa_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pick_en_btn.clicked.connect(self._pick_en_srt)
        self.pick_fa_btn.clicked.connect(self._pick_fa_srt)
        self.actions_flow.addWidget(self.pick_video_btn)
        self.actions_flow.addWidget(self.pick_en_btn)
        self.actions_flow.addWidget(self.pick_fa_btn)
        input_card.body().addWidget(self.actions_holder)

        self.srt_chip_en = QLabel("")
        self.srt_chip_en.setObjectName("pillTeal")
        self.srt_chip_en.setVisible(False)
        self.srt_chip_fa = QLabel("")
        self.srt_chip_fa.setObjectName("pillGold")
        self.srt_chip_fa.setVisible(False)
        chips = QWidget()
        chips_flow = FlowLayout(chips, margin=0, h_spacing=8, v_spacing=4)
        chips_flow.addWidget(self.srt_chip_en)
        chips_flow.addWidget(self.srt_chip_fa)
        input_card.body().addWidget(chips)
        lay.addWidget(input_card)

        # 2) pipeline card
        pipe_card = Card()
        p_head = QHBoxLayout()
        p_title = QLabel("خط تولید دوبله")
        p_title.setObjectName("sectionTitle")
        p_kicker = QLabel("STEP 02 · PIPELINE")
        p_kicker.setObjectName("kicker")
        p_head.addWidget(p_title)
        p_head.addStretch(1)
        p_head.addWidget(p_kicker)
        pipe_card.body().addLayout(p_head)

        self.stepper = Stepper()
        pipe_card.body().addWidget(self.stepper)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        pipe_card.body().addWidget(self.progress_bar)

        status_row = QHBoxLayout()
        self.status_label = QLabel("آماده — یک ویدیو انتخاب کنید")
        self.status_label.setObjectName("dim")
        self.percent_label = QLabel("0%")
        self.percent_label.setObjectName("muted")
        self.percent_label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.percent_label)
        pipe_card.body().addLayout(status_row)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)
        self.stat_duration = StatChip("مدت ویدیو", "—")
        self.stat_resolution = StatChip("رزولوشن", "—")
        self.stat_cues = StatChip("تعداد بخش‌ها", "—")
        for chip in (self.stat_duration, self.stat_resolution, self.stat_cues):
            chip.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            stats_row.addWidget(chip, 1)
        pipe_card.body().addLayout(stats_row)

        run_row = QHBoxLayout()
        run_row.setSpacing(10)
        self.start_btn = QPushButton("شروع دوبله")
        self.start_btn.setObjectName("primary")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setMinimumHeight(46)
        self.start_btn.clicked.connect(self._start_dubbing)
        self.cancel_btn = QPushButton("لغو پردازش")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self._cancel_dubbing)
        self.cancel_btn.setVisible(False)
        self.clear_ckpt_btn = QPushButton("پاک‌کردن چک‌پوینت")
        self.clear_ckpt_btn.setObjectName("ghost")
        self.clear_ckpt_btn.clicked.connect(self._clear_checkpoint)
        run_row.addWidget(self.start_btn, 2)
        run_row.addWidget(self.cancel_btn, 1)
        run_row.addWidget(self.clear_ckpt_btn, 0)
        pipe_card.body().addLayout(run_row)
        lay.addWidget(pipe_card)

        # 3) log card
        log_card = Card()
        l_head = QHBoxLayout()
        l_title = QLabel("گزارش زنده")
        l_title.setObjectName("sectionTitle")
        l_kicker = QLabel("LIVE LOG")
        l_kicker.setObjectName("kicker")
        self.clear_log_btn = QPushButton("پاک‌کردن")
        self.clear_log_btn.setObjectName("ghost")
        self.clear_log_btn.clicked.connect(lambda: self.log_console.clear())
        l_head.addWidget(l_title)
        l_head.addStretch(1)
        l_head.addWidget(self.clear_log_btn)
        l_head.addWidget(l_kicker)
        log_card.body().addLayout(l_head)
        self.log_console = LogConsole()
        log_card.body().addWidget(self.log_console)
        lay.addWidget(log_card)

        # 4) result card (hidden until done)
        self.result_card = Card()
        r_head = QHBoxLayout()
        r_title = QLabel("نتیجهٔ نهایی")
        r_title.setObjectName("sectionTitle")
        r_kicker = QLabel("DONE")
        r_kicker.setObjectName("kicker")
        r_head.addWidget(r_title)
        r_head.addStretch(1)
        r_head.addWidget(r_kicker)
        self.result_card.body().addLayout(r_head)
        self.result_summary = QLabel("")
        self.result_summary.setObjectName("dim")
        self.result_summary.setWordWrap(True)
        self.result_card.body().addWidget(self.result_summary)
        r_btns = QWidget()
        r_flow = FlowLayout(r_btns, margin=0, h_spacing=8, v_spacing=8)
        self.play_btn = QPushButton("▶ پخش ویدیوی دوبله‌شده")
        self.play_btn.setObjectName("primary")
        self.folder_btn = QPushButton("باز کردن پوشه")
        self.save_srt_btn = QPushButton("ذخیرهٔ زیرنویس فارسی")
        for b in (self.play_btn, self.folder_btn, self.save_srt_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.clicked.connect(self._play_output)
        self.folder_btn.clicked.connect(self._open_output_folder)
        self.save_srt_btn.clicked.connect(self._save_srt_copy)
        r_flow.addWidget(self.play_btn)
        r_flow.addWidget(self.folder_btn)
        r_flow.addWidget(self.save_srt_btn)
        self.result_card.body().addWidget(r_btns)
        self.result_card.setVisible(False)
        lay.addWidget(self.result_card)
        return col

    # ── sidebar ────────────────────────────────────────────────────────
    def _build_sidebar(self) -> QWidget:
        col = QWidget()
        lay = QVBoxLayout(col)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        # quick settings
        quick = Card(margins=(18, 16, 18, 16), spacing=10)
        qh = QHBoxLayout()
        qt = QLabel("تنظیمات سریع")
        qt.setObjectName("sectionTitle")
        qk = QLabel("QUICK")
        qk.setObjectName("kicker")
        qh.addWidget(qt)
        qh.addStretch(1)
        qh.addWidget(qk)
        quick.body().addLayout(qh)

        voice_label = QLabel("صدای فارسی")
        voice_label.setObjectName("muted")
        quick.body().addWidget(voice_label)
        voice_row = QHBoxLayout()
        voice_row.setSpacing(8)
        self.voice_group = QButtonGroup(self)
        self.voice_group.setExclusive(True)
        self.voice_buttons = {}
        for key, meta in VOICES.items():
            btn = QPushButton(meta["label_fa"])
            btn.setObjectName("seg")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setChecked(key == self.settings.voice)
            btn.clicked.connect(lambda _c=False, k=key: self._set_voice(k))
            self.voice_group.addButton(btn)
            self.voice_buttons[key] = btn
            voice_row.addWidget(btn, 1)
        quick.body().addLayout(voice_row)

        lang_label = QLabel("زبان گفتار ویدیو")
        lang_label.setObjectName("muted")
        quick.body().addWidget(lang_label)
        self.lang_combo = QComboBox()
        for code, fa, _en in SOURCE_LANGUAGES:
            self.lang_combo.addItem(fa, code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.settings.source_language)))
        self.lang_combo.currentIndexChanged.connect(self._on_quick_setting)
        quick.body().addWidget(self.lang_combo)

        self.keep_original_cb = QCheckBox("نگه داشتن صدای اصلی (کم‌حجم)")
        self.keep_original_cb.setChecked(self.settings.keep_original_audio)
        self.keep_original_cb.toggled.connect(self._on_quick_setting)
        quick.body().addWidget(self.keep_original_cb)
        self.burn_subs_cb = QCheckBox("سوزاندن زیرنویس روی تصویر")
        self.burn_subs_cb.setChecked(self.settings.burn_subtitles)
        self.burn_subs_cb.toggled.connect(self._on_quick_setting)
        quick.body().addWidget(self.burn_subs_cb)
        lay.addWidget(quick)

        # models health
        models = Card(margins=(18, 16, 18, 16), spacing=6)
        mh = QHBoxLayout()
        mt = QLabel("سلامت مدل‌ها")
        mt.setObjectName("sectionTitle")
        mk = QLabel("OFFLINE")
        mk.setObjectName("kicker")
        mh.addWidget(mt)
        mh.addStretch(1)
        mh.addWidget(mk)
        models.body().addLayout(mh)

        self.model_rows: dict[str, ModelStatusRow] = {}
        specs = {row["key"]: row for row in model_status(self.settings.model_paths)}
        for key in ("nllb", "whisper", "vad", voice_model_key(self.settings.voice)):
            row = specs.get(key)
            if not row:
                continue
            widget = ModelStatusRow(str(row["title_fa"]), str(row["description_fa"]))
            widget.set_state(bool(row["found"]), str(row["path"]), float(row["size_mb"]))
            self.model_rows[key] = widget
            models.body().addWidget(widget)

        refresh_row = QHBoxLayout()
        self.refresh_btn = QPushButton("بازبینی دوباره")
        self.refresh_btn.setObjectName("ghost")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self._refresh_models)
        refresh_row.addWidget(self.refresh_btn)
        refresh_row.addStretch(1)
        models.body().addLayout(refresh_row)
        lay.addWidget(models)

        # tips
        tips = Card(margins=(18, 16, 18, 16), spacing=8)
        tt = QLabel("چرا آفلاین؟")
        tt.setObjectName("sectionTitle")
        tips.body().addWidget(tt)
        body = QLabel(
            "ویدیو، صدا و زیرنویس شما هرگز از این دستگاه خارج نمی‌شود. "
            "مدل مترجم NLLB-200، تشخیص گفتار Whisper و صداهای فارسی Piper همه محلی اجرا می‌شوند؛ "
            "پس بدون اینترنت و بدون کلید API هم کیفیت حرفه‌ای دارید."
        )
        body.setObjectName("muted")
        body.setWordWrap(True)
        tips.body().addWidget(body)
        lay.addWidget(tips)
        lay.addStretch(1)
        return col

    # ── responsive layout ──────────────────────────────────────────────
    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply_responsive(self.width())

    def _apply_responsive(self, width: int) -> None:
        mode = "wide" if width >= BREAKPOINT else "narrow"
        if mode == self._layout_mode:
            return
        self._layout_mode = mode
        self.grid.removeWidget(self.main_col)
        self.grid.removeWidget(self.sidebar)
        for c in range(3):
            self.grid.setColumnStretch(c, 0)
        if mode == "wide":
            self.grid.addWidget(self.main_col, 0, 0, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(self.sidebar, 0, 1, Qt.AlignmentFlag.AlignTop)
            self.grid.setColumnStretch(0, 3)
            self.grid.setColumnStretch(1, 1)
            self.sidebar.setMinimumWidth(300)
            self.sidebar.setMaximumWidth(360)
        else:
            self.grid.addWidget(self.main_col, 0, 0)
            self.grid.addWidget(self.sidebar, 1, 0)
            self.grid.setColumnStretch(0, 1)
            self.sidebar.setMinimumWidth(0)
            self.sidebar.setMaximumWidth(16777215)

    # ── models & settings ──────────────────────────────────────────────
    def _refresh_models(self) -> None:
        status = {row["key"]: row for row in model_status(self.settings.model_paths)}
        voice_key = voice_model_key(self.settings.voice)
        for key, widget in list(self.model_rows.items()):
            if key.startswith("voice_"):
                row = status.get(voice_key)
                if row:
                    widget.title.setText(str(row["title_fa"]))
                    widget.set_state(bool(row["found"]), str(row["path"]), float(row["size_mb"]))
                    if key != voice_key:
                        self.model_rows[voice_key] = widget
                        del self.model_rows[key]
                continue
            row = status.get(key)
            if row:
                widget.set_state(bool(row["found"]), str(row["path"]), float(row["size_mb"]))

        missing = missing_models(self.settings.model_paths, self.settings.voice)
        if not missing:
            self.model_pill.setText("● مدل‌ها آماده")
            self.model_pill.setObjectName("pillOffline")
        else:
            self.model_pill.setText(f"● {fa_digits(len(missing))} مدل ناموجود")
            self.model_pill.setObjectName("pillDanger")
        self.model_pill.style().unpolish(self.model_pill)
        self.model_pill.style().polish(self.model_pill)
        self._update_start_enabled()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            self.settings = dialog.settings
            for key, btn in self.voice_buttons.items():
                btn.setChecked(key == self.settings.voice)
            self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.settings.source_language)))
            self.keep_original_cb.setChecked(self.settings.keep_original_audio)
            self.burn_subs_cb.setChecked(self.settings.burn_subtitles)
            self._refresh_models()
            self._log("info", "تنظیمات ذخیره شد")

    def _sync_settings_from_ui(self) -> None:
        self.settings.voice = next((k for k, b in self.voice_buttons.items() if b.isChecked()), self.settings.voice)
        self.settings.source_language = str(self.lang_combo.currentData() or "auto")
        self.settings.keep_original_audio = self.keep_original_cb.isChecked()
        self.settings.burn_subtitles = self.burn_subs_cb.isChecked()
        self.settings = self.settings.normalized()

    def _on_quick_setting(self, *_args) -> None:
        self._sync_settings_from_ui()
        save_settings(self.settings)
        self._refresh_models()

    def _set_voice(self, key: str) -> None:
        self.settings.voice = key
        self._sync_settings_from_ui()
        save_settings(self.settings)
        self._refresh_models()

    # ── input selection ────────────────────────────────────────────────
    def _pick_video(self) -> None:
        if self._is_running():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب ویدیو", str(Path.home()),
            "ویدیو (*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.ts);;همهٔ فایل‌ها (*)",
        )
        if path:
            self._set_video(path)

    def _on_video_dropped(self, path: str) -> None:
        if self._is_running():
            return
        self._set_video(path)

    def _set_video(self, path: str) -> None:
        if not os.path.isfile(path):
            return
        try:
            info = probe_media(path)
        except Exception as exc:
            QMessageBox.warning(self, "فایل نامعتبر", f"خواندن ویدیو ممکن نشد:\n{exc}")
            return
        self.video_path = path
        self.media_info = info
        self.srt_en = None
        self.srt_fa = None
        self.srt_chip_en.setVisible(False)
        self.srt_chip_fa.setVisible(False)
        self.stepper.reset()
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        self.status_label.setText("ویدیو آماده است — تنظیمات را بررسی و دوبله را شروع کنید")
        self.result_card.setVisible(False)

        name = Path(path).name
        meta = f"{_format_duration(info.duration)} · {fa_digits(info.width)}×{fa_digits(info.height)} · {_format_size(path)}"
        self.drop_zone.title.setText(name)
        self.drop_zone.subtitle.setText(meta + " — برای تغییر ویدیو کلیک کنید")
        self.stat_duration.set_value(_format_duration(info.duration))
        self.stat_resolution.set_value(f"{fa_digits(info.width)}×{fa_digits(info.height)}" if info.width else "—")
        self.stat_cues.set_value("—")
        self.pick_video_btn.setText("تغییر ویدیو")

        ckpt = CheckpointManager(path, self.settings.output_dir or None)
        if ckpt.state and ckpt.state.stage not in ("none", "done"):
            self._log("info", f"چک‌پوینت قبلی پیدا شد ({ckpt.state.stage}) — می‌توانید ادامه دهید")
        self._log("success", f"ویدیو بارگذاری شد: {name} ({_format_duration(info.duration)})")
        self._update_start_enabled()

    def _pick_en_srt(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "انتخاب زیرنویس انگلیسی", str(Path.home()), "زیرنویس (*.srt)")
        if path:
            self.srt_en = path
            self.srt_chip_en.setText(f"EN: {Path(path).name}  ✕")
            self.srt_chip_en.setVisible(True)
            self._log("info", f"زیرنویس انگلیسی انتخاب شد: {Path(path).name}")
            self._update_start_enabled()

    def _pick_fa_srt(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "انتخاب زیرنویس فارسی", str(Path.home()), "زیرنویس (*.srt)")
        if path:
            self.srt_fa = path
            self.srt_chip_fa.setText(f"FA: {Path(path).name}  ✕")
            self.srt_chip_fa.setVisible(True)
            self._log("info", f"زیرنویس فارسی انتخاب شد: {Path(path).name}")
            self._update_start_enabled()

    def _required_missing(self) -> list:
        keys = ["vad"]
        if not self.srt_fa:
            keys.append("nllb")
            if not self.srt_en:
                keys.append("whisper")
        keys.append(voice_model_key(self.settings.voice))
        from persian_dub_studio.core.models import resolve_model

        return [k for k in keys if resolve_model(k, self.settings.model_paths) is None]

    def _update_start_enabled(self) -> None:
        ok = bool(self.video_path) and not self._is_running() and not self._required_missing()
        self.start_btn.setEnabled(ok)
        if not self.video_path:
            self.start_btn.setToolTip("ابتدا یک ویدیو انتخاب کنید")
        elif self._required_missing():
            self.start_btn.setToolTip("مدل‌های آفلاین ناقص هستند — scripts/fetch_models.py را اجرا کنید")
        else:
            self.start_btn.setToolTip("شروع پردازش کاملاً آفلاین")

    # ── pipeline control ───────────────────────────────────────────────
    def _is_running(self) -> bool:
        return bool(self.worker and self.worker.isRunning())

    def _start_dubbing(self) -> None:
        if not self.video_path or self._is_running():
            return
        missing = self._required_missing()
        if missing:
            QMessageBox.warning(
                self, "مدل‌های آفلاین ناقص",
                "این مدل‌ها پیدا نشدند:\n- " + "\n- ".join(missing) +
                "\n\nاسکریپت scripts/fetch_models.py را اجرا کنید.",
            )
            return
        self._sync_settings_from_ui()
        save_settings(self.settings)
        self.result_card.setVisible(False)
        self.stepper.reset()
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        self.status_label.setText("آماده‌سازی پردازش …")
        self._current_stage = -1

        self.worker = PipelineWorker(
            self.video_path,
            self.settings,
            srt_en=self.srt_en,
            srt_fa=self.srt_fa,
            output_dir=self.settings.output_dir or None,
            resume=True,
            parent=self,
        )
        self.worker.logMessage.connect(self._log)
        self.worker.progressChanged.connect(self._on_progress)
        self.worker.stageChanged.connect(self._on_stage)
        self.worker.resultReady.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.cancelled.connect(self._on_cancelled)
        self._set_running(True)
        self._log("info", "شروع پردازش آفلاین — بدون هیچ اتصال شبکه‌ای")
        self.worker.start()

    def _cancel_dubbing(self) -> None:
        if self.worker and self.worker.isRunning():
            self.cancel_btn.setEnabled(False)
            self.status_label.setText("در حال لغو پردازش …")
            self._log("warning", "درخواست لغو پردازش ارسال شد")
            self.worker.cancel()

    def _set_running(self, running: bool) -> None:
        self.cancel_btn.setVisible(running)
        self.cancel_btn.setEnabled(running)
        self.start_btn.setEnabled(not running and bool(self.video_path) and not self._required_missing())
        self.start_btn.setText("در حال پردازش…" if running else "شروع دوبله")
        for b in (self.pick_video_btn, self.pick_en_btn, self.pick_fa_btn, self.settings_btn,
                  self.clear_ckpt_btn, self.lang_combo, self.keep_original_cb, self.burn_subs_cb):
            b.setEnabled(not running)
        for b in self.voice_buttons.values():
            b.setEnabled(not running)

    def _on_stage(self, index: int, label: str) -> None:
        self._current_stage = max(0, index - 1)
        self.stepper.set_stage(self._current_stage)
        self.status_label.setText(f"مرحله {fa_digits(index)} از ۴ — {label}")

    def _on_progress(self, value: int, status: str) -> None:
        self.progress_bar.setValue(int(value))
        self.percent_label.setText(f"{int(value)}%")
        if status:
            self.status_label.setText(status)

    def _on_finished(self, result) -> None:
        self.result = result
        self._set_running(False)
        self.stepper.set_done()
        self.progress_bar.setValue(100)
        self.percent_label.setText("100%")
        self.status_label.setText("دوبله با موفقیت کامل شد")
        self.stat_cues.set_value(fa_digits(result.cues))
        self.result_summary.setText(
            f"خروجی: {result.output_video}\n"
            f"تعداد بخش‌ها: {fa_digits(result.cues)} · مدت: {_format_duration(result.duration)} · "
            f"همگام‌سازی: {result.timeline_summary}"
        )
        self.result_card.setVisible(True)
        self._log("success", f"تمام شد — {result.output_video}")

    def _on_failed(self, message: str) -> None:
        self._set_running(False)
        self.stepper.set_failed(max(0, self._current_stage))
        self.status_label.setText("پردازش با خطا متوقف شد")
        self._log("error", message)
        QMessageBox.critical(self, "خطا در پردازش", message)

    def _on_cancelled(self) -> None:
        self._set_running(False)
        self.stepper.reset()
        self.status_label.setText("پردازش لغو شد")
        self._log("warning", "پردازش لغو شد")

    # ── output actions ─────────────────────────────────────────────────
    def _play_output(self) -> None:
        if self.result and os.path.isfile(self.result.output_video):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.result.output_video))

    def _open_output_folder(self) -> None:
        if self.result:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.result.output_video).parent)))

    def _save_srt_copy(self) -> None:
        if not self.result:
            return
        default = str(Path(self.result.output_video).with_suffix(".fa.srt"))
        target, _ = QFileDialog.getSaveFileName(self, "ذخیرهٔ زیرنویس فارسی", default, "زیرنویس (*.srt)")
        if target:
            import shutil

            shutil.copyfile(self.result.persian_srt, target)
            self._log("success", f"زیرنویس ذخیره شد: {target}")

    def _clear_checkpoint(self) -> None:
        if self._is_running():
            return
        if not self.video_path:
            QMessageBox.information(self, "چک‌پوینت", "ابتدا یک ویدیو انتخاب کنید.")
            return
        ckpt = CheckpointManager(self.video_path, self.settings.output_dir or None)
        if not ckpt.dir.exists():
            self._log("info", "چک‌پوینتی برای این ویدیو وجود ندارد")
            return
        ckpt.reset(self.settings.source_language, self.settings.voice)
        self.stepper.reset()
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        self.status_label.setText("چک‌پوینت پاک شد")
        self._log("success", "چک‌پوینت پاک شد — اجرای بعدی از ابتدا شروع می‌شود")

    # ── helpers ────────────────────────────────────────────────────────
    def _log(self, level: str, message: str) -> None:
        stamp = QDateTime.currentDateTime().toString("HH:mm:ss")
        self.log_console.append_log(level, message, stamp)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._is_running():
            reply = QMessageBox.question(
                self, "خروج",
                "پردازش در حال اجراست. آیا می‌خواهید لغو و خارج شوید؟",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            if self.worker:
                self.worker.cancel()
                self.worker.wait(4000)
        event.accept()

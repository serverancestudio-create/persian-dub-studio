"""Advanced settings dialog: voices, quality, timing, models, output."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from persian_dub_studio.core.config import SOURCE_LANGUAGES, VOICES, Settings, save_settings
from persian_dub_studio.core.models import SPECS, model_status
from persian_dub_studio.ui import styles
from persian_dub_studio.ui.widgets import ModelStatusRow, fa_digits


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("تنظیمات پیشرفته — Persian Dub Studio")
        self.setMinimumWidth(660)
        self.setMinimumHeight(620)
        self.settings = settings.normalized()
        self._row_widgets: dict[str, ModelStatusRow] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        header = QLabel("تنظیمات پیشرفته")
        header.setObjectName("sectionTitle")
        hint = QLabel("همهٔ گزینه‌ها روی دستگاه شما اعمال می‌شوند — بدون اینترنت و بدون کلید API.")
        hint.setObjectName("sectionHint")
        root.addWidget(header)
        root.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        scroll.setWidget(body)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 8, 0)
        body_layout.setSpacing(14)

        # ── voice & language ─────────────────────────────────────────────
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)

        self.voice_combo = QComboBox()
        for key, meta in VOICES.items():
            self.voice_combo.addItem(meta["label_fa"], key)
        self.voice_combo.setCurrentIndex(max(0, self.voice_combo.findData(self.settings.voice)))
        form.addRow("صدای فارسی", self.voice_combo)

        self.lang_combo = QComboBox()
        for code, fa, _en in SOURCE_LANGUAGES:
            self.lang_combo.addItem(fa, code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.settings.source_language)))
        form.addRow("زبان گفتار ویدیو", self.lang_combo)

        self.beam_spin = QSpinBox()
        self.beam_spin.setRange(1, 8)
        self.beam_spin.setValue(self.settings.beam_size)
        self.beam_spin.setToolTip("دقت بیشتر با سرعت کمتر؛ ۲ گزینهٔ متعادل است.")
        form.addRow("دقت ترجمه (beam)", self.beam_spin)

        self.threads_spin = QSpinBox()
        self.threads_spin.setRange(0, 64)
        self.threads_spin.setValue(self.settings.threads)
        self.threads_spin.setSpecialValueText("خودکار")
        form.addRow("تعداد هسته‌های پردازشی", self.threads_spin)

        speed_row = QHBoxLayout()
        self.speed_min = QDoubleSpinBox()
        self.speed_min.setRange(0.75, 1.0)
        self.speed_min.setSingleStep(0.01)
        self.speed_min.setValue(self.settings.speed_min)
        self.speed_max = QDoubleSpinBox()
        self.speed_max.setRange(1.0, 1.5)
        self.speed_max.setSingleStep(0.01)
        self.speed_max.setValue(self.settings.speed_max)
        speed_row.addWidget(QLabel("حداقل"))
        speed_row.addWidget(self.speed_min)
        speed_row.addSpacing(8)
        speed_row.addWidget(QLabel("حداکثر"))
        speed_row.addWidget(self.speed_max)
        speed_row.addStretch(1)
        form.addRow("محدودهٔ سرعت گفتار (×)", speed_row)

        out_row = QHBoxLayout()
        self.output_edit = QLineEdit(self.settings.output_dir)
        self.output_edit.setPlaceholderText("کنار فایل ویدیو (پیش‌فرض)")
        browse = QPushButton("انتخاب…")
        browse.clicked.connect(self._pick_output_dir)
        out_row.addWidget(self.output_edit, 1)
        out_row.addWidget(browse)
        form.addRow("پوشهٔ خروجی", out_row)

        body_layout.addLayout(form)

        # ── render options ──────────────────────────────────────────────
        options = QFrame()
        options.setObjectName("cardFlat")
        opt_lay = QVBoxLayout(options)
        opt_lay.setContentsMargins(14, 12, 14, 12)
        opt_lay.setSpacing(8)
        self.keep_original = QCheckBox("نگه داشتن صدای اصلی ویدیو با حجم کم زیر دوبله")
        self.keep_original.setChecked(self.settings.keep_original_audio)
        self.burn_subs = QCheckBox("سوزاندن زیرنویس فارسی روی تصویر (نیازمند کدگذاری مجدد ویدیو)")
        self.burn_subs.setChecked(self.settings.burn_subtitles)
        opt_lay.addWidget(self.keep_original)
        opt_lay.addWidget(self.burn_subs)
        body_layout.addWidget(options)

        # ── models ──────────────────────────────────────────────────────
        models_title = QLabel("مدل‌های آفلاین")
        models_title.setObjectName("sectionTitle")
        body_layout.addWidget(models_title)
        models_hint = QLabel("مسیرها به‌صورت خودکار از ./models، حافظهٔ کش و مسیرهای شناخته‌شده پیدا می‌شوند.")
        models_hint.setObjectName("sectionHint")
        models_hint.setWordWrap(True)
        body_layout.addWidget(models_hint)

        models_box = QFrame()
        models_box.setObjectName("cardFlat")
        box_lay = QVBoxLayout(models_box)
        box_lay.setContentsMargins(14, 10, 14, 10)
        box_lay.setSpacing(6)
        for row in model_status(self.settings.model_paths):
            widget = ModelStatusRow(str(row["title_fa"]), str(row["description_fa"]))
            widget.set_state(bool(row["found"]), str(row["path"]), float(row["size_mb"]))
            self._row_widgets[str(row["key"])] = widget
            box_lay.addWidget(widget)
        body_layout.addWidget(models_box)

        refresh = QPushButton("بازبینی دوبارهٔ مدل‌ها")
        refresh.setObjectName("ghost")
        refresh.clicked.connect(self._refresh_models)
        body_layout.addWidget(refresh, 0, Qt.AlignmentFlag.AlignRight)
        body_layout.addStretch(1)
        root.addWidget(scroll, 1)

        buttons = QDialogButtonBox()
        save_btn = buttons.addButton("ذخیرهٔ تنظیمات", QDialogButtonBox.ButtonRole.AcceptRole)
        cancel_btn = buttons.addButton("انصراف", QDialogButtonBox.ButtonRole.RejectRole)
        save_btn.setObjectName("primary")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _pick_output_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "انتخاب پوشهٔ خروجی", self.output_edit.text() or str(Path.home()))
        if path:
            self.output_edit.setText(path)

    def _refresh_models(self) -> None:
        self.settings.model_paths = {}
        for row in model_status({}):
            widget = self._row_widgets.get(str(row["key"]))
            if widget:
                widget.set_state(bool(row["found"]), str(row["path"]), float(row["size_mb"]))

    def _save(self) -> None:
        s = self.settings
        s.voice = str(self.voice_combo.currentData() or "amir")
        s.source_language = str(self.lang_combo.currentData() or "auto")
        s.beam_size = int(self.beam_spin.value())
        s.threads = int(self.threads_spin.value())
        s.speed_min = float(self.speed_min.value())
        s.speed_max = float(self.speed_max.value())
        s.output_dir = self.output_edit.text().strip()
        s.keep_original_audio = self.keep_original.isChecked()
        s.burn_subtitles = self.burn_subs.isChecked()
        s = s.normalized()
        save_settings(s)
        self.settings = s
        self.accept()

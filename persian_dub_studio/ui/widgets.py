"""Reusable, custom-painted widgets for the Persian Dub Studio UI."""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QLayout,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from persian_dub_studio.ui import styles


def fa_digits(value: object) -> str:
    table = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    return str(value).translate(table)


class Card(QFrame):
    """Rounded panel with a subtle drop shadow."""

    def __init__(self, parent: Optional[QWidget] = None, *, flat: bool = False,
                 margins=(20, 18, 20, 18), spacing: int = 12):
        super().__init__(parent)
        self.setObjectName("cardFlat" if flat else "card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(*margins)
        self._layout.setSpacing(spacing)
        if not flat:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(28)
            shadow.setOffset(0, 10)
            shadow.setColor(QColor(0, 0, 0, 90))
            self.setGraphicsEffect(shadow)

    def body(self) -> QVBoxLayout:
        return self._layout


class BrandMark(QWidget):
    """Painted app mark: gradient tile with a dark sound-wave glyph."""

    def __init__(self, size: int = 46, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.5, 1.5, self.width() - 3, self.height() - 3)
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor(styles.GOLD_HI))
        grad.setColorAt(0.55, QColor(styles.GOLD))
        grad.setColorAt(1.0, QColor("#b8862b"))
        p.fillPath(path, QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 60), 1.2))
        p.drawPath(path)
        cx, cy = rect.center().x(), rect.center().y()
        bars: Sequence[Tuple[float, float]] = [(-11, 8), (-6.5, 16), (-2, 24), (2.5, 14), (7, 20), (11.5, 7)]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 22, 34, 235))
        for offset, height in bars:
            p.drawRoundedRect(QRectF(cx + offset - 1.8, cy - height / 2, 3.6, height), 2.0, 2.0)
        p.end()


class DropIcon(QWidget):
    """Painted upload/film icon used in the drop zone."""

    def __init__(self, size: int = 54, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        rect = QRectF(3, 3, w - 6, h - 6)
        p.setBrush(QColor(227, 182, 90, 20))
        p.setPen(QPen(QColor(styles.GOLD), 1.4))
        p.drawRoundedRect(rect, 15, 15)
        frame = rect.adjusted(w * 0.24, h * 0.22, -w * 0.24, -h * 0.22)
        p.setPen(QPen(QColor(styles.GOLD_HI), 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(frame, 3, 3)
        tri = QPainterPath()
        tri.moveTo(frame.left() + frame.width() * 0.36, frame.top() + frame.height() * 0.22)
        tri.lineTo(frame.left() + frame.width() * 0.72, frame.center().y())
        tri.lineTo(frame.left() + frame.width() * 0.36, frame.bottom() - frame.height() * 0.22)
        tri.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(styles.GOLD_HI))
        p.drawPath(tri)
        p.end()

class DropZone(QFrame):
    """Drag & drop video target. Emits ``fileDropped(path)`` / ``clicked()``."""

    fileDropped = Signal(str)
    clicked = Signal()

    VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts"}

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(172)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(18)
        self.icon = DropIcon(58)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        self.title = QLabel("ویدیو را اینجا رها کنید")
        self.title.setObjectName("heroTitle")
        self.subtitle = QLabel("یا برای انتخاب کلیک کنید — MP4 · MKV · MOV · WEBM · AVI")
        self.subtitle.setObjectName("heroSub")
        self.subtitle.setWordWrap(True)
        text_col.addWidget(self.title)
        text_col.addWidget(self.subtitle)
        layout.addLayout(text_col, 1)

    def _set_active(self, active: bool) -> None:
        self.setObjectName("dropZoneActive" if active else "dropZone")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_active(True)

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self._set_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802
        self._set_active(False)
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path:
                self.fileDropped.emit(path)
                break
        event.acceptProposedAction()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class LogConsole(QPlainTextEdit):
    """Read-only coloured log console."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("logConsole")
        self.setReadOnly(True)
        self.setMaximumBlockCount(600)
        self.setPlaceholderText("گزارش زندهٔ پردازش اینجا نمایش داده می‌شود …")
        self.setMinimumHeight(140)

    def append_log(self, level: str, message: str, timestamp: str = "") -> None:
        color = styles.LOG_COLORS.get(level, styles.TEXT_DIM)
        stamp = f'<span style="color:{styles.TEXT_MUTED}">[{timestamp}]</span> ' if timestamp else ""
        escaped = str(message).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.appendHtml(f'{stamp}<span style="color:{color}">{escaped}</span>')

class Stepper(QWidget):
    """Four-stage horizontal stepper; paints itself and reflows with any width."""

    STAGES = [
        ("۱", "تبدیل گفتار", "Whisper Base"),
        ("۲", "ترجمه", "NLLB-200"),
        ("۳", "تولید صدا", "Piper Persian"),
        ("۴", "خروجی ویدیو", "ffmpeg"),
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._active = -1
        self._failed = -1

    def set_stage(self, index: int) -> None:
        self._active = index
        self._failed = -1
        self.update()

    def set_done(self) -> None:
        self._active = 4
        self._failed = -1
        self.update()

    def set_failed(self, index: int) -> None:
        self._failed = index
        self.update()

    def reset(self) -> None:
        self._active = -1
        self._failed = -1
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        n = len(self.STAGES)
        pad = 34
        usable = max(1, w - pad * 2)
        step = usable / max(1, n - 1)
        cy, radius = 30.0, 17.0
        centers = [w - pad - i * step for i in range(n)]

        for i in range(n - 1):
            x1, x2 = centers[i] + radius + 6, centers[i + 1] - radius - 6
            done = self._active > i or self._active == 4
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(styles.GOLD) if done else QColor(255, 255, 255, 22))
            p.drawRoundedRect(QRectF(x1, cy - 1.5, max(1.0, x2 - x1), 3.0), 1.5, 1.5)

        for i, (num, title, sub) in enumerate(self.STAGES):
            cx = centers[i]
            done = self._active > i or self._active == 4
            active = self._active == i
            failed = self._failed == i
            rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
            if failed:
                p.setBrush(QColor(styles.DANGER)); p.setPen(QPen(QColor(styles.DANGER), 2))
            elif done:
                p.setBrush(QColor(styles.SUCCESS)); p.setPen(QPen(QColor(styles.SUCCESS), 2))
            elif active:
                p.setBrush(QColor(227, 182, 90, 46)); p.setPen(QPen(QColor(styles.GOLD), 2.4))
            else:
                p.setBrush(QColor(styles.INPUT)); p.setPen(QPen(QColor(255, 255, 255, 36), 1.6))
            p.drawEllipse(rect)

            p.setPen(QColor("#06111d") if (done or failed) else (QColor(styles.GOLD_HI) if active else QColor(styles.TEXT_MUTED)))
            font = QFont(self.font()); font.setPointSize(11); font.setBold(True); p.setFont(font)
            glyph = "✓" if done else ("✕" if failed else num)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, glyph)

            p.setPen(QColor(styles.TEXT if (active or done) else styles.TEXT_DIM))
            font.setPointSize(10); p.setFont(font)
            p.drawText(QRectF(cx - step / 2, cy + radius + 8, step, 20),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, title)
            p.setPen(QColor(styles.TEXT_MUTED))
            font.setPointSize(8); font.setBold(False); p.setFont(font)
            p.drawText(QRectF(cx - step / 2, cy + radius + 26, step, 18),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, sub)
        p.end()


class StatChip(QFrame):
    """Compact metric tile (value + caption)."""

    def __init__(self, caption: str, value: str = "—", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("cardFlat")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("sectionTitle")
        self.caption_label = QLabel(caption)
        self.caption_label.setObjectName("muted")
        lay.addWidget(self.value_label)
        lay.addWidget(self.caption_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class ModelStatusRow(QFrame):
    """One row in the model health card."""

    def __init__(self, title: str, description: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(10)
        self.dot = QLabel("●")
        self.dot.setFixedWidth(14)
        self.dot.setStyleSheet(f"color: {styles.TEXT_MUTED}; font-size: 13px;")
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        self.title = QLabel(title)
        self.title.setStyleSheet("font-size: 12px; font-weight: 700; color: #e8eef7;")
        self.subtitle = QLabel(description)
        self.subtitle.setObjectName("muted")
        self.subtitle.setWordWrap(True)
        text_col.addWidget(self.title)
        text_col.addWidget(self.subtitle)
        lay.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(text_col, 1)
        self.size_label = QLabel("")
        self.size_label.setObjectName("muted")
        lay.addWidget(self.size_label, 0, Qt.AlignmentFlag.AlignTop)

    def set_state(self, found: bool, path: str = "", size_mb: float = 0.0) -> None:
        color = styles.SUCCESS if found else styles.DANGER
        self.dot.setStyleSheet(f"color: {color}; font-size: 13px;")
        if found:
            short = path
            if len(short) > 46:
                parts = short.replace("\\", "/").split("/")
                short = "…/" + "/".join(parts[-2:])
            self.subtitle.setText(short or "found locally")
            self.size_label.setText(f"{fa_digits(f'{size_mb:.0f}')} مگابایت")
        else:
            self.subtitle.setText("پیدا نشد — scripts/fetch_models.py")
            self.size_label.setText("")

class FlowLayout(QLayout):
    """Wrapping layout so chips/buttons reflow on small laptop screens."""

    def __init__(self, parent=None, margin: int = 0, h_spacing: int = 8, v_spacing: int = 8) -> None:
        super().__init__(parent)
        self._items: list = []
        self._h = h_spacing
        self._v = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect, test_only: bool) -> int:
        m = self.contentsMargins()
        left = rect.x() + m.left()
        right = rect.right() - m.right()
        x = left
        y = rect.y() + m.top()
        line_height = 0
        rtl = False
        parent = self.parentWidget()
        if parent is not None:
            rtl = parent.layoutDirection() == Qt.LayoutDirection.RightToLeft
        for item in self._items:
            hint = item.sizeHint()
            if rtl:
                next_x = x - hint.width() - self._h
                if next_x + self._h < left and line_height > 0:
                    x = right
                    y = y + line_height + self._v
                    next_x = x - hint.width() - self._h
                    line_height = 0
                if not test_only:
                    item.setGeometry(QRect(QPoint(x - hint.width(), y), hint))
                x = next_x
            else:
                next_x = x + hint.width() + self._h
                if next_x - self._h > right and line_height > 0:
                    x = left
                    y = y + line_height + self._v
                    next_x = x + hint.width() + self._h
                    line_height = 0
                if not test_only:
                    item.setGeometry(QRect(QPoint(x, y), hint))
                x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + m.bottom()

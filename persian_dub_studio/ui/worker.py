"""Background pipeline worker for the Qt UI."""

from __future__ import annotations

import traceback
from typing import Optional

from PySide6.QtCore import QThread, Signal

from persian_dub_studio.core.config import Settings
from persian_dub_studio.core.exceptions import CancelledError, PersianDubError
from persian_dub_studio.core.pipeline import DubbingPipeline


class PipelineWorker(QThread):
    """Runs the offline dubbing pipeline off the UI thread."""

    logMessage = Signal(str, str)
    progressChanged = Signal(int, str)
    stageChanged = Signal(int, str)
    resultReady = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        video_path: str,
        settings: Settings,
        *,
        srt_en: Optional[str] = None,
        srt_fa: Optional[str] = None,
        output_dir: Optional[str] = None,
        resume: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.pipeline = DubbingPipeline(
            video_path,
            settings,
            srt_en=srt_en,
            srt_fa=srt_fa,
            output_dir=output_dir,
            resume=resume,
            log=lambda level, msg: self.logMessage.emit(level, msg),
            progress=lambda value, status: self.progressChanged.emit(int(value), str(status)),
            stage=lambda idx, label: self.stageChanged.emit(int(idx), str(label)),
        )

    def cancel(self) -> None:
        self.pipeline.cancel()

    def run(self) -> None:  # noqa: D401
        try:
            result = self.pipeline.run()
        except CancelledError:
            self.cancelled.emit()
        except PersianDubError as exc:
            self.failed.emit(exc.format())
        except Exception as exc:  # pragma: no cover - safety net for UI thread
            tail = traceback.format_exc().strip().splitlines()[-3:]
            self.failed.emit(f"{exc}\n" + "\n".join(tail))
        else:
            self.resultReady.emit(result)

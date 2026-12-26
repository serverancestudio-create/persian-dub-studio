"""Structured, user-facing errors for the offline dubbing pipeline."""

from __future__ import annotations


class PersianDubError(Exception):
    """Base error. ``code`` is stable for CLI / automation."""

    code = "pds_error"

    def __init__(self, message: str, *, hint: str | None = None):
        super().__init__(message)
        self.hint = hint

    def format(self) -> str:
        msg = str(self)
        if self.hint:
            msg = f"{msg}\n\nHint: {self.hint}"
        return msg


class SourceError(PersianDubError):
    code = "source_error"


class DependencyError(PersianDubError):
    code = "dependency_error"


class ConfigError(PersianDubError):
    code = "config_error"


class ModelMissingError(PersianDubError):
    code = "model_missing"


class TranscriptionError(PersianDubError):
    code = "transcription_error"


class TranslationError(PersianDubError):
    code = "translation_error"


class SynthesisError(PersianDubError):
    code = "synthesis_error"


class RenderError(PersianDubError):
    code = "render_error"


class CheckpointError(PersianDubError):
    code = "checkpoint_error"


class CancelledError(PersianDubError):
    code = "cancelled"

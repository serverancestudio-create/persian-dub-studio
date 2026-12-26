"""Persian Dub Studio — Offline Edition.

100% local English → Persian video dubbing:
Whisper (sherpa-onnx) → NLLB-200 distilled 600M int8 (CTranslate2) →
Piper Persian voices (sherpa-onnx) → ffmpeg.
"""

from __future__ import annotations

__version__ = "4.0.0"
__app_name__ = "Persian Dub Studio"
__edition__ = "Offline Edition"

__all__ = ["__version__", "__app_name__", "__edition__"]

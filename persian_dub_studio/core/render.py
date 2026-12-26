"""Video probing and final ffmpeg muxing (video stream is copied, never re-encoded by default)."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from persian_dub_studio.core.exceptions import RenderError, SourceError
from persian_dub_studio.utils.ffmpeg_tools import find_ffmpeg, find_ffprobe

LogFn = Callable[[str, str], None]
ProgressFn = Callable[[int, str], None]


@dataclass
class MediaInfo:
    path: str
    duration: float
    width: int = 0
    height: int = 0
    fps: float = 0.0
    has_audio: bool = False
    has_video: bool = False


def probe_media(path: str) -> MediaInfo:
    """Probe duration / resolution / streams with ffprobe (falls back to ffmpeg)."""
    if not os.path.isfile(path):
        raise SourceError(f"Media file not found: {path}")
    ffprobe = find_ffprobe()
    if not ffprobe:
        raise RenderError(
            "ffprobe is required to inspect the video.",
            hint="Install ffmpeg (it ships ffprobe) or place it next to the app.",
        )
    cmd = [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", path,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except Exception as exc:
        raise RenderError(f"ffprobe failed: {exc}") from exc
    if proc.returncode != 0:
        raise SourceError(f"ffprobe could not read the file: {proc.stderr.strip()[:300]}")
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise RenderError("ffprobe returned invalid JSON") from exc

    streams = data.get("streams", [])
    duration = 0.0
    try:
        duration = float(data.get("format", {}).get("duration") or 0.0)
    except (TypeError, ValueError):
        duration = 0.0

    info = MediaInfo(path=path, duration=duration)
    for stream in streams:
        kind = stream.get("codec_type")
        if kind == "video" and not info.has_video:
            info.has_video = True
            info.width = int(stream.get("width") or 0)
            info.height = int(stream.get("height") or 0)
            fps_raw = str(stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1")
            try:
                num, den = fps_raw.split("/")
                info.fps = float(num) / float(den) if float(den) else 0.0
            except Exception:
                info.fps = 0.0
        elif kind == "audio":
            info.has_audio = True
        if not duration and kind == "video":
            try:
                duration = float(stream.get("duration") or 0.0)
            except (TypeError, ValueError):
                pass
    info.duration = duration
    if not info.has_video and not info.has_audio:
        raise SourceError("The selected file contains neither video nor audio streams.")
    return info


def _escape_subtitle_path(path: str) -> str:
    return path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def render_dubbed_video(
    video_path: str,
    speech_wav: str,
    output_path: str,
    *,
    keep_original_audio: bool = False,
    original_volume: float = 0.10,
    has_original_audio: bool = True,
    burn_subtitles: Optional[str] = None,
    threads: int = 0,
    log: Optional[LogFn] = None,
    progress: Optional[ProgressFn] = None,
    check_cancel: Optional[Callable[[], None]] = None,
) -> str:
    """Mux the synthesized Persian speech track onto the video."""
    def _log(level: str, msg: str) -> None:
        if log:
            log(level, msg)

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RenderError(
            "ffmpeg was not found.",
            hint="Install ffmpeg or place the binary next to the app.",
        )
    if check_cancel:
        check_cancel()
    output = str(Path(output_path))
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    tmp_output = output + ".part.mp4"
    n_threads = max(1, int(threads or (os.cpu_count() or 2)))

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", video_path, "-i", speech_wav]

    use_original = keep_original_audio and has_original_audio
    if use_original:
        vol = max(0.0, min(1.0, float(original_volume)))
        filter_complex = (
            f"[0:a]volume={vol:.3f}[orig];"
            "[orig][1:a]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
        )
    else:
        filter_complex = "[1:a]anull[aout]"

    if burn_subtitles:
        sub = _escape_subtitle_path(burn_subtitles)
        filter_complex = f"[0:v]subtitles='{sub}'[vout];" + filter_complex
        cmd += [
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        ]
    else:
        cmd += [
            "-filter_complex", filter_complex,
            "-map", "0:v:0?", "-map", "[aout]",
            "-c:v", "copy",
        ]

    cmd += [
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", "-threads", str(n_threads),
        tmp_output,
    ]
    _log("info", "Rendering final video with ffmpeg …")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    except Exception as exc:
        raise RenderError(f"ffmpeg render failed to start: {exc}") from exc
    if check_cancel:
        check_cancel()
    if proc.returncode != 0 or not os.path.isfile(tmp_output):
        try:
            if os.path.isfile(tmp_output):
                os.remove(tmp_output)
        except OSError:
            pass
        raise RenderError(f"ffmpeg render failed: {proc.stderr.strip()[:400]}")
    os.replace(tmp_output, output)
    if progress:
        progress(100, "Render complete")
    _log("success", f"Final video saved → {output}")
    return output


def default_output_path(video_path: str, output_dir: Optional[str] = None) -> str:
    src = Path(video_path)
    out_dir = Path(output_dir) if output_dir else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    return str(out_dir / f"{src.stem}_persian_dub.mp4")

"""Command line interface for Persian Dub Studio (Offline Edition)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from persian_dub_studio import __edition__, __version__
from persian_dub_studio.core.checkpoint import CheckpointManager
from persian_dub_studio.core.config import VOICES, load_settings, save_settings
from persian_dub_studio.core.exceptions import PersianDubError
from persian_dub_studio.core.models import model_status, resolve_model
from persian_dub_studio.core.pipeline import DubbingPipeline
from persian_dub_studio.core.translate import NllbTranslator
from persian_dub_studio.utils.ffmpeg_tools import find_ffmpeg, find_ffprobe


def _print_models(as_json: bool = False) -> int:
    rows = model_status()
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0 if all(r["found"] for r in rows) else 1
    print(f"Persian Dub Studio {__version__} — {__edition__} (offline model status)\n")
    ok = True
    for row in rows:
        mark = "✔" if row["found"] else "✖"
        if not row["found"]:
            ok = False
        size = f"{row['size_mb']:.1f} MB" if row["found"] else f"missing (~{row['approx_mb']} MB)"
        print(f"  {mark}  {row['key']:<12} {size:<22} {row['path'] or row['title_fa']}")
    print()
    print("  ffmpeg :", find_ffmpeg() or "MISSING")
    print("  ffprobe:", find_ffprobe() or "MISSING")
    return 0 if ok and find_ffmpeg() else 1


def _cmd_doctor(_args: argparse.Namespace) -> int:
    settings = load_settings()
    print(f"Persian Dub Studio {__version__} — offline diagnostics\n")
    print(f"  settings   : {'voice=' + settings.voice}, lang={settings.source_language}, threads={settings.threads or 'auto'}")
    print(f"  ffmpeg     : {find_ffmpeg() or 'MISSING'}")
    print(f"  ffprobe    : {find_ffprobe() or 'MISSING'}")
    for key in ("nllb", "whisper", "vad", "voice_amir", "voice_ganji"):
        path = resolve_model(key, settings.model_paths)
        print(f"  {key:<11}: {path or 'MISSING'}")
    status = _print_models(False)
    print("\n  Network: not used — the pipeline is 100% offline.")
    return 0 if status == 0 else 1


def _cmd_models(args: argparse.Namespace) -> int:
    return _print_models(args.json)


def _cmd_run(args: argparse.Namespace) -> int:
    settings = load_settings()
    if args.voice:
        settings.voice = args.voice
    if args.lang:
        settings.source_language = args.lang
    if args.beam:
        settings.beam_size = args.beam
    if args.threads is not None:
        settings.threads = args.threads
    if args.keep_original:
        settings.keep_original_audio = True
    if args.burn_subs:
        settings.burn_subtitles = True

    def log(level: str, msg: str) -> None:
        prefix = {"info": "•", "success": "✔", "warning": "!", "error": "✖"}.get(level, "•")
        print(f"[{prefix}] {msg}", flush=True)

    def progress(value: int, status: str) -> None:
        if args.quiet:
            return
        print(f"    {value:3d}%  {status}", flush=True)

    def stage(idx: int, label: str) -> None:
        print(f"\n━━ Stage {idx}/4 · {label} ━━", flush=True)

    pipeline = DubbingPipeline(
        args.video,
        settings,
        srt_en=args.en_srt,
        srt_fa=args.fa_srt,
        output_dir=args.output_dir,
        resume=not args.no_resume,
        log=log,
        progress=progress,
        stage=stage,
    )
    try:
        result = pipeline.run()
    except KeyboardInterrupt:
        pipeline.cancel()
        print("\nCancelled by user.", file=sys.stderr)
        return 130
    except PersianDubError as exc:
        print(f"\n✖ {exc.format()}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result.__dict__, ensure_ascii=False, indent=2))
    else:
        print(f"\n✔ Dubbed video : {result.output_video}")
        print(f"  Persian SRT  : {result.persian_srt}")
        print(f"  Cues         : {result.cues}")
        print(f"  Timing       : {result.timeline_summary}")
    return 0


def _cmd_translate(args: argparse.Namespace) -> int:
    settings = load_settings()
    translator = NllbTranslator(threads=settings.threads or 0, beam_size=settings.beam_size)
    for text in args.text or [sys.stdin.read()]:
        print(translator.translate_text(text))
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    manager = CheckpointManager(args.video)
    print(manager.summary())
    print(f"checkpoint dir: {manager.dir}")
    return 0


def _cmd_clear(args: argparse.Namespace) -> int:
    manager = CheckpointManager(args.video)
    if manager.dir.exists():
        import shutil

        shutil.rmtree(manager.dir, ignore_errors=True)
        print(f"Removed {manager.dir}")
    else:
        print("No checkpoint to remove.")
    return 0


def _cmd_voice(args: argparse.Namespace) -> int:
    settings = load_settings()
    if args.voice not in VOICES:
        print(f"Unknown voice. Choose from: {', '.join(VOICES)}", file=sys.stderr)
        return 2
    settings.voice = args.voice
    save_settings(settings)
    print(f"Default voice set to {VOICES[args.voice]['label_en']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pds",
        description=f"Persian Dub Studio {__version__} ({__edition__}) — offline English → Persian video dubbing",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    run_p = sub.add_parser("run", help="dub a video (offline pipeline)")
    run_p.add_argument("video")
    run_p.add_argument("--en-srt", help="skip Whisper and use this English SRT")
    run_p.add_argument("--fa-srt", help="skip Whisper + translation and use this Persian SRT")
    run_p.add_argument("-o", "--output-dir")
    run_p.add_argument("--voice", choices=list(VOICES), help="Persian voice (amir/ganji)")
    run_p.add_argument("--lang", help="source language code (auto/en/de/…)")
    run_p.add_argument("--beam", type=int, help="NLLB beam size (default 2)")
    run_p.add_argument("--threads", type=int)
    run_p.add_argument("--no-resume", action="store_true")
    run_p.add_argument("--keep-original", action="store_true", help="keep quiet original audio under the dub")
    run_p.add_argument("--burn-subs", action="store_true", help="burn Persian subtitles into the video")
    run_p.add_argument("--json", action="store_true")
    run_p.add_argument("--quiet", action="store_true")
    run_p.add_argument("--gui", action="store_true", help="open the desktop UI instead")
    run_p.set_defaults(func=_cmd_run)

    sub.add_parser("models", help="list offline models").add_argument("--json", action="store_true")
    sub.choices["models"].set_defaults(func=_cmd_models)

    sub.add_parser("doctor", help="offline diagnostics").set_defaults(func=_cmd_doctor)

    tr = sub.add_parser("translate", help="translate text offline with NLLB")
    tr.add_argument("text", nargs="*")
    tr.set_defaults(func=_cmd_translate)

    st = sub.add_parser("status", help="show checkpoint state")
    st.add_argument("video")
    st.set_defaults(func=_cmd_status)

    cl = sub.add_parser("clear-checkpoint", help="delete checkpoint for a video")
    cl.add_argument("video")
    cl.set_defaults(func=_cmd_clear)

    vc = sub.add_parser("voice", help="set default voice")
    vc.add_argument("voice", choices=list(VOICES))
    vc.set_defaults(func=_cmd_voice)

    gui_p = sub.add_parser("gui", help="launch the desktop UI")
    gui_p.set_defaults(func=lambda _a: _launch_gui())
    return parser


def _launch_gui() -> int:
    from persian_dub_studio.ui.app import run_app

    return run_app()


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        return _launch_gui()
    if getattr(args, "command", None) == "run" and getattr(args, "gui", False):
        return _launch_gui()
    try:
        return int(args.func(args) or 0)
    except PersianDubError as exc:
        print(f"✖ {exc.format()}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

#!/usr/bin/env python3
"""Prepare the offline model folder for Persian Dub Studio.

Two sources:
  * --from-laptop : reuse models already present on this machine (e.g. the
    local NLLB-200 distilled 600M CTranslate2 int8 archive).
  * --download    : fetch missing Whisper Base / Silero VAD / Piper Persian
    voices from the official sherpa-onnx releases and the NLLB int8 repo.

The app never downloads anything at runtime; this is a one-time setup step.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from persian_dub_studio.core.models import SPECS, resolve_model  # noqa: E402
from persian_dub_studio.utils.paths import models_cache_dir  # noqa: E402


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    if dest.is_file() and dest.stat().st_size > 1024:
        print(f"  = {dest.name} already present ({dest.stat().st_size / 1e6:.1f} MB)")
        return
    print(f"  ↓ {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "persian-dub-studio/4.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        got = 0
        last = 0.0
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
            got += len(chunk)
            now = time.time()
            if now - last > 2:
                last = now
                pct = f"{100 * got / total:5.1f}%" if total else ""
                print(f"      {got / 1e6:7.1f} MB {pct}", flush=True)
    tmp.replace(dest)


def _safe_extract(archive: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    base = dest_dir.resolve()
    with tarfile.open(archive, "r:bz2") as tar:
        for member in tar.getmembers():
            target = (dest_dir / member.name).resolve()
            if base not in target.parents and target != base:
                continue
            tar.extract(member, dest_dir)


def _copy_tree(src: Path, dst: Path, link: bool) -> None:
    if dst.exists():
        print(f"  = {dst.name} already present")
        return
    if link and os.name != "nt":
        dst.symlink_to(src, target_is_directory=src.is_dir())
        print(f"  ↪ linked {dst.name} → {src}")
        return
    if src.is_dir():
        print(f"  → copying {src.name} …")
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)
    print(f"  ✔ {dst}")


def from_laptop(models_dir: Path, link: bool) -> int:
    copied = 0
    for key, spec in SPECS.items():
        if resolve_model(key) is not None:
            print(f"  ✔ {key}: already available")
            continue
        for candidate in spec.library_paths:
            if candidate.exists():
                target = models_dir / spec.dir_names[0]
                _copy_tree(candidate, target, link)
                copied += 1
                break
    if not copied:
        print("  No additional local model was found; try --download.")
    return copied


def download(models_dir: Path, only_missing: bool = True) -> int:
    done = 0
    for key, spec in SPECS.items():
        if only_missing and resolve_model(key) is not None:
            print(f"  ✔ {key}: already available")
            continue
        if key == "nllb":
            target_dir = models_dir / spec.dir_names[0]
            target_dir.mkdir(parents=True, exist_ok=True)
            for filename, url in spec.fetch:
                _download(url, target_dir / filename)
            done += 1
            continue
        if spec.kind == "file":
            for filename, url in spec.fetch:
                _download(url, models_dir / filename)
            done += 1
            continue
        if spec.archives:
            archive = models_dir / spec.archives[0]
            url = spec.fetch[0][1]
            _download(url, archive)
            print(f"  ⤶ extracting {archive.name} …")
            _safe_extract(archive, models_dir)
            archive.unlink(missing_ok=True)
            done += 1
    return done


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch/prepare offline models for Persian Dub Studio")
    parser.add_argument("--models-dir", default=str(models_cache_dir()))
    parser.add_argument("--from-laptop", action="store_true", help="reuse local models found on this machine")
    parser.add_argument("--download", action="store_true", help="download missing official models")
    parser.add_argument("--copy", action="store_true", help="copy instead of symlink when reusing local models")
    parser.add_argument("--all", action="store_true", help="from-laptop + download")
    args = parser.parse_args()
    models_dir = Path(args.models_dir).expanduser()
    models_dir.mkdir(parents=True, exist_ok=True)

    do_local = args.from_laptop or args.all or not args.download
    do_download = args.download or args.all
    os.environ.setdefault("PDS_MODELS_DIR", str(models_dir))

    if do_local:
        print("Local models (NLLB-200 distilled 600M …)")
        from_laptop(models_dir, link=not args.copy)
    if do_download:
        print("Official downloads (Whisper Base, Silero VAD, Piper Persian voices …)")
        download(models_dir)

    print("\nStatus:")
    from persian_dub_studio.core.models import model_status

    ok = True
    for row in model_status():
        mark = "✔" if row["found"] else "✖"
        ok = ok and bool(row["found"])
        print(f"  {mark} {row['key']:<12} {row['path'] or 'missing'}")
    print("\nAll models ready." if ok else "\nSome models are still missing.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

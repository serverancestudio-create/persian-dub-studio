# Contributing

1. Fork and create a feature branch.
2. Install: `pip install -e ".[dev]"` and `pytest -q`.
3. Keep the pipeline offline — no network calls in `persian_dub_studio/`.
4. Logic changes in `core/sync.py`, `core/srt.py` or `core/translate.py` must come with tests.
5. UI changes must work at 960×640 and 1920×1080 (`QT_QPA_PLATFORM=offscreen python scripts/screenshot.py`).
6. Open a PR with a short description and screenshots if the UI changed.

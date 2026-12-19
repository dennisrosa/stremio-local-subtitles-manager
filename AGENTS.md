# AGENTS.md

Compact notes for agents working in this repository. Trust the code over `PRD.md` when they disagree.

## Project shape

Single-process Python/Flask app: a Stremio subtitles add-on plus a small admin web UI.

- `slsm/server.py` — every route lives inside `create_app(storage_path, default_lang)`; the staging queue is the module-level `staging_list` (RAM only, lost on restart).
- `slsm/languages.py` — subtitle language detection from file names. Single source of truth.
- `slsm/templates/index.html` — one-page admin UI: inline vanilla JS, Bootstrap + flag-icons CDNs, PT/EN i18n (defaults to EN), no build step.
- `pages/` — **do not delete**: GitHub Pages publishes this folder and the stremio-addons.net site accesses it. `pages/manifest.json` is served at `/pages/manifest.json` and must stay identical to the root `manifest.json`; `pages/index.html` is part of that published path. The root `manifest.json`, `index.html` and `configure/` remain the primary entrypoints.
- `PRD.md` — product spec, may lag the implementation.

## Commands

```powershell
pip install -e .                                                  # provides the `slsm-server` command
start_server.bat                                                  # Windows one-click launcher (uses ./subtitles_data)
slsm-server --port 3001 --storage-path ./subtitles_data
python slsm/server.py --help                                      # also works (import fallback)
python -m unittest discover -s tests -v                           # full suite
python -m unittest tests.test_languages.DetectLanguageTest.test_two_letter_codes -v
```

- CI runs `unittest` on push/PR for Ubuntu and Windows on Python 3.9/3.12/3.14 (`.github/workflows/ci.yml`); there is no lint/typecheck (stdlib `unittest`; do not add pytest).
- Tab-completion of test modules needs `tests/__init__.py`, which exists.
- `unittest` prints to stderr; PowerShell may surface `NativeCommandError` even when the run ends `OK`.

## Rules that are easy to get wrong

- **Subtitle language comes only from the file name.** Stremio's subtitle request carries no language (`extra` is only `videoHash`, `videoSize`, `filename`), so the add-on must return every local track with a correct `lang`. Never reintroduce substring heuristics; always call `detect_language()` from `slsm/languages.py`.
- Tags are accepted only near the end of the name (release convention `Title.Year.Quality.lang.srt`). Bare codes (2–3 letters) at position 0 are rejected on purpose to protect titles such as `It`, `No`, `Is` and `May`. Keep `tests/test_languages.py` green when touching aliases.
- Untagged files fall back to `eng`; the fallback is configurable with `--default-lang` and validated by `resolve_language()` in `create_app`.
- Folders are language-agnostic: `movies/{imdb_id}/` and `series/{id}/season_XX/episode_YY/`. One folder holds all languages; do not create a directory per language.
- Every filesystem path must stay inside `storage_path`; routes already use `os.path.abspath` + `startswith` checks. Preserve that guard when adding endpoints.
- Do not add a `language` field to staging: it was removed because Stremio never sends the requested language.
- Uploads accept only `.srt`/`.vtt`/`.ass` and run names through `secure_filename`, which renames files and can affect language tags.
- New UI strings must be added to both `pt` and `en` dictionaries in `index.html`; static text uses `data-i18n` attributes. The UI defaults to EN and persists the choice under `sls_lang_v2`.
- Subtitle badges and PT/EN buttons use SVG flags vendored from `flag-icons` in `slsm/static/vendor/flags/` (68 files, MIT; see its `LICENSE`), loaded as `<img>` via `url_for('static', ...)`. A missing or failed flag falls back to the country code text. Keep `static/vendor/flags/*` in `pyproject.toml` package-data. The language→country map is `LANGUAGE_COUNTRIES` in `slsm/languages.py`, injected into the template by the `/` route; keep its keys in sync with the canonical codes (`tests/test_languages.py` asserts this).
- `tests/test_xss_browser.py` runs the dashboard against mocked malicious API responses in headless Chrome/Chromium; it skips on machines without a browser.
- `/favicon.ico` is served from `slsm/static/favicon.ico`; a copy lives at the repo root for GitHub Pages. Keep both (and `static/*.ico` in `pyproject.toml` package-data) when changing the icon.
- The dashboard loads Bootstrap from `slsm/static/vendor/` and country flags from `slsm/static/vendor/flags/` (both vendored for offline LAN use); do not switch them back to a CDN. Missing/failed flags fall back to text.
- Series root folders (`series/tt.../` without `season_XX/episode_YY`) are intentionally not listed in the grid: Stremio requests episode leaves (`tt...:S:E`), confirmed with a real player request.
- Stremio caches subtitle listings; while testing, reopen the video or restart/reinstall the add-on to see new tracks.
- `slsm/version.py` is the package version source: `pyproject.toml` reads it via `[tool.setuptools.dynamic]` and the Flask manifest uses it. The static manifests (`manifest.json`, `pages/manifest.json`) still carry a literal version, and tests assert all of them match. Packaging metadata lives in `pyproject.toml` (PEP 621); `setup.py` no longer exists.
- PyPI: `pyproject.toml` carries the metadata and `README_PYPI.md` is the long description (relative README images break on PyPI, so keep this file self-contained). `PUBLISHING.md` documents Trusted Publishing; `.github/workflows/publish.yml` publishes on a GitHub release. Bump `slsm/version.py` and both static manifests before releasing; PyPI versions are immutable.
- The root `manifest.json` is the **static discovery manifest** for GitHub Pages. It must keep `configurable: true` + `configurationRequired: true` and a reachable `/configure` portal (`configure/index.html`), or stremio-addons.net rejects the submission. The static site never serves subtitles; the portal installs the user's local server through a `stremio://` link. `tests/test_publishing.py` guards these files, and `pages/manifest.json` must stay identical to the root one.
- **Never delete `pages/`.** It is published by GitHub Pages and accessed by stremio-addons.net; it is not a legacy placeholder. Keep `pages/manifest.json` identical to the root `manifest.json` (`tests/test_publishing.py` enforces this).
- When behavior changes, update `README.md` and `PRD.md`; they are user-facing and their older claims were inaccurate on this topic.

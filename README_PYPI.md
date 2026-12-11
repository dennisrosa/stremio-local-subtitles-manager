# SLSM — Stremio Local Subtitles Manager

Self-hosted Stremio add-on for serving subtitles from your own computer and
organizing the local subtitle library from a web dashboard.

The Python package installs the `slsm-server` command. The server exposes a
Stremio subtitles add-on plus a local admin UI for approving folders and
uploading subtitle files.

- Source and full documentation:
  [github.com/dennisrosa/stremio-local-subtitles-manager](https://github.com/dennisrosa/stremio-local-subtitles-manager)
- Issues:
  [github.com/dennisrosa/stremio-local-subtitles-manager/issues](https://github.com/dennisrosa/stremio-local-subtitles-manager/issues)

## Install

```bash
pip install slsm
```

## Run

```bash
slsm-server --port 3001 --storage-path ./subtitles_data
```

Then open `http://localhost:3001` to manage the subtitle folders.

### Options

| Option | Default | Description |
|---|---|---|
| `--host` | `0.0.0.0` | Address to bind |
| `--port` | `3001` | HTTP port |
| `--storage-path` | `./subtitles_data` | Root folder for movie and series subtitles |
| `--default-lang` | `eng` | Fallback language for untagged subtitle files |

## Install in Stremio

1. Start `slsm-server`.
2. In Stremio, open the add-ons screen and add the manifest URL:
   - same computer: `http://localhost:3001/manifest.json`
   - TV, phone or another PC: `http://<LAN-IP>:3001/manifest.json`
3. In the dashboard, approve the staged folders and upload the subtitles.

Stremio Desktop requires `localhost`; use the LAN IP only on other devices.

## Subtitle languages

The language is read from the subtitle file name, with the tag at the end:

```text
Movie.2024.1080p.pt-BR.srt
Movie.2024.1080p.eng.srt
Movie.2024.1080p.es-MX.srt
```

Untagged files fall back to `--default-lang` (`eng` by default). All languages
of a movie or episode live in the same folder.

## Requirements

- Python 3.9+
- Flask and Flask-Cors (installed automatically)

## License

MIT

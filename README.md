<h1 align="center">🎬 Stremio Local Subtitles Manager</h1>

<p align="center">
  <em>A Python (Flask) framework for passive management and massive submission of local subtitles to your Stremio player, controlled through a robust, multi-language Single Page Application (SPA).</em>
</p>

---

## ⚡ What does SLSM solve?
Have you ever been frustrated by having to download subtitles manually because Stremio couldn't find them on official external sources? Do you hate the bureaucracy of creating all those folders and naming files exactly as required by local Add-ons in your `C:/` or `D:/` drives?

Meet the **Stremio Local Subtitles Manager**! This addon acts as a smart local listener. In the initial request, your Stremio will look for a movie or episode subtitle. If it doesn't have it locally, the App saves that "demand" in memory (Staging Area). You - the Sysadmin of your machine - can then access the Web UI from any browser, and with **just 1 Click** ("Approve All"), the entire empty physical logic and hierarchical folder structures (Movie ID / Seasons / Episodes) are automatically generated and rooted in your hard drive. After that, just upload the files directly using a beautiful UI grid that fetches movie data from the Cinemeta API!

## ✨ Features
- **🎯 Smart Auto-Staging:** Catches organic subtitle errors during your natural Stremio/TV usage and documents these requests for your review and approval.
- **📁 Dynamic Repository Management:** Clean visualization through the "Mega Grid Card", which efficiently filters series into episode-level folders avoiding clutter. The Web Server fetches interactive Titles and Posters using the official public Cinemeta API.
- **🌐 Interface i18n:** The entire dashboard translates instantly (Client-Side Vanilla JS) between English (EN) and Brazilian Portuguese (PT-BR) seamlessly, opens in English by default, and caches the chosen language.
- **🏷️ Subtitle language detection:** Subtitle tracks are labelled from their file names (ISO codes, language names and region tags) and displayed with real SVG country flags, so Stremio lists Portuguese, English, Spanish, German and dozens of other languages correctly. See [Subtitle language tags](#-subtitle-language-tags).
- **🚀 Simplified Inline Upload:** A frictionless system that allows you to click and push files directly from your Windows Explorer to the target folder with robust backend validation!

## 🏷️ Subtitle language tags

Stremio does **not** tell subtitle add-ons which language the viewer wants. The add-on is called once per movie/episode and must return every track, each with its own `lang`, so SLSM derives the language from the **subtitle file name**.

Recommended naming — tag as the last token, before the extension:

| File name | Language shown in Stremio |
|---|---|
| `The.Matrix.1999.1080p.pt-BR.srt` | Portuguese (Brazil) |
| `The.Matrix.1999.1080p.eng.srt` | English |
| `The.Matrix.1999.1080p.es-MX.srt` | Spanish (Latin America) |
| `The.Matrix.1999.1080p.ger.forced.srt` | German |
| `The.Matrix.1999.1080p.english.srt` | English |

Recognized forms:

- ISO 639-1 codes (`pt`, `en`, `de`), ISO 639-2 codes (`por`, `eng`, `ger`), language names in English or Portuguese (`portuguese`, `alemao`, `espanol`), region tags (`pt-BR`, `en-US`, `es-MX`, `zh-Hans`) and release aliases (`truefrench`, `vostfr`, `latino`, `castellano`, `pob`).
- Tags are matched as **whole tokens** and must be at the end of the name. This is intentional: `Spartacus`, `Free Guy`, `The.French.Connection` and `It.2017...` must not be mistaken for Spanish, French, English or Italian. A bare code used as the entire file name (`it.srt`) is also ignored, so keep the media name in the file.
- All subtitles of a folder are served side by side; adding a second language does not require a second folder.
- **No tag → English (`eng`).** Change the fallback with `--default-lang`, e.g. `--default-lang por`.
- The tag only affects the label offered by Stremio; files are never renamed or converted.

The current list of known languages and aliases lives in `slsm/languages.py`.

## 📸 Process Demo

Take a look at the continuous process flowing seamlessly from the player to our system:

1. **Stremio couldn't find subtitles (No tracks):**
<br><img src="img/img01.png" width="800">

2. **The App catches the request in the Staging Area:**
<br><img src="img/img02.png" width="800">

3. **Approved & Structure Generated (1 Click):**
<br><img src="img/img03.png" width="800">

4. **Inline Upload directly to the new media directory (Multi-Languages):**
<br><img src="img/img04.png" width="800">

5. **Physical Disk correctly structured by the Backend:**
<br><img src="img/img05.png" width="800">

6. **Subtitles flawlessly loaded and running on Stremio!**
<br><img src="img/img06.png" width="800">

---

## 📦 Installation

The project is distributed as the Python package **`slsm`**, which registers the global `slsm-server` command.

### From PyPI (recommended)

```bash
pip install slsm
```

PyPI page: <https://pypi.org/project/slsm/>

### From source

```bash
git clone https://github.com/dennisrosa/stremio-local-subtitles-manager.git
cd stremio-local-subtitles-manager
pip install -e .
```

Both routes install the `slsm-server` command. The `start_server.bat` launcher below ships with the repository, not with the PyPI package — after a `pip install slsm`, run `slsm-server` directly.

### Windows one-click start

After cloning, you can double-click **`start_server.bat`** instead of using the terminal. It:

- always runs from the repository folder, regardless of the current directory;
- stores subtitles in `.\subtitles_data` by default;
- forwards extra arguments, e.g. `start_server.bat --port 8080` or `start_server.bat --storage-path "D:\My_Series\CustomSubs"`;
- uses the installed `slsm-server` command when available and falls back to `python -m slsm.server`.

## 🎮 Starting & Using the CLI (Command Line Engine)
Once the pip installation is complete, you gain permanent access to the `slsm-server` command running isolated from any Powershell, Bash, or CMD inside your environment.

Start it with standard settings, exposing the universal `3001` port:
```bash
slsm-server
```

### Hacker Customization Commands
You are the master of your network. Choose custom inputs if you want to map servers on a NAS, an external SSD drive, or proxy it to any Router Port (e.g., `:8080`):
```bash
slsm-server --port 8080 --storage-path "D:\My_Series\CustomSubs"
```

Subtitles without a recognizable language tag are labelled as English (`eng`). To default them to another language instead:
```bash
slsm-server --default-lang por
```

## 📺 Installing in Stremio

1. **Start SLSM** — double-click `start_server.bat` on Windows, or run `slsm-server`. Keep the window open; closing it stops the add-on.

2. **Copy the manifest URL** — open the dashboard at `http://localhost:3001`, click **Install Add-on**, and copy the URL shown in the modal (it already detects your LAN IP for remote devices):

   <img src="img/slsm-install-modal.png" width="800">

3. **Add it to Stremio** — open the Stremio add-ons screen, choose **Add add-on** / **Install from URL**, and paste the manifest URL:

   <img src="img/stremio-add-addon.png" width="700">

4. **Confirm the installation** — review the add-on details and click **Install**:

   <img src="img/stremio-addon-details.png" width="700">

### Which URL should I use?

| Where Stremio runs | URL |
|---|---|
| Same PC as SLSM (Stremio Desktop) | `http://localhost:3001/manifest.json` |
| TV Box, phone, or another PC on the LAN | `http://<PC-LAN-IP>:3001/manifest.json` |

The dashboard's install modal shows both URLs and fills in your current LAN IP automatically. The remote URL only works while SLSM is running and both devices are on the same network.

### Troubleshooting

- **Stremio Desktop** requires `localhost` — plain HTTP through the LAN IP may be blocked by its security policy.
- If your PC's IP changes, reinstall the add-on with the new URL.
- Using a custom port? Replace `3001` with the value passed to `--port` in both the manifest URL and the dashboard URL.
- The add-on list is cached by Stremio; restart it or reopen the video after adding or reinstalling.

### Public catalog / discovery manifest

The GitHub Pages site hosts a static discovery manifest at:

`https://dennisrosa.github.io/stremio-local-subtitles-manager/manifest.json`

It does **not** serve subtitles. The manifest is marked `configurationRequired`, so Stremio opens the **`/configure`** portal instead of installing the static file. That portal asks for the address of the SLSM server running on your computer and installs it through a `stremio://` link.

This is the URL to submit to [stremio-addons.net](https://stremio-addons.net/). It also satisfies their validator's requirement that `/configure` be reachable when `configurable` is set.

The public site contains only:

- `manifest.json` — discovery manifest with `configurationRequired: true`;
- `configure/index.html` — installation portal;
- `index.html` — redirects to the portal;
- `img/` — screenshots used by this README.

After pushing to `main`, the Pages workflow deploys automatically. Verify both before resubmitting:

```text
https://dennisrosa.github.io/stremio-local-subtitles-manager/manifest.json
https://dennisrosa.github.io/stremio-local-subtitles-manager/configure/
```

(`/configure` returns a 301 to `/configure/`, which is expected on GitHub Pages.)

---

### License
Free Software maintained as a contribution to the OpenSource ecosystem with care. Use and modify it at will! 🚀

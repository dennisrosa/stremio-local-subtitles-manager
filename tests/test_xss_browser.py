"""Runtime XSS regression test.

Serves the real dashboard template with mocked, malicious API responses and
loads it in headless Chrome/Chromium.  The payload would execute if any of the
untrusted values (media_id, target_dir, path, filename) reached the DOM without
escaping.  Skipped when no browser is available.
"""

import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from flask import Flask, jsonify, render_template
from werkzeug.serving import make_server

from slsm.languages import LANGUAGE_COUNTRIES

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = "<img src=x onerror=\"document.body.setAttribute('data-xss','1')\">"


def _find_browser():
    candidates = []
    for name in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "chrome",
        "msedge",
    ):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if not root:
            continue
        candidates.extend(
            [
                os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"),
            ]
        )
    return next((path for path in candidates if os.path.isfile(path)), None)


BROWSER = _find_browser()


def _build_app():
    app = Flask(
        __name__,
        template_folder=str(ROOT / "slsm" / "templates"),
        static_folder=str(ROOT / "slsm" / "static"),
    )

    @app.route("/")
    def index():
        return render_template(
            "index.html",
            lang_countries=LANGUAGE_COUNTRIES,
            local_url="http://localhost:3001",
            remote_url="http://192.168.0.1:3001",
        )

    @app.route("/staged")
    def staged():
        return jsonify(
            {
                "pending": [
                    {
                        "id": "xss-stage",
                        "type": "movie",
                        "media_id": PAYLOAD,
                        "season": None,
                        "episode": None,
                        "target_dir": PAYLOAD,
                        "detected_at": int(time.time()),
                        "extra_info": {"filename": PAYLOAD},
                    }
                ]
            }
        )

    @app.route("/directories")
    def directories():
        return jsonify(
            {
                "directories": [
                    {
                        "path": f"movies/{PAYLOAD}",
                        "type": "movie",
                        "media_id": PAYLOAD,
                        "added_at": 1700000000,
                        "subtitles": [{"filename": f"{PAYLOAD}.srt", "lang": "eng"}],
                    }
                ]
            }
        )

    return app


@unittest.skipUnless(BROWSER, "Chrome/Chromium not found for runtime XSS test")
class RuntimeXssTest(unittest.TestCase):
    def test_untrusted_api_values_are_rendered_as_text(self):
        server = make_server("127.0.0.1", 0, _build_app())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            with tempfile.TemporaryDirectory() as profile:
                args = [
                    BROWSER,
                    "--headless=new",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    "--virtual-time-budget=4000",
                    "--host-resolver-rules=MAP v3-cinemeta.strem.io 127.0.0.1",
                    f"--user-data-dir={profile}",
                    "--dump-dom",
                    url,
                ]
                if os.name != "nt":
                    args.insert(1, "--no-sandbox")
                result = subprocess.run(
                    args,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=90,
                )
        finally:
            server.shutdown()
            thread.join(timeout=5)

        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        dom = result.stdout

        # Both grids rendered their malicious rows...
        self.assertIn('data-id="xss-stage"', dom)
        self.assertIn("staging-table-body", dom)
        self.assertIn("repo-table-body", dom)
        # ...but the payload is escaped text, never an element or executed handler.
        self.assertIn("&lt;img", dom)
        self.assertNotIn('<img src="x"', dom)
        self.assertNotIn("<img src=x", dom)
        self.assertNotIn('data-xss="1"', dom)
        self.assertNotIn("data-xss='1'", dom)


if __name__ == "__main__":
    unittest.main()

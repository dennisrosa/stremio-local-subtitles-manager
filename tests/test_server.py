import os
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from slsm.server import create_app, staging_list
from slsm.version import __version__

SUBTITLE_BODY = "1\n00:00:00,000 --> 00:00:01,000\nx\n"


class SubtitleEndpointsTest(unittest.TestCase):
    def setUp(self):
        staging_list.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = Path(self.tmp.name)
        movie_dir = self.storage / "movies" / "tt0133093"
        movie_dir.mkdir(parents=True)
        for name in (
            "The.Matrix.1999.1080p.srt",              # untagged -> default
            "The.Matrix.1999.1080p.eng.forced.srt",   # explicit eng
            "The.Matrix.1999.1080p.ger.srt",          # german
            "The.Matrix.1999.1080p.pt-BR.srt",        # brazilian portuguese
            "The Matrix 1999.esp.srt",                # space + 3-letter alias
            "The.Matrix.1999.1080p.SpAnIsH.srt",      # mixed case
        ):
            (movie_dir / name).write_text(SUBTITLE_BODY, encoding="utf-8")
        self.app = create_app(str(self.storage))
        self.client = self.app.test_client()

    def tearDown(self):
        staging_list.clear()
        self.tmp.cleanup()

    def _subtitles(self):
        response = self.client.get("/subtitles/movie/tt0133093.json")
        self.assertEqual(response.status_code, 200)
        return {item["id"]: item for item in response.get_json()["subtitles"]}

    def test_subtitles_are_labelled_from_filename(self):
        subtitles = self._subtitles()
        expected = {
            "The.Matrix.1999.1080p.srt": "eng",
            "The.Matrix.1999.1080p.eng.forced.srt": "eng",
            "The.Matrix.1999.1080p.ger.srt": "ger",
            "The.Matrix.1999.1080p.pt-BR.srt": "por",
            "The Matrix 1999.esp.srt": "spa",
            "The.Matrix.1999.1080p.SpAnIsH.srt": "spa",
        }
        self.assertEqual(
            {name: item["lang"] for name, item in subtitles.items()}, expected
        )

    def test_label_only_for_duplicate_languages(self):
        subtitles = self._subtitles()
        self.assertNotIn("label", subtitles["The.Matrix.1999.1080p.ger.srt"])
        self.assertEqual(
            subtitles["The.Matrix.1999.1080p.srt"]["label"],
            "The.Matrix.1999.1080p.srt",
        )
        self.assertEqual(
            subtitles["The.Matrix.1999.1080p.eng.forced.srt"]["label"],
            "The.Matrix.1999.1080p.eng.forced.srt",
        )

    def test_subtitle_url_is_quoted_and_served(self):
        subtitles = self._subtitles()
        entry = subtitles["The Matrix 1999.esp.srt"]
        path = urlsplit(entry["url"]).path
        self.assertIn("The%20Matrix%201999.esp.srt", entry["url"])
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)

    def test_directories_report_same_languages(self):
        response = self.client.get("/directories")
        self.assertEqual(response.status_code, 200)
        directories = response.get_json()["directories"]
        self.assertEqual(len(directories), 1)
        self.assertIn("added_at", directories[0])
        languages = {item["filename"]: item["lang"] for item in directories[0]["subtitles"]}
        self.assertEqual(languages["The.Matrix.1999.1080p.ger.srt"], "ger")
        self.assertEqual(languages["The.Matrix.1999.1080p.pt-BR.srt"], "por")
        self.assertEqual(languages["The.Matrix.1999.1080p.srt"], "eng")

    def test_directories_are_sorted_newest_first(self):
        movies = self.storage / "movies"
        oldest = movies / "tt0000001"
        middle = movies / "tt9999999"
        oldest.mkdir()
        middle.mkdir()
        os.utime(movies / "tt0133093", (1_500_000_000, 1_500_000_000))
        os.utime(oldest, (1_600_000_000, 1_600_000_000))
        os.utime(middle, (1_700_000_000, 1_700_000_000))

        directories = self.client.get("/directories").get_json()["directories"]

        self.assertEqual(
            [item["path"] for item in directories],
            ["movies/tt9999999", "movies/tt0000001", "movies/tt0133093"],
        )
        self.assertEqual(directories[0]["added_at"], 1_700_000_000)
        self.assertEqual(directories[-1]["added_at"], 1_500_000_000)

    def test_staging_has_no_fake_language(self):
        response = self.client.get("/subtitles/movie/tt9999999.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"subtitles": []})
        pending = self.client.get("/staged").get_json()["pending"]
        self.assertEqual(len(pending), 1)
        self.assertNotIn("language", pending[0])
        self.assertEqual(pending[0]["media_id"], "tt9999999")

    def test_custom_default_language(self):
        app = create_app(str(self.storage), default_lang="por")
        client = app.test_client()
        subtitles = {
            item["id"]: item["lang"]
            for item in client.get("/subtitles/movie/tt0133093.json").get_json()["subtitles"]
        }
        self.assertEqual(subtitles["The.Matrix.1999.1080p.srt"], "por")
        self.assertEqual(subtitles["The.Matrix.1999.1080p.ger.srt"], "ger")

    def test_invalid_default_language_is_rejected(self):
        with self.assertRaises(ValueError):
            create_app(str(self.storage), default_lang="klingon")

    def test_manifest_text_is_english(self):
        manifest = self.client.get("/manifest.json").get_json()
        self.assertEqual(
            manifest["description"],
            "Remote manager for local subtitles. Reinstall the add-on if the IP changes.",
        )
        self.assertEqual(manifest["version"], __version__)
        self.assertTrue(manifest["behaviorHints"]["configurable"])
        self.assertFalse(manifest["behaviorHints"]["configurationRequired"])
        self.assertEqual(
            manifest["logo"],
            "https://dennisrosa.github.io/stremio-local-subtitles-manager/img/logo.png",
        )
        self.assertEqual(
            manifest["stremioAddonsConfig"]["issuer"],
            "https://stremio-addons.net",
        )
        self.assertTrue(manifest["stremioAddonsConfig"]["signature"])
        self.assertNotIn("config", manifest)

    def test_configure_route_is_reachable(self):
        response = self.client.get("/configure")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Install Add-on", response.get_data(as_text=True))

    def test_index_injects_language_flags_and_defaults_to_english(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("flag-icons", body)
        self.assertIn('"por"', body)
        self.assertIn('"br"', body)
        self.assertIn("sls_lang_v2", body)
        self.assertIn("fi fi-br", body)


if __name__ == "__main__":
    unittest.main()

import concurrent.futures
import io
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from slsm.languages import LANGUAGE_COUNTRIES
from slsm.server import STAGING_TTL_SECONDS, create_app, staging_list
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

    def test_manifest_catalog_config_matches_discovery_manifest(self):
        discovery = json.loads(
            (Path(__file__).resolve().parents[1] / "manifest.json").read_text(encoding="utf-8")
        )
        manifest = self.client.get("/manifest.json").get_json()
        self.assertEqual(manifest["stremioAddonsConfig"], discovery["stremioAddonsConfig"])

    def test_configure_route_is_reachable(self):
        response = self.client.get("/configure")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Install Add-on", response.get_data(as_text=True))

    def test_index_injects_language_flags_and_defaults_to_english(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("/static/vendor/flags/", body)
        self.assertIn("flag-img", body)
        self.assertNotIn("cdn.jsdelivr.net/npm/flag-icons", body)
        self.assertIn('"por"', body)
        self.assertIn('"br"', body)
        self.assertIn("sls_lang_v2", body)

    def test_all_country_flags_are_vendored(self):
        flags_dir = Path(__file__).resolve().parents[1] / "slsm" / "static" / "vendor" / "flags"
        countries = {code for code in LANGUAGE_COUNTRIES.values() if code}
        self.assertTrue((flags_dir / "LICENSE").is_file())
        for country in sorted(countries):
            with self.subTest(country=country):
                flag = flags_dir / f"{country}.svg"
                self.assertTrue(flag.is_file(), f"missing flag {country}.svg")
                self.assertTrue(flag.read_bytes().lstrip().startswith(b"<svg"))

    def test_vendored_flag_is_served(self):
        response = self.client.get("/static/vendor/flags/br.svg")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_data().lstrip().startswith(b"<svg"))
        self.assertIn("svg", response.headers.get("Content-Type", ""))

    def test_bootstrap_is_vendored(self):
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn("/static/vendor/bootstrap.min.css", body)
        self.assertIn("/static/vendor/bootstrap.bundle.min.js", body)
        self.assertNotIn("cdn.jsdelivr.net/npm/bootstrap", body)
        for asset in ("bootstrap.min.css", "bootstrap.bundle.min.js"):
            response = self.client.get(f"/static/vendor/{asset}")
            self.assertEqual(response.status_code, 200)
            self.assertGreater(len(response.get_data()), 1000)

    def test_favicon_is_served(self):
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_data().startswith(b"\x00\x00\x01\x00"))

    def test_index_uses_request_port(self):
        body = self.client.get("/", base_url="http://localhost:8080").get_data(as_text=True)
        self.assertIn("http://localhost:8080/manifest.json", body)
        self.assertIn(":8080/manifest.json", body)

    def test_dashboard_escapes_html_and_uses_data_actions(self):
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn("function esc(", body)
        self.assertNotIn("onclick=\"authorizeReq", body)
        self.assertNotIn("onclick=\"deleteDir", body)
        self.assertIn('data-action="authorize"', body)
        self.assertIn('data-action="delete"', body)

    def test_subtitle_id_traversal_is_rejected(self):
        response = self.client.get("/subtitles/movie/..%5C..%5Cevil.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"subtitles": []})
        self.assertEqual(self.client.get("/staged").get_json()["pending"], [])

    def test_delete_rejects_root_and_outside_paths(self):
        movies = self.storage / "movies"
        sibling = Path(str(self.storage) + "_evil")
        sibling.mkdir()
        try:
            (sibling / "keep.txt").write_text("x")
            for path in (
                "movies",
                f"../{sibling.name}",
                "movies/../..",
            ):
                with self.subTest(path=path):
                    response = self.client.delete("/directory/" + path)
                    self.assertEqual(response.status_code, 400)
            self.assertTrue(movies.is_dir())
            self.assertTrue((sibling / "keep.txt").is_file())
        finally:
            shutil.rmtree(sibling, ignore_errors=True)

    @unittest.skipUnless(os.name == 'nt', "backslash is a separator only on Windows")
    def test_delete_rejects_windows_backslash_traversal(self):
        sibling = Path(str(self.storage) + "_evil")
        sibling.mkdir()
        try:
            (sibling / "keep.txt").write_text("x")
            response = self.client.delete("/directory/" + f"..\\{sibling.name}")
            self.assertEqual(response.status_code, 400)
            self.assertTrue((sibling / "keep.txt").is_file())
        finally:
            shutil.rmtree(sibling, ignore_errors=True)

    def test_upload_rejects_outside_target_and_duplicates(self):
        fresh = self.storage / "movies" / "tt5555555"
        fresh.mkdir()

        def upload(name, target_dir):
            return self.client.post(
                "/upload",
                data={
                    "file": (io.BytesIO(SUBTITLE_BODY.encode()), name),
                    "target_dir": target_dir,
                },
                content_type="multipart/form-data",
            )

        sibling = Path(str(self.storage) + "_evil")
        sibling.mkdir()
        try:
            self.assertEqual(upload("x.srt", f"../{sibling.name}").status_code, 400)
            self.assertEqual(upload("x.srt", "movies").status_code, 400)
            self.assertEqual(upload("ok.ssa", "movies/tt5555555").status_code, 200)
            self.assertTrue((fresh / "ok.ssa").is_file())
            self.assertEqual(upload("ok.ssa", "movies/tt5555555").status_code, 409)
        finally:
            shutil.rmtree(sibling, ignore_errors=True)

    def test_upload_rejects_duplicate_language(self):
        target = self.storage / "movies" / "tt5555555"
        target.mkdir()

        def upload(name):
            return self.client.post(
                "/upload",
                data={
                    "file": (io.BytesIO(SUBTITLE_BODY.encode()), name),
                    "target_dir": "movies/tt5555555",
                },
                content_type="multipart/form-data",
            )

        self.assertEqual(upload("First.eng.srt").status_code, 200)
        duplicate = upload("Second.eng.srt")
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.get_json()["code"], "duplicate_language")
        self.assertFalse((target / "Second.eng.srt").exists())
        # Untagged files fall back to the default language (eng).
        self.assertEqual(upload("Third.srt").status_code, 409)
        self.assertEqual(upload("Second.ger.srt").status_code, 200)
        same_name = upload("First.eng.srt")
        self.assertEqual(same_name.status_code, 409)
        self.assertEqual(same_name.get_json()["code"], "duplicate_file")

    def test_upload_size_limit(self):
        self.app.config['MAX_CONTENT_LENGTH'] = 100
        response = self.client.post(
            "/upload",
            data={
                "file": (io.BytesIO(b"x" * 500), "big.eng.srt"),
                "target_dir": "movies/tt0133093",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 413)
        self.assertFalse((self.storage / "movies" / "tt0133093" / "big.eng.srt").exists())

    def test_concurrent_requests_create_single_staging_item(self):
        def request_subtitles(_):
            return self.app.test_client().get("/subtitles/movie/tt7777777.json").status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(request_subtitles, range(8)))

        self.assertEqual(statuses, [200] * 8)
        pending = self.client.get("/staged").get_json()["pending"]
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["media_id"], "tt7777777")

    def test_direct_series_without_episode_is_400(self):
        response = self.client.get("/direct_subtitle/series/tt0944947/file.srt")
        self.assertEqual(response.status_code, 400)

    def test_directories_ignores_malformed_series_folder(self):
        bad = self.storage / "series" / "tt1111111" / "foo" / "bar"
        bad.mkdir(parents=True)
        (bad / "x.srt").write_text(SUBTITLE_BODY, encoding="utf-8")

        response = self.client.get("/directories")

        self.assertEqual(response.status_code, 200)
        entry = next(
            d for d in response.get_json()["directories"]
            if d["path"] == "series/tt1111111/foo/bar"
        )
        self.assertNotIn("season", entry)
        self.assertNotIn("episode", entry)

    def test_authorize_all_keeps_failed_items(self):
        self.client.get("/subtitles/movie/tt1111112.json")
        self.client.get("/subtitles/movie/tt1111113.json")
        # A file where the folder should be makes makedirs fail for this item only.
        (self.storage / "movies" / "tt1111112").write_text("not a folder")

        response = self.client.post("/authorize/all")

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["created"], 1)
        self.assertEqual(len(data["failed"]), 1)
        self.assertTrue((self.storage / "movies" / "tt1111113").is_dir())
        pending = self.client.get("/staged").get_json()["pending"]
        self.assertEqual([item["media_id"] for item in pending], ["tt1111112"])

    def test_staging_ttl_expires_old_items(self):
        self.client.get("/subtitles/movie/tt2222222.json")
        staging_list[0]["detected_at"] = int(time.time()) - STAGING_TTL_SECONDS - 1
        self.assertEqual(self.client.get("/staged").get_json()["pending"], [])

    def test_staging_item_is_updated_with_extra(self):
        self.client.get("/subtitles/movie/tt3333333/filename=First.mkv.json")
        self.client.get("/subtitles/movie/tt3333333/filename=Second%20Movie.mkv&videoHash=abc.json")

        pending = self.client.get("/staged").get_json()["pending"]

        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["extra_info"]["filename"], "Second Movie.mkv")
        self.assertEqual(pending[0]["extra_info"]["videoHash"], "abc")

    def test_extra_with_ampersand_in_filename(self):
        self.client.get(
            "/subtitles/series/tt0203259:1:1/"
            "filename=Law%20&%20Order%20Special%20Victims%20Unit%20(1999)%20-%20S01E01%20-%20Payback.mkv"
            "&videoSize=1203986157&videoHash=998033f667653ea8.json"
        )

        pending = self.client.get("/staged").get_json()["pending"]

        self.assertEqual(len(pending), 1)
        extra = pending[0]["extra_info"]
        self.assertEqual(
            extra["filename"],
            "Law & Order Special Victims Unit (1999) - S01E01 - Payback.mkv",
        )
        self.assertEqual(extra["videoSize"], "1203986157")
        self.assertEqual(extra["videoHash"], "998033f667653ea8")
        self.assertEqual(set(extra), {"filename", "videoSize", "videoHash"})

    def test_extra_with_encoded_ampersand(self):
        self.client.get(
            "/subtitles/movie/tt1013752/"
            "filename=Fast%20%26%20Furious%20(2009).mkv&videoHash=abc.json"
        )

        extra = self.client.get("/staged").get_json()["pending"][0]["extra_info"]

        self.assertEqual(extra["filename"], "Fast & Furious (2009).mkv")
        self.assertEqual(extra["videoHash"], "abc")

    def test_staging_grid_shows_cinemeta_title_not_release(self):
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn("stage-title-", body)
        self.assertNotIn("colRelease", body)
        self.assertNotIn("extra.filename", body)
        self.assertNotIn("extra.videoHash", body)

    def test_cancel_staged_item(self):
        self.client.get("/subtitles/movie/tt4444444.json")
        item_id = self.client.get("/staged").get_json()["pending"][0]["id"]

        self.assertEqual(self.client.delete(f"/staged/{item_id}").status_code, 200)
        self.assertEqual(self.client.get("/staged").get_json()["pending"], [])
        self.assertEqual(self.client.delete(f"/staged/{item_id}").status_code, 404)


if __name__ == "__main__":
    unittest.main()

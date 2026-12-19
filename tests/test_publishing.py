import json
import unittest
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9/3.10
    tomllib = None

from slsm.version import __version__

ROOT = Path(__file__).resolve().parents[1]


class PublishingArtifactsTest(unittest.TestCase):
    """Guards the static GitHub Pages site used by the add-on catalog."""

    def load_manifest(self, path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    def test_discovery_manifest_requires_configuration(self):
        manifest = self.load_manifest("manifest.json")
        self.assertEqual(
            manifest["behaviorHints"],
            {"configurable": True, "configurationRequired": True},
        )
        self.assertNotIn("config", manifest)

    def test_pages_manifest_matches_discovery_manifest(self):
        self.assertEqual(
            self.load_manifest("manifest.json"),
            self.load_manifest("pages/manifest.json"),
        )

    def test_manifest_versions_match_package(self):
        self.assertEqual(self.load_manifest("manifest.json")["version"], __version__)
        self.assertEqual(
            self.load_manifest("pages/manifest.json")["version"],
            __version__,
        )

    def test_catalog_signature_is_present(self):
        config = self.load_manifest("manifest.json")["stremioAddonsConfig"]
        self.assertEqual(config["issuer"], "https://stremio-addons.net")
        self.assertTrue(config["signature"].startswith("eyJ"))
        self.assertGreater(len(config["signature"]), 100)

    def test_logo_asset_is_published(self):
        manifest = self.load_manifest("manifest.json")
        self.assertEqual(
            manifest["logo"],
            "https://dennisrosa.github.io/stremio-local-subtitles-manager/img/logo.png",
        )
        logo = ROOT / "img" / "logo.png"
        self.assertTrue(logo.is_file())
        self.assertEqual(logo.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertGreater(logo.stat().st_size, 1000)

    def test_favicon_assets_exist(self):
        for path in ("favicon.ico", "slsm/static/favicon.ico"):
            with self.subTest(path=path):
                icon = ROOT / path
                self.assertTrue(icon.is_file())
                self.assertEqual(icon.read_bytes()[:4], b"\x00\x00\x01\x00")

    def test_configure_portal_exists(self):
        page = ROOT / "configure" / "index.html"
        self.assertTrue(page.is_file())
        html = page.read_text(encoding="utf-8")
        self.assertIn("stremio://", html)
        self.assertIn("http://localhost:3001/manifest.json", html)

    def test_site_root_redirects_to_configure(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("configure/", index)

    @unittest.skipIf(tomllib is None, "tomllib requires Python 3.11+")
    def test_pyproject_metadata(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        project = pyproject["project"]

        self.assertEqual(project["name"], "slsm")
        self.assertEqual(project["dynamic"], ["version"])
        self.assertEqual(project["requires-python"], ">=3.9")
        self.assertEqual(project["license"], "MIT")
        self.assertEqual(
            pyproject["tool"]["setuptools"]["dynamic"]["version"],
            {"attr": "slsm.version.__version__"},
        )
        self.assertEqual(
            project["scripts"],
            {"slsm-server": "slsm.server:main"},
        )
        self.assertIn(
            "templates/*.html",
            pyproject["tool"]["setuptools"]["package-data"]["slsm"],
        )
        self.assertIn(
            "static/*.ico",
            pyproject["tool"]["setuptools"]["package-data"]["slsm"],
        )
        self.assertIn(
            "static/vendor/*.css",
            pyproject["tool"]["setuptools"]["package-data"]["slsm"],
        )
        self.assertIn(
            "static/vendor/*.js",
            pyproject["tool"]["setuptools"]["package-data"]["slsm"],
        )
        self.assertIn(
            "static/vendor/flags/*",
            pyproject["tool"]["setuptools"]["package-data"]["slsm"],
        )
        self.assertIn("Flask>=3.0.0", project["dependencies"])
        self.assertIn("Flask-Cors>=4.0.0", project["dependencies"])
        self.assertFalse((ROOT / "setup.py").exists(), "setup.py was migrated to pyproject.toml")


if __name__ == "__main__":
    unittest.main()

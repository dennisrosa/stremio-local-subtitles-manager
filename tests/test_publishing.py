import json
import unittest
from pathlib import Path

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

    def test_configure_portal_exists(self):
        page = ROOT / "configure" / "index.html"
        self.assertTrue(page.is_file())
        html = page.read_text(encoding="utf-8")
        self.assertIn("stremio://", html)
        self.assertIn("http://localhost:3001/manifest.json", html)

    def test_site_root_redirects_to_configure(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("configure/", index)


if __name__ == "__main__":
    unittest.main()

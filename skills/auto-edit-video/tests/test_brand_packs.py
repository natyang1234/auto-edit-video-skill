from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import theme_packs  # noqa: E402

PALETTE_OK = (Path.home() / ".claude/skills/palette-catalog/fx_theme.py").is_file()


@unittest.skipUnless(PALETTE_OK, "palette-catalog not installed")
class BrandPackTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = theme_packs.INSTANCES, theme_packs.MANIFEST
        instances = self.tmp / "instances"
        instances.mkdir()
        # build() reads the components template from the real instances dir.
        template = self.saved[0] / "style_pack__editorial_paper.json"
        (instances / template.name).write_text(template.read_text("utf-8"), "utf-8")
        theme_packs.INSTANCES = instances
        theme_packs.TEMPLATE = instances / template.name
        theme_packs.MANIFEST = self.tmp / "theme_packs.manifest.json"

    def tearDown(self) -> None:
        theme_packs.INSTANCES, theme_packs.MANIFEST = self.saved
        theme_packs.TEMPLATE = self.saved[0] / "style_pack__editorial_paper.json"

    def test_brand_colour_becomes_readable_caption_pair(self) -> None:
        for colour in ("#C8102E", "#FFD400", "#1E90FF", "#111111", "#F5F5F5"):
            source = theme_packs.brand_source("brandx", colour, name="X")
            entries = theme_packs.build_sources([source])
            self.assertEqual([e["id"] for e in entries], ["theme-brandx-paper", "theme-brandx-navy"])
            for entry in entries:
                pack = json.loads((theme_packs.INSTANCES / entry["file"]).read_text("utf-8"))
                check = theme_packs.caption_contrast(pack)
                self.assertGreaterEqual(check["text_on_outline"], 4.5, (colour, entry["id"], check))
                self.assertGreaterEqual(check["keyword_on_outline"], 3.0, (colour, entry["id"], check))
            self.assertTrue(entries[0]["label"].startswith("品牌 X"))
        manifest = theme_packs.load_manifest()
        self.assertEqual(sorted(e["id"] for e in manifest), ["theme-brandx-navy", "theme-brandx-paper"])

    def test_cli_refuses_builtin_kwons_slug(self) -> None:
        with self.assertRaises(SystemExit):
            theme_packs.main(["brand", "kwons", "--color", "#C8102E"])

    def test_bad_input_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            theme_packs.brand_source("D-Town", "#C8102E")
        with self.assertRaises(SystemExit):
            theme_packs.brand_source("dtown", "red")
        with self.assertRaises(SystemExit):
            theme_packs.brand_source("dtown", "#C8102E", accent="#12")


if __name__ == "__main__":
    unittest.main()

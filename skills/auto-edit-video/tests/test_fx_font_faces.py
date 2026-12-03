"""fx_overlay 字型目錄的多字重 faces（2026-12-04：Studio 字卡用真粗體檔，不再用 Regular 假加粗）。"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import fx_overlay  # noqa: E402


def _sha(b):
    return hashlib.sha256(b).hexdigest()


class FontFacesCatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.skill = self.tmp / "esp"; (self.skill / "menu").mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("x")
        self.fonts = self.tmp / "home" / "Library" / "Fonts"; self.fonts.mkdir(parents=True)
        for n, b in {"P-R.ttf": b"regular", "P-B.ttf": b"bold", "P-I.ttf": b"italic", "P-L.ttf": b"light"}.items():
            (self.fonts / n).write_bytes(b)
        os.symlink(self.fonts / "P-B.ttf", self.fonts / "P-Link.ttf")
        env = mock.patch.dict(os.environ, {"EDIT_STYLE_PROFILES_SKILL_DIR": str(self.skill), "HOME": str(self.tmp / "home")})
        env.start(); self.addCleanup(env.stop)

    def write(self, faces, primary_sha=None):
        entry = {"id": "pop", "family": "Poppins", "file": "P-R.ttf", "sha256": primary_sha or _sha(b"regular"), "faces": faces}
        (self.skill / "menu" / "fonts.json").write_text(json.dumps({"fonts": [entry]}))
        return fx_overlay.fonts_catalog(refresh=True)

    def test_faces_returned_and_mismatch_dropped_alone(self):
        cat = self.write([
            {"weight": 400, "style": "normal", "file": "P-R.ttf", "sha256": _sha(b"regular")},
            {"weight": 700, "style": "normal", "file": "P-B.ttf", "sha256": _sha(b"bold")},
            {"weight": 400, "style": "italic", "file": "P-I.ttf", "sha256": _sha(b"WRONG")},
            {"weight": 300, "style": "normal", "file": "P-L.ttf", "sha256": _sha(b"light")},
            {"weight": 950, "style": "normal", "file": "P-L.ttf", "sha256": _sha(b"light")},
            {"weight": 800, "style": "oblique", "file": "P-L.ttf", "sha256": _sha(b"light")},
            {"weight": 800, "style": "normal", "file": "P-Link.ttf", "sha256": _sha(b"bold")},
            {"weight": 800, "style": "normal", "file": "../P-B.ttf", "sha256": _sha(b"bold")}])
        e = cat["by_id"]["pop"]
        self.assertTrue(e["verified"])
        self.assertEqual(sorted((x["weight"], x["style"]) for x in e["faces"]), [(300, "normal"), (400, "normal"), (700, "normal")])
        ff = fx_overlay.font_files_for({"display": "pop"})
        self.assertEqual(sorted(x["weight"] for x in ff["Poppins"]), [300, 400, 700])
        self.assertTrue(all(Path(x["path"]).parent == self.fonts for x in ff["Poppins"]))

    def test_duplicate_weight_style_dropped(self):
        cat = self.write([
            {"weight": 700, "style": "normal", "file": "P-B.ttf", "sha256": _sha(b"bold")},
            {"weight": 700, "style": "normal", "file": "P-L.ttf", "sha256": _sha(b"light")},
            {"weight": 400, "style": "normal", "file": "P-R.ttf", "sha256": _sha(b"regular")}])
        self.assertEqual([(x["weight"], x["style"]) for x in cat["by_id"]["pop"]["faces"]], [(400, "normal")])

    def test_no_faces_keeps_legacy_path(self):
        self.write([])
        self.assertEqual(fx_overlay.font_files_for({"display": "pop"}), {"Poppins": str(self.fonts / "P-R.ttf")})

    def test_bad_primary_disables_faces(self):
        cat = self.write([{"weight": 700, "style": "normal", "file": "P-B.ttf", "sha256": _sha(b"bold")}], primary_sha=_sha(b"nope"))
        self.assertFalse(cat["by_id"]["pop"]["verified"])
        self.assertEqual(cat["by_id"]["pop"]["faces"], [])
        self.assertEqual(fx_overlay.font_files_for({"display": "pop"}), {})

    def test_face_change_changes_version_and_digest(self):
        faces = [{"weight": 700, "style": "normal", "file": "P-B.ttf", "sha256": _sha(b"bold")}]
        v1 = self.write(faces)["version"]
        state = {"overlays": [{"type": "fx", "id": "a", "font_ids": {"display": "pop"}}]}
        d1 = fx_overlay.fonts_digest_for(state)
        (self.fonts / "P-B.ttf").write_bytes(b"bold-changed")
        cat = fx_overlay.fonts_catalog(refresh=True)
        self.assertNotEqual(v1, cat["version"])
        self.assertEqual(cat["by_id"]["pop"]["faces"], [])
        self.assertNotEqual(d1, fx_overlay.fonts_digest_for(state))

    def test_api_catalog_hides_paths(self):
        self.write([{"weight": 700, "style": "normal", "file": "P-B.ttf", "sha256": _sha(b"bold")}])
        src = (SCRIPTS / "fx_overlay.py").read_text()
        self.assertIn('if k not in {"file_digest", "file", "faces"}', src)


if __name__ == "__main__":
    unittest.main()

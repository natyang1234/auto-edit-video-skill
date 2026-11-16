from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import explainer_check  # noqa: E402


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class ExplainerCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.video = self.tmp / "v.mp4"
        # 0–4 s: still grey frame; at 4 s a white card appears (the keyword's beat).
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=360x640:d=8:r=25",
             "-vf", "drawbox=x=70:y=150:w=220:h=220:color=white:t=fill:enable='gte(t,4)'",
             "-pix_fmt", "yuv420p", str(self.video)], check=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_still_stretch_and_beat_hit(self) -> None:
        out = self.tmp / "qa"
        code = explainer_check.main(["--video", str(self.video), "--out", str(out),
                                     "--keyword", "出現@4.0", "--keyword", "沒事@1.5", "--strict"])
        report = json.loads((out / "report.json").read_text("utf-8"))
        self.assertEqual(code, 1)
        self.assertTrue(report["still_ranges"])
        start, end = report["still_ranges"][0]
        self.assertLessEqual(start, 0.5)
        self.assertGreaterEqual(end, 3.4)
        verdicts = {b["word"]: b["verdict"] for b in report["beats"]}
        self.assertEqual(verdicts["出現"], "卡上")
        self.assertEqual(verdicts["沒事"], "沒變化")
        for name in ("richness", "beats", "small480"):
            self.assertTrue((out / f"{name}.png").is_file())


if __name__ == "__main__":
    unittest.main()

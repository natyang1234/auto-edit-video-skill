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

    def _clip(self, name: str, seconds: str) -> Path:
        path = self.tmp / name
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=gray:s=360x640:d={seconds}:r=25",
                        "-pix_fmt", "yuv420p", str(path)], check=True)
        return path

    def test_one_frame_clip_does_not_crash(self) -> None:
        out = self.tmp / "short"
        code = explainer_check.main(["--video", str(self._clip("one.mp4", "0.04")), "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertTrue((out / "report.json").is_file())

    def test_still_tail_just_over_two_seconds_is_reported(self) -> None:
        out = self.tmp / "tail"
        explainer_check.main(["--video", str(self._clip("still.mp4", "2.4")), "--out", str(out)])
        report = json.loads((out / "report.json").read_text("utf-8"))
        self.assertEqual(len(report["still_ranges"]), 1)

    def test_keyword_past_the_end_is_flagged_not_a_crash(self) -> None:
        out = self.tmp / "late"
        code = explainer_check.main(["--video", str(self.video), "--out", str(out),
                                     "--keyword", "太晚@99", "--strict"])
        report = json.loads((out / "report.json").read_text("utf-8"))
        self.assertEqual(code, 1)
        self.assertEqual(report["beats"][0]["verdict"], "超出片長")

    def test_keyword_inside_last_frame_is_not_out_of_range(self) -> None:
        out = self.tmp / "edge"
        explainer_check.main(["--video", str(self.video), "--out", str(out), "--keyword", "尾@7.98"])
        report = json.loads((out / "report.json").read_text("utf-8"))
        self.assertNotEqual(report["beats"][0]["verdict"], "超出片長")

    def test_transcript_keyword_with_space_matches_split_tokens(self) -> None:
        tr = self.tmp / "tw.json"
        tr.write_text(json.dumps({"words": [{"text": "go", "start": 1.0}, {"text": "new", "start": 3.0},
                                            {"text": "york", "start": 3.5}]}), "utf-8")
        out = self.tmp / "tr"
        explainer_check.main(["--video", str(self.video), "--out", str(out),
                              "--transcript", str(tr), "--keywords", "new york"])
        report = json.loads((out / "report.json").read_text("utf-8"))
        self.assertEqual([(b["word"], b["t"]) for b in report["beats"]], [("newyork", 3.0)])

    def test_unreadable_video_exits_2(self) -> None:
        bad = self.tmp / "bad.mp4"
        bad.write_bytes(b"not a video")
        self.assertEqual(explainer_check.main(["--video", str(bad), "--out", str(self.tmp / "bad")]), 2)


if __name__ == "__main__":
    unittest.main()

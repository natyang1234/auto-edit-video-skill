from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import visual_review as review  # noqa: E402


class VisualReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg and ffprobe are required")
        self.temp = tempfile.TemporaryDirectory(prefix="visual-review-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def _video(self, name: str, source: str, duration: float = 2.0) -> Path:
        path = self.root / name
        graph = (
            f"testsrc=size=160x120:rate=10:duration={duration}"
            if source == "testsrc"
            else f"{source}:s=160x120:r=10:d={duration}"
        )
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
            graph, "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path),
        ], check=True)
        return path

    def test_original_failure_black_frame_is_reported(self) -> None:
        video = self._video("black.mp4", "color=c=black")
        result = review.review(video, self.root / "black-review", times=[0.0, 1.0])
        self.assertEqual(result["status"], "review_required")
        with self.assertRaises(review.VisualReviewError):
            review.review(video, self.root / "black-review", times=[0.0])
        self.assertEqual({item["kind"] for item in result["findings"]}, {"black_frame"})
        self.assertTrue(Path(result["contact_sheet"]).is_file())

    def test_variation_layout_faults_and_recheck(self) -> None:
        video = self._video("bright.mp4", "color=c=white")
        broken = self.root / "broken.json"
        broken.write_text(json.dumps({"placements": [
            {"id": "title", "kind": "caption", "start": 0, "end": 1, "x": 1.1, "y": .5, "width": .3, "height": .2},
            {"id": "card", "kind": "card", "start": 0, "end": 1, "x": .5, "y": .5, "width": .7, "height": .7},
            {"id": "quote", "kind": "caption", "start": 0, "end": 1, "x": .5, "y": .5, "width": .4, "height": .3},
        ]}))
        first = review.review(video, self.root / "one", times=[.5], layout=broken)
        self.assertEqual({item["kind"] for item in first["findings"]}, {"off_frame", "collision"})
        previous = self.root / "one.json"
        previous.write_text(json.dumps(first))
        fixed = self.root / "fixed.json"
        fixed.write_text(json.dumps({"placements": [
            {"id": "title", "kind": "caption", "start": 0, "end": 1, "x": .2, "y": .2, "width": .2, "height": .1},
            {"id": "card", "kind": "card", "start": 0, "end": 1, "x": .8, "y": .8, "width": .2, "height": .1},
            {"id": "quote", "kind": "caption", "start": 0, "end": 1, "x": .5, "y": .5, "width": .1, "height": .1},
        ]}))
        second = review.review(video, self.root / "two", times=[.5], layout=fixed, previous=previous)
        self.assertEqual(second["status"], "pass")
        self.assertEqual(len(second["recheck"]["resolved_ids"]), 2)

    def test_control_without_layout_is_not_claimed_as_layout_pass(self) -> None:
        video = self._video("normal.mp4", "testsrc")
        result = review.review(video, self.root / "normal", times=[.5])
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(result["layout_evidence"], "not_provided")
        self.assertEqual(result["face_occlusion"], "not_checked_requires_human_or_vision_model")
        self.assertEqual(result["findings"], [])

    def test_missing_layout_during_recheck_stays_unverified(self) -> None:
        video = self._video("source.mp4", "color=c=white")
        prior = self.root / "prior.json"
        prior.write_text(json.dumps({"findings": [{
            "id": "layout-problem", "kind": "collision", "evidence": "declared_layout",
        }]}))
        result = review.review(video, self.root / "later", times=[.5], previous=prior)
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(result["recheck"]["unverified_ids"], ["layout-problem"])

    def test_reference_has_same_time_frame_in_contact_evidence(self) -> None:
        candidate = self._video("candidate.mp4", "color=c=white")
        reference = self._video("reference.mp4", "color=c=red")
        result = review.review(candidate, self.root / "paired", times=[.5], reference=reference)
        self.assertTrue(Path(result["frames"][0]["reference_path"]).is_file())
        self.assertTrue(Path(result["contact_sheet"]).is_file())


if __name__ == "__main__":
    unittest.main()

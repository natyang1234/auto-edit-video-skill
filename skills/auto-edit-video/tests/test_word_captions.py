from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import word_captions as wc  # noqa: E402


class WordCaptionTests(unittest.TestCase):
    def write(self, directory: Path, name: str, text: str) -> Path:
        path = directory / name
        path.write_text(text, "utf-8")
        return path

    def test_partial_srt_is_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as directory:
            bad = "1\n00:00:00,000 --> 00:00:01,000\n你好\n\n2\ninvalid\n世界"
            with self.assertRaises(ValueError):
                wc.parse_srt(self.write(Path(directory), "bad.srt", bad))

    def test_whisper_summary_and_pauses(self):
        with tempfile.TemporaryDirectory() as directory:
            payload = {"text": "臺北下雨", "segments": [{"text": "臺北下雨", "words": [
                {"word": "臺北", "start": 0.2, "end": 0.5},
                {"word": "下雨", "start": 0.9, "end": 1.2}]}]}
            words = wc.timed_words(self.write(Path(directory), "asr.json", json.dumps(payload)))
            cue = wc.Cue(0, 1.3, "臺北下雨")
            result, counts = wc.render([cue], words, "follow")
            self.assertEqual(counts, {"timed": 2, "estimated": 0})
            self.assertIn(r"{\k20}{\kf30}臺北{\k40}{\kf30}下雨", result)
            with self.assertRaises(ValueError):
                wc.render([cue], [words[0], wc.TimedToken("下雨", 0.4, 1.2)], "follow")

    def test_real_word_timestamps_follow_preserves_zh_and_punctuation(self) -> None:
        cue = wc.Cue(1.0, 3.0, "臺北，下雨了！")
        words = [wc.TimedToken("臺北", 1.0, 1.4), wc.TimedToken("，", 1.4, 1.5), wc.TimedToken("下雨", 1.5, 1.9), wc.TimedToken("了", 1.9, 2.1), wc.TimedToken("！", 2.1, 2.2)]
        result, counts = wc.render([cue], words, "follow")
        self.assertEqual(counts, {"timed": 5, "estimated": 0})
        self.assertIn(r"{\kf40}臺北{\kf10}，", result)
        self.assertIn(r"{\kf40}下雨", result)

    def test_mismatched_or_missing_timestamps_are_visible_estimates(self) -> None:
        cue = wc.Cue(0.0, 2.0, "我們一起走")
        with self.assertRaisesRegex(ValueError, "no matching word timestamps"):
            wc.render([cue], [wc.TimedToken("我們", 0, 1)], "focus")
        result, counts = wc.render([cue], [wc.TimedToken("我們", 0, 1)], "focus", allow_estimated_draft=True)
        self.assertEqual(counts, {"timed": 0, "estimated": 5})
        self.assertEqual(result.count("Dialogue:"), 6)
        self.assertIn("FocusWord", result)

    def test_english_hyphen_and_negative_control(self) -> None:
        cue = wc.Cue(5.0, 7.0, "I love AI-driven tools, 100% ready.")
        entries = wc.cue_tokens(cue, [wc.TimedToken("I", 5, 5.1), wc.TimedToken("love", 5.4, 5.7), wc.TimedToken("AI-driven", 5.7, 6.1), wc.TimedToken("tools", 6.1, 6.3), wc.TimedToken(",", 6.3, 6.4), wc.TimedToken("100%", 6.4, 6.6), wc.TimedToken("ready", 6.6, 6.8), wc.TimedToken(".", 6.8, 6.9)])
        self.assertEqual([entry.text for entry in entries], ["I", " love", " AI-driven", " tools", ",", " 100%", " ready", "."])
        self.assertFalse(any(entry.estimated for entry in entries))
        self.assertEqual(wc.ass_escape(r"{x}\n"), r"\{x\}\\n")

    def test_focus_keeps_highlight_at_its_original_word_position(self) -> None:
        cue = wc.Cue(1.0, 3.0, "臺北， 下雨了！")
        words = [wc.TimedToken("臺北", 1.0, 1.4), wc.TimedToken("，", 1.4, 1.5), wc.TimedToken("下雨", 2.1, 2.5), wc.TimedToken("了", 2.5, 2.7), wc.TimedToken("！", 2.7, 2.8)]
        result, _ = wc.render([cue], words, "focus")
        # The timed active word is within the original full line, not a second
        # centered, one-word subtitle.  The 0.6s pause survives in its timing.
        self.assertIn(r"{\rFocusWord}臺北{\rFocusBase}，{\rFocusBase} 下雨", result)
        self.assertIn("0:00:02.10,0:00:02.50,FocusWord", result)

    def test_srt_preserves_inline_space_and_rejects_overlapping_cues(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            valid = self.write(directory, "valid.srt", "1\n00:00:00,000 --> 00:00:01,000\nI  love AI!\n")
            self.assertEqual(wc.parse_srt(valid)[0].text, "I  love AI!")
            overlapping = self.write(directory, "bad.srt", "1\n00:00:00,000 --> 00:00:02,000\n第一句\n\n2\n00:00:01,500 --> 00:00:03,000\n第二句\n")
            with self.assertRaisesRegex(ValueError, "overlapping cues"):
                wc.parse_srt(overlapping)

    def test_cli_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            srt = self.write(directory, "input.srt", "1\n00:00:00,000 --> 00:00:01,000\n你好！\n")
            output = directory / "out.ass"
            receipt = directory / "out.json"
            old = sys.argv
            try:
                sys.argv = ["word_captions.py", "--srt", str(srt), "--out", str(output), "--receipt", str(receipt), "--allow-estimated-draft"]
                wc.main()
            finally:
                sys.argv = old
            self.assertTrue(output.read_text("utf-8").startswith("[Script Info]"))
            self.assertEqual(json.loads(receipt.read_text("utf-8"))["estimated"], 3)
            self.assertTrue(json.loads(receipt.read_text("utf-8"))["draft_estimates_allowed"])

    def test_crossing_word_and_existing_output_are_rejected(self) -> None:
        cue = wc.Cue(1.0, 2.0, "你好")
        with self.assertRaisesRegex(ValueError, "partially covered"):
            wc.cue_tokens(cue, [wc.TimedToken("你好", 0.9, 1.4)])

    def test_cli_refuses_overwrite_and_input_output_alias(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            srt = self.write(directory, "input.srt", "1\n00:00:00,000 --> 00:00:01,000\n你好\n")
            output = self.write(directory, "out.ass", "keep")
            for out in (output, srt):
                old = sys.argv
                try:
                    sys.argv = ["word_captions.py", "--srt", str(srt), "--out", str(out)]
                    with self.assertRaises(SystemExit) as error:
                        wc.main()
                    self.assertEqual(error.exception.code, 2)
                finally:
                    sys.argv = old
            self.assertEqual(output.read_text("utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import auto_edit  # noqa: E402


def words(*tokens: str, gap_after: dict[int, float] | None = None) -> list[dict]:
    out, t = [], 0.0
    for i, token in enumerate(tokens):
        out.append({"id": f"w{i}", "text": token, "start": round(t, 3), "end": round(t + 0.2, 3)})
        t += 0.25 + (gap_after or {}).get(i, 0.0)
    return out


class RetakeDetectionTest(unittest.TestCase):
    def test_abandoned_opening_is_proposed_and_later_take_kept(self) -> None:
        w = words("今天", "我們", "來講", "剪", "今天", "我們", "來講", "剪輯", "流程")
        found = auto_edit.find_retake_candidates(w)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["word_ids"], ["w0", "w1", "w2", "w3"])

    def test_parallel_phrasing_with_new_content_is_not_flagged(self) -> None:
        w = words("我們", "可以", "賺錢", "收入", "我們", "可以", "省時間")
        self.assertEqual(auto_edit.find_retake_candidates(w), [])

    def test_unique_word_in_abandoned_tail_blocks_proposal(self) -> None:
        w = words("我們", "今天", "介紹", "產品功能甲", "我們", "今天", "介紹", "產品功能乙")
        self.assertEqual(auto_edit.find_retake_candidates(w), [])

    def test_broken_asr_pieces_never_count_as_a_repeat(self) -> None:
        w = words("我們", "直接", "\ufffd\ufffd", "\ufffd\ufffd", "看")
        self.assertEqual(auto_edit.find_retake_candidates(w), [])
        w = words("雪\ufffd", "雪\ufffd", "啦", "雪\ufffd", "雪\ufffd", "啦")
        self.assertEqual(auto_edit.find_retake_candidates(w), [])

    def test_single_token_repeat_left_to_stutter_rule(self) -> None:
        w = words("我", "我", "喜歡")
        self.assertEqual(auto_edit.find_retake_candidates(w), [])

    def test_restart_too_far_apart_is_ignored(self) -> None:
        w = words("這個", "方法", "很", "好", "這個", "方法", "很", "好", gap_after={3: 7.0})
        self.assertEqual(auto_edit.find_retake_candidates(w), [])

    def test_add_retake_candidates_preselects_delete_and_swallows_inner_stutter(self) -> None:
        w = words("今天", "我們", "我們", "來", "今天", "我們", "來", "講")
        transcript = {"words": w}
        base = auto_edit.analyze_edit_candidates(transcript, [], 0.3)
        self.assertTrue(any(item["type"] == "stutter" for item in base))
        merged = auto_edit.add_retake_candidates(base, transcript)
        types = [item["type"] for item in merged]
        self.assertIn("false_start", types)
        self.assertNotIn("stutter", types)
        retake = next(item for item in merged if item["type"] == "false_start")
        self.assertEqual(retake["default_action"], "delete")
        self.assertEqual(retake["review_status"], "pending")
        self.assertEqual([item["id"] for item in merged], [f"edit-{n:04d}" for n in range(1, len(merged) + 1)])


if __name__ == "__main__":
    unittest.main()

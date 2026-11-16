from __future__ import annotations

import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import fx_overlay  # noqa: E402


def cap(i: int, text: str) -> dict:
    return {"id": f"c{i}", "type": "caption", "visible": True, "start": i * 3.0, "end": i * 3.0 + 3, "text": text}


@unittest.skipUnless(fx_overlay.available() and (fx_overlay.skill_dir() / "tools/fx_recommend.py").is_file(),
                     "edit-style-profiles with fx_recommend not installed")
class MenuContentPlacementTest(unittest.TestCase):
    def test_codes_land_on_matching_captions(self) -> None:
        texts = ["開場", "今天天氣不錯", "我用 Claude 寫腳本", "隨便聊聊", "營收成長到 30 萬", "好", "留言 AI"]
        matched = fx_overlay._content_matched(["I10", "U32"], texts[1:-1])
        self.assertEqual(matched, {1: 1, 0: 3})

    def test_duplicate_code_lands_on_two_captions(self) -> None:
        texts = ["開場", "營收 10 萬", "營收 30 萬", "好", "結尾"]
        state = {"overlays": [cap(i, t) for i, t in enumerate(texts)]}
        overlays, _pack, _w = fx_overlay.plan_from_menu(state, 15.0, ["I10", "I10"])
        self.assertEqual(sorted(o["start"] for o in overlays if o["code"] == "I10"), [3.0, 6.0])

    def test_plan_from_menu_uses_content_and_keeps_every_code(self) -> None:
        texts = ["開場白", "今天天氣不錯", "我用 Claude 寫腳本", "隨便聊聊", "營收成長到 30 萬", "好的", "留言 AI"]
        state = {"overlays": [cap(i, t) for i, t in enumerate(texts)]}
        overlays, _pack, warnings = fx_overlay.plan_from_menu(state, 21.0, ["H1", "I10", "U32", "Z1", "E1"])
        starts = {o["code"]: o["start"] for o in overlays}
        self.assertTrue(any("依字幕內容" in w for w in warnings), warnings)
        self.assertEqual(starts, {"H1": 0.0, "Z1": 3.0, "U32": 6.0, "I10": 12.0, "E1": 18.0})

    def test_no_captions_falls_back_to_even_spread(self) -> None:
        overlays, _pack, warnings = fx_overlay.plan_from_menu({"overlays": []}, 12.0, ["I10", "U32"])
        self.assertEqual(len(overlays), 2)
        self.assertFalse(any("依字幕內容" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()

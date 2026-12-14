from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import timeline_director as director  # noqa: E402


class TimelineDirectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.mp4"
        self.source.write_bytes(b"source")
        self.broll = self.root / "broll.mp4"
        self.broll.write_bytes(b"broll")
        self.bgm = self.root / "bgm.m4a"
        self.bgm.write_bytes(b"bgm")
        self.subtitles = self.root / "captions.ass"
        self.subtitles.write_text(
            "[Script Info]\nPlayResY: 720\n[V4+ Styles]\n"
            "Style: Default,Arial,36,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,10,20,42,1\n",
            encoding="utf-8",
        )

    def test_original_failure_case_is_now_a_explicit_reversible_plan(self) -> None:
        # The former workflow had no natural-language, inspect-before-render edit.
        actions = director.parse_instruction("第12秒放大人物；字幕往上移；背景音樂降低6dB；第8秒到第10秒替換B-roll", 20,
                                              subtitles=self.subtitles, bgm=self.bgm, broll=self.broll)
        self.assertEqual([item["kind"] for item in actions], ["center_zoom", "subtitle_shift_up", "mix_bgm", "replace_broll"])
        self.assertEqual(actions[0]["end"], 14.0)
        self.assertIn("沒有人物追蹤", actions[0]["note"])
        self.assertEqual(actions[1]["target_margin_v"], 114)

    def test_variant_tightens_ranges_and_requires_assets(self) -> None:
        actions = director.parse_instruction("第12秒到第13.5秒放大人物；字幕往上移12%", 20, subtitles=self.subtitles)
        self.assertEqual(actions[0]["start"], 12.0)
        self.assertEqual(actions[0]["end"], 13.5)
        self.assertEqual(actions[1]["fraction"], 0.12)
        with self.assertRaisesRegex(director.TimelineDirectorError, "獨立音軌"):
            director.parse_instruction("背景音樂降低6dB", 20)

    def test_control_rejects_unknown_or_outside_requests(self) -> None:
        for request in ("不要放大", "第12秒放大人物然後調色", "第12秒追蹤人物", "第20秒到第21秒放大人物", "字幕往上移"):
            with self.subTest(request=request):
                with self.assertRaises(director.TimelineDirectorError):
                    director.parse_instruction(request, 20)
        with self.assertRaisesRegex(director.TimelineDirectorError, "一次只能指定一個"):
            director.parse_instruction("第12秒放大人物；第14秒放大人物", 20)

    def test_plan_refuses_mutated_source_or_overwrite(self) -> None:
        with patch.object(director, "ffprobe_media", return_value={"duration": 20.0, "width": 1920, "height": 1080, "has_audio": True}):
            plan = director.make_plan(self.source, "第12秒放大人物")
        plan_path = self.root / "plan.json"
        director.write_plan(plan, plan_path)
        with self.assertRaises(director.TimelineDirectorError):
            director.write_plan(plan, plan_path)
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(director.TimelineDirectorError, "source changed"):
            director.load_plan(plan_path)

    def test_apply_reparses_and_rejects_tampered_actions(self) -> None:
        with patch.object(director, "ffprobe_media", return_value={"duration": 20.0, "width": 1920, "height": 1080, "has_audio": True}):
            plan = director.make_plan(self.source, "第12秒放大人物")
        plan["actions"][0]["scale"] = 9.0
        plan_path = self.root / "tampered.json"
        director.write_plan(plan, plan_path)
        with self.assertRaisesRegex(director.TimelineDirectorError, "do not match"):
            director.load_plan(plan_path)

    def test_render_builds_fixed_frame_video_and_unnormalized_mix(self) -> None:
        actions = director.parse_instruction(
            "第12秒到第14秒放大人物；字幕往上移10%；背景音樂降低6dB；第8秒到第10秒替換B-roll",
            20, subtitles=self.subtitles, bgm=self.bgm, broll=self.broll,
        )
        plan = {"source": {"path": str(self.source), "width": 1920, "height": 1080, "has_audio": True}, "actions": actions}
        output = self.root / "new.mp4"

        def fake_run(command, **_kwargs):
            Path(command[-1]).write_bytes(b"rendered")
            return SimpleNamespace(returncode=0, stderr="")

        with patch.object(director.subprocess, "run", side_effect=fake_run):
            command = director.render(plan, output)
        graph = command[command.index("-filter_complex") + 1]
        self.assertIn("crop=1920:1080", graph)
        self.assertIn("setpts=PTS-STARTPTS+8.0/TB", graph)
        self.assertIn("MarginV=114", graph)
        self.assertIn("normalize=0", graph)

    def test_render_maps_source_video_without_video_filters(self) -> None:
        output = self.root / "audio-only-edit.mp4"
        plan = {"source": {"path": str(self.source), "has_audio": True}, "actions": []}

        def fake_run(command, **_kwargs):
            Path(command[-1]).write_bytes(b"rendered")
            return SimpleNamespace(returncode=0, stderr="")

        with patch.object(director.subprocess, "run", side_effect=fake_run):
            command = director.render(plan, output)
        maps = [command[index + 1] for index, value in enumerate(command) if value == "-map"]
        self.assertIn("0:v:0", maps)
        self.assertNotIn("[0:v]", maps)

    def test_bgm_refuses_source_without_original_audio(self) -> None:
        action = director.parse_instruction("背景音樂降低6dB", 20, bgm=self.bgm)[0]
        plan = {"source": {"path": str(self.source), "has_audio": False}, "actions": [action]}
        with self.assertRaisesRegex(director.TimelineDirectorError, "原片可讀音軌"):
            director.render(plan, self.root / "no-original-audio.mp4")

    def test_render_refuses_existing_output_before_ffmpeg(self) -> None:
        output = self.root / "existing.mp4"
        output.write_bytes(b"keep")
        plan = {"source": {"path": str(self.source)}, "actions": []}
        with self.assertRaisesRegex(director.TimelineDirectorError, "overwrite"):
            director.render(plan, output)


if __name__ == "__main__":
    unittest.main()

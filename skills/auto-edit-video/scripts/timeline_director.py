#!/usr/bin/env python3
"""Make a reviewed, reversible FFmpeg edit plan from a narrow Traditional-Chinese request.

This is intentionally a small bridge between a spoken editing request and a
renderable timeline.  It never edits a project or source file.  A plan is
created first, then explicitly applied to a new output file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA = "timeline-director/1"


class TimelineDirectorError(ValueError):
    """A request is outside this intentionally narrow, auditable interface."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ffmpeg() -> str:
    for candidate in ("/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg", shutil.which("ffmpeg")):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise TimelineDirectorError("ffmpeg is required")


def ffprobe_media(source: Path) -> dict[str, Any]:
    probe = shutil.which("ffprobe")
    if not probe:
        raise TimelineDirectorError("ffprobe is required")
    result = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", str(source)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    try:
        payload = json.loads(result.stdout)
        duration = float(payload["format"]["duration"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise TimelineDirectorError(f"cannot read source duration: {source}") from exc
    if duration <= 0:
        raise TimelineDirectorError("source duration must be positive")
    visual = next((item for item in payload.get("streams", []) if item.get("codec_type") == "video"), None)
    if not visual or not isinstance(visual.get("width"), int) or not isinstance(visual.get("height"), int):
        raise TimelineDirectorError("source must have one readable video stream")
    return {
        "duration": duration,
        "width": visual["width"],
        "height": visual["height"],
        "has_audio": any(item.get("codec_type") == "audio" for item in payload.get("streams", [])),
    }


def _window(start: float, end: float, duration: float) -> dict[str, float]:
    if start < 0 or end <= start or end > duration + 0.001:
        raise TimelineDirectorError(f"requested range {start:g}–{end:g} is outside source duration {duration:.3f}")
    return {"start": round(start, 3), "end": round(end, 3)}


def ass_margin(subtitles: Path) -> tuple[int, int]:
    """Return the authored ASS canvas and default style's vertical margin."""
    play_res_y, default_margin = 1080, 0
    in_styles = False
    for line in subtitles.read_text(encoding="utf-8-sig").splitlines():
        lower = line.strip().lower()
        if lower == "[v4+ styles]":
            in_styles = True
            continue
        if lower.startswith("["):
            in_styles = False
        match = re.fullmatch(r"PlayResY\s*:\s*(\d+)", line.strip(), re.I)
        if match:
            play_res_y = int(match.group(1))
        if in_styles and line.startswith("Style:"):
            parts = [piece.strip() for piece in line[len("Style:"):].split(",")]
            if len(parts) >= 22 and parts[0].lower() == "default":
                default_margin = int(parts[21])
    if play_res_y <= 0 or default_margin < 0:
        raise TimelineDirectorError("ASS subtitle metrics are invalid")
    return play_res_y, default_margin


def parse_instruction(instruction: str, duration: float, *, subtitles: Path | None = None,
                      bgm: Path | None = None, broll: Path | None = None) -> list[dict[str, Any]]:
    """Parse only requests that can be described without inventing an edit."""
    clauses = [re.sub(r"\s+", "", item) for item in re.split(r"[；;]", instruction) if item.strip()]
    if not clauses:
        raise TimelineDirectorError("instruction is empty")
    actions: list[dict[str, Any]] = []
    for text in clauses:
        zoom = re.fullmatch(r"第?(\d+(?:\.\d+)?)秒(?:(?:到|至|-)第?(\d+(?:\.\d+)?)秒)?放大(?:人物|主角)?", text)
        if zoom:
            start = float(zoom.group(1))
            end = float(zoom.group(2)) if zoom.group(2) else start + 2.0
            actions.append({"kind": "center_zoom", **_window(start, end, duration), "scale": 1.15,
                            "note": "中心放大，沒有人物追蹤或臉部辨識"})
            continue
        percent = re.fullmatch(r"字幕(?:往)?上移(?:(\d+(?:\.\d+)?)%)?", text)
        if percent:
            if subtitles is None or not subtitles.is_file():
                raise TimelineDirectorError("字幕上移需要 --subtitles 的 ASS 檔案")
            fraction = float(percent.group(1)) / 100 if percent.group(1) else 0.10
            if not 0 < fraction <= 0.4:
                raise TimelineDirectorError("字幕上移範圍必須介於 0–40%")
            play_res_y, base_margin = ass_margin(subtitles)
            actions.append({"kind": "subtitle_shift_up", "fraction": fraction,
                            "subtitle": str(subtitles.resolve()), "sha256": sha256(subtitles),
                            "play_res_y": play_res_y, "base_margin_v": base_margin,
                            "target_margin_v": base_margin + round(play_res_y * fraction),
                            "note": "以 ASS 原 MarginV 為基礎上移，原影片既有燒錄字幕無法分離移動"})
            continue
        volume = re.fullmatch(r"背景音樂降低(\d+(?:\.\d+)?)(?:dB|分貝)", text, re.I)
        if volume:
            if bgm is None or not bgm.is_file():
                raise TimelineDirectorError("背景音樂降音量需要 --bgm 的獨立音軌")
            decibels = float(volume.group(1))
            if not 0 < decibels <= 30:
                raise TimelineDirectorError("背景音樂降低範圍必須介於 0–30 dB")
            actions.append({"kind": "mix_bgm", "gain_db": -decibels, "bgm": str(bgm.resolve()),
                            "sha256": sha256(bgm), "note": "僅處理獨立提供的背景音樂，不能從已混音影片分離音樂"})
            continue
        broll_match = re.fullmatch(r"第?(\d+(?:\.\d+)?)秒(?:到|至|-)第?(\d+(?:\.\d+)?)秒替換(?:成)?B-?roll", text, re.I)
        if broll_match:
            if broll is None or not broll.is_file():
                raise TimelineDirectorError("替換 B-roll 需要 --broll 的來源影片")
            actions.append({"kind": "replace_broll", **_window(float(broll_match.group(1)), float(broll_match.group(2)), duration),
                            "broll": str(broll.resolve()), "sha256": sha256(broll),
                            "note": "B-roll 從替換起點播放，裁切填滿原畫幅並保留原影片音軌"})
            continue
        raise TimelineDirectorError(f"不支援或不完整的子句：{text}")
    if len({action["kind"] for action in actions}) != len(actions):
        raise TimelineDirectorError("同一種編修一次只能指定一個，請先分開審核")
    return actions


def make_plan(source: Path, instruction: str, *, subtitles: Path | None = None,
              bgm: Path | None = None, broll: Path | None = None) -> dict[str, Any]:
    source = source.resolve()
    if not source.is_file():
        raise TimelineDirectorError(f"source file is missing: {source}")
    media = ffprobe_media(source)
    duration = media["duration"]
    return {
        "schema": SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "instruction": instruction,
        "source": {"path": str(source), "sha256": sha256(source), "duration": round(duration, 3),
                   "width": media["width"], "height": media["height"], "has_audio": media["has_audio"]},
        "actions": parse_instruction(instruction, duration, subtitles=subtitles, bgm=bgm, broll=broll),
        "approval": {"status": "pending", "note": "Inspect this plan. --apply writes only a new output."},
    }


def write_plan(plan: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    except FileExistsError as exc:
        raise TimelineDirectorError(f"refusing to overwrite existing plan: {path}") from exc


def load_plan(path: Path) -> dict[str, Any]:
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TimelineDirectorError(f"cannot read plan: {path}") from exc
    if plan.get("schema") != SCHEMA or not isinstance(plan.get("actions"), list):
        raise TimelineDirectorError("plan schema is unsupported")
    source = plan.get("source") or {}
    source_path = Path(str(source.get("path") or ""))
    if not source_path.is_file() or sha256(source_path) != source.get("sha256"):
        raise TimelineDirectorError("source changed since plan creation; make a new plan")
    for action in plan["actions"]:
        for key in ("subtitle", "bgm", "broll"):
            if key in action:
                resource = Path(action[key])
                if not resource.is_file() or sha256(resource) != action.get("sha256"):
                    raise TimelineDirectorError(f"{key} changed since plan creation; make a new plan")
    source_duration = float(source.get("duration") or 0)
    expected = parse_instruction(
        str(plan.get("instruction") or ""), source_duration,
        subtitles=next((Path(item["subtitle"]) for item in plan["actions"] if item["kind"] == "subtitle_shift_up"), None),
        bgm=next((Path(item["bgm"]) for item in plan["actions"] if item["kind"] == "mix_bgm"), None),
        broll=next((Path(item["broll"]) for item in plan["actions"] if item["kind"] == "replace_broll"), None),
    )
    if expected != plan["actions"]:
        raise TimelineDirectorError("plan actions do not match its instruction; make a new plan")
    return plan


def _escape_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def render(plan: dict[str, Any], output: Path) -> list[str]:
    """Render a new MP4. This function deliberately refuses all overwrite paths."""
    output = output.resolve()
    if output.exists():
        raise TimelineDirectorError(f"refusing to overwrite existing output: {output}")
    source = Path(plan["source"]["path"])
    actions = plan["actions"]
    command = [ffmpeg(), "-hide_banner", "-n", "-i", str(source)]
    inputs = 1
    broll_action = next((a for a in actions if a["kind"] == "replace_broll"), None)
    bgm_action = next((a for a in actions if a["kind"] == "mix_bgm"), None)
    if broll_action:
        command.extend(["-stream_loop", "-1", "-i", broll_action["broll"]])
        broll_index = inputs
        inputs += 1
    else:
        broll_index = None
    if bgm_action:
        command.extend(["-stream_loop", "-1", "-i", bgm_action["bgm"]])
        bgm_index = inputs
    else:
        bgm_index = None

    filters: list[str] = []
    video: str | None = None
    zoom_action = next((a for a in actions if a["kind"] == "center_zoom"), None)
    if zoom_action:
        start, end, scale = zoom_action["start"], zoom_action["end"], zoom_action["scale"]
        expr = f"if(between(t\\,{start}\\,{end})\\,{scale}\\,1)"
        width, height = int(plan["source"]["width"]), int(plan["source"]["height"])
        filters.append(f"[0:v]scale=w=trunc({width}*{expr}/2)*2:h=trunc({height}*{expr}/2)*2:eval=frame,crop={width}:{height}:(in_w-out_w)/2:(in_h-out_h)/2[vzoom]")
        video = "vzoom"
    if broll_action:
        start, end = broll_action["start"], broll_action["end"]
        width, height = int(plan["source"]["width"]), int(plan["source"]["height"])
        base = video or "0:v"
        filters.append(f"[{broll_index}:v]trim=duration={end - start},setpts=PTS-STARTPTS+{start}/TB,scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1[vbroll]")
        filters.append(f"[{base}][vbroll]overlay=0:0:enable='between(t\\,{start}\\,{end})'[vreplace]")
        video = "vreplace"
    subtitle_action = next((a for a in actions if a["kind"] == "subtitle_shift_up"), None)
    if subtitle_action:
        margin = int(subtitle_action["target_margin_v"])
        filters.append(f"[{video or '0:v'}]subtitles='{_escape_filter_path(Path(subtitle_action['subtitle']))}':force_style='Alignment=2,MarginV={margin}'[vsubtitle]")
        video = "vsubtitle"
    audio = "0:a?"
    if bgm_action:
        gain = bgm_action["gain_db"]
        filters.append(f"[{bgm_index}:a]volume={gain}dB[bgm]")
        if not plan["source"].get("has_audio"):
            raise TimelineDirectorError("背景音樂混音需要原片可讀音軌")
        filters.append(f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
        audio = "aout"
    if filters:
        command.extend(["-filter_complex", ";".join(filters)])
    command.extend(["-map", f"[{video}]" if video else "0:v:0", "-map", f"[{audio}]" if audio != "0:a?" else "0:a?"])
    command.extend(["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)])
    result = subprocess.run(command, capture_output=True, text=True, timeout=900)
    if result.returncode != 0:
        raise TimelineDirectorError((result.stderr or "ffmpeg render failed")[-1600:])
    if not output.is_file() or output.stat().st_size == 0:
        raise TimelineDirectorError("renderer reported success without an output")
    return command


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="source MP4 for a new plan")
    parser.add_argument("--instruction", help="narrow Traditional-Chinese edit request")
    parser.add_argument("--subtitles", type=Path)
    parser.add_argument("--bgm", type=Path)
    parser.add_argument("--broll", type=Path)
    parser.add_argument("--plan", type=Path, required=True, help="new plan path, or existing plan with --apply")
    parser.add_argument("--apply", action="store_true", help="render an existing reviewed plan")
    parser.add_argument("--output", type=Path, help="new MP4 path required with --apply")
    args = parser.parse_args(argv)
    try:
        if args.apply:
            if args.input or args.instruction or args.subtitles or args.bgm or args.broll or not args.output:
                raise TimelineDirectorError("--apply accepts only --plan and --output")
            plan = load_plan(args.plan)
            render(plan, args.output)
            print(json.dumps({"status": "rendered", "plan": str(args.plan), "output": str(args.output.resolve())}, ensure_ascii=False))
            return 0
        if not args.input or not args.instruction:
            raise TimelineDirectorError("--input and --instruction are required when creating a plan")
        plan = make_plan(args.input, args.instruction, subtitles=args.subtitles, bgm=args.bgm, broll=args.broll)
        write_plan(plan, args.plan)
        print(json.dumps({"status": "planned", "plan": str(args.plan.resolve()), "actions": plan["actions"]}, ensure_ascii=False))
        return 0
    except TimelineDirectorError as exc:
        print(f"timeline-director: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

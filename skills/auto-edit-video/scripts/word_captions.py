#!/usr/bin/env python3
"""Create optional word-following ASS subtitles from SRT and word timestamps.

The normal caption compositor remains the default.  This utility is for a
reviewed export that needs word-level motion.  It never edits a project or an
existing caption artifact.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


SRT_BLOCK = re.compile(
    r"(?:^|\n)\s*\d+\s*\n"
    r"(?P<start>\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*"
    r"(?P<end>\d{2}:\d{2}:\d{2}[,.]\d{3})\s*\n"
    r"(?P<text>.*?)(?=\n\s*\n|\Z)",
    re.DOTALL,
)
TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’_-]*(?:\.[A-Za-z0-9]+)*|[\u3400-\u9fff]|[^\s]")
ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Follow,Taipei Sans TC Beta,66,&H00F8F5F0,&H004A4137,&H9A16120E,&H00000000,1,0,0,0,100,100,1,0,1,3,1,2,70,70,180,1
Style: FocusBase,Taipei Sans TC Beta,66,&H00968E85,&H00968E85,&H9A16120E,&H00000000,1,0,0,0,100,100,1,0,1,3,1,2,70,70,180,1
Style: FocusWord,Taipei Sans TC Beta,66,&H00FFF4D7,&H00FFF4D7,&H9A16120E,&H00000000,1,0,0,0,100,100,1,0,1,3,1,2,70,70,180,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TimedToken:
    text: str
    start: float
    end: float
    estimated: bool = False


def timestamp(value: str) -> float:
    hours, minutes, seconds = value.replace(",", ".").split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def ass_time(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, remaining = divmod(centiseconds, 360000)
    minutes, remaining = divmod(remaining, 6000)
    return f"{hours}:{minutes:02d}:{remaining // 100:02d}.{remaining % 100:02d}"


def ass_escape(value: str) -> str:
    return value.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")


def parse_srt(path: Path) -> list[Cue]:
    text = path.read_text("utf-8-sig").replace("\r\n", "\n")
    # Keep visual whitespace in the source cue.  Matching ignores whitespace,
    # but ASS output must retain it (and turns a source line break into \N).
    cues = []
    for block in re.split(r"\n[ \t]*\n+", text.strip()):
        match = SRT_BLOCK.fullmatch(block.strip())
        if not match or not match["text"].strip() or "-->" in match["text"]:
            raise ValueError("Incomplete or malformed SRT cue")
        cues.append(Cue(timestamp(match["start"]), timestamp(match["end"]), match["text"].strip()))
    if not cues:
        raise ValueError("SRT has no valid cues")
    if any(cue.end <= cue.start for cue in cues):
        raise ValueError("SRT has a non-positive cue duration")
    if any(next_cue.start < cue.end for cue, next_cue in zip(cues, cues[1:])):
        raise ValueError("SRT has overlapping cues")
    return cues


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def _word_rows(payload: Any) -> Iterable[dict[str, Any]]:
    if isinstance(payload, list):
        for row in payload:
            yield from _word_rows(row)
    elif isinstance(payload, dict):
        if "words" in payload:
            yield from _word_rows(payload["words"])
        elif "segments" in payload:
            yield from _word_rows(payload["segments"])
        elif any(key in payload for key in ("word", "text", "token")):
            yield payload



def timed_words(path: Path | None) -> list[TimedToken]:
    if path is None:
        return []
    payload = json.loads(path.read_text("utf-8"))
    answer = []
    for row in _word_rows(payload):
        text = str(row.get("word", row.get("text", row.get("token", "")))).strip()
        start, end = row.get("start"), row.get("end")
        if not text or not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            continue
        answer.append(TimedToken(text, float(start), float(end)))
    return sorted(answer, key=lambda word: (word.start, word.end))


def _normalise(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def _cue_spans(cue: Cue, words: list[TimedToken]) -> list[TimedToken] | None:
    """Map true ASR words onto the exact cue spelling, including whitespace.

    A timestamp belongs to the ASR word exactly as emitted.  This deliberately
    does not turn a timed word such as ``臺北`` into two invented word times.
    """
    overlaps = [word for word in words if word.start < cue.end and word.end > cue.start]
    if any(word.start < cue.start or word.end > cue.end for word in overlaps):
        raise ValueError(f"cue {ass_time(cue.start)}–{ass_time(cue.end)} is partially covered by a word timestamp")
    if any(a.end > b.start for a, b in zip(overlaps, overlaps[1:])):
        raise ValueError("Overlapping word timestamps")
    source = cue.text
    cursor = 0
    output: list[TimedToken] = []
    for word in overlaps:
        start = cursor
        while cursor < len(source) and source[cursor].isspace():
            cursor += 1
        expected = _normalise(word.text)
        end = cursor
        actual = ""
        while end < len(source) and len(actual) < len(expected):
            if not source[end].isspace():
                actual += source[end].casefold()
            end += 1
        if actual != expected:
            return None
        output.append(TimedToken(source[start:end], word.start, word.end))
        cursor = end
    if output and _normalise(source[cursor:]) == "" and _normalise("".join(word.text for word in output)) == _normalise(source):
        return output
    return None


def _estimated_tokens(cue: Cue) -> list[TimedToken]:
    matches = list(TOKEN_RE.finditer(cue.text))
    duration = (cue.end - cue.start) / max(len(matches), 1)
    result = []
    cursor = 0
    for index, match in enumerate(matches):
        # Retain the exact in-line whitespace before every displayed token.
        result.append(TimedToken(cue.text[cursor:match.end()], cue.start + index * duration, cue.start + (index + 1) * duration, True))
        cursor = match.end()
    return result


def cue_tokens(cue: Cue, words: list[TimedToken], *, allow_estimated_draft: bool = False) -> list[TimedToken]:
    matched = _cue_spans(cue, words)
    if matched is not None:
        return matched
    if not allow_estimated_draft:
        raise ValueError(
            f"cue {ass_time(cue.start)}–{ass_time(cue.end)} has no matching word timestamps; "
            "use sentence-level captions or pass --allow-estimated-draft for a clearly marked draft"
        )
    return _estimated_tokens(cue)


def follow_text(items: list[TimedToken], start: float) -> str:
    answer = []
    cursor = round(start * 100)
    for item in items:
        onset, end = round(item.start * 100), round(item.end * 100)
        if onset > cursor:
            answer.append(r"{\k" + str(onset - cursor) + "}")
        length = max(1, end - onset)
        cursor = end
        answer.append(r"{\kf" + str(length) + "}" + ass_escape(item.text))
    return "".join(answer)


def focus_text(items: list[TimedToken], active: int) -> str:
    return "".join((r"{\rFocusWord}" if index == active else r"{\rFocusBase}") + ass_escape(item.text) for index, item in enumerate(items))


def render(
    cues: list[Cue], words: list[TimedToken], mode: str, *, allow_estimated_draft: bool = False,
) -> tuple[str, dict[str, int]]:
    lines = [ASS_HEADER]
    counts = {"timed": 0, "estimated": 0}
    for cue in cues:
        entries = cue_tokens(cue, words, allow_estimated_draft=allow_estimated_draft)
        for entry in entries:
            counts["estimated" if entry.estimated else "timed"] += 1
        if mode == "follow":
            lines.append(f"Dialogue: 0,{ass_time(cue.start)},{ass_time(cue.end)},Follow,,0,0,0,,{follow_text(entries, cue.start)}")
        else:
            lines.append(f"Dialogue: 0,{ass_time(cue.start)},{ass_time(cue.end)},FocusBase,,0,0,0,,{focus_text(entries, -1)}")
            for index, entry in enumerate(entries):
                lines.append(f"Dialogue: 1,{ass_time(entry.start)},{ass_time(entry.end)},FocusWord,,0,0,0,,{focus_text(entries, index)}")
    return "\n".join(lines) + "\n", counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Create optional word-following ASS captions from SRT.")
    parser.add_argument("--srt", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--words", type=Path, help="JSON word timestamps. Required for word-level output.")
    parser.add_argument("--mode", choices=("follow", "focus"), default="follow")
    parser.add_argument("--receipt", type=Path, help="Write timestamp provenance counts as JSON.")
    parser.add_argument("--allow-estimated-draft", action="store_true", help="Allow sentence timing to be split into estimated word timings. Draft only.")
    args = parser.parse_args()
    if args.srt.resolve() == args.out.resolve():
        parser.error("--out must not overwrite --srt")
    if args.receipt and args.receipt.resolve() in {args.srt.resolve(), args.out.resolve()}:
        parser.error("--receipt must not overwrite --srt or --out")
    if args.out.exists():
        parser.error("--out already exists; choose a new output path")
    if args.receipt and args.receipt.exists():
        parser.error("--receipt already exists; choose a new receipt path")
    result, counts = render(
        parse_srt(args.srt), timed_words(args.words), args.mode,
        allow_estimated_draft=args.allow_estimated_draft,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(result, "utf-8")
    if args.receipt:
        args.receipt.write_text(json.dumps({"mode": args.mode, **counts, "word_timestamps": bool(args.words), "draft_estimates_allowed": args.allow_estimated_draft}, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"{args.out} timed={counts['timed']} estimated={counts['estimated']} mode={args.mode}")


if __name__ == "__main__":
    main()

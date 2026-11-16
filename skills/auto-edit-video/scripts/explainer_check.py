#!/usr/bin/env python3
"""Pre-delivery check sheets for explainer / kinetic videos (three images + report).

  explainer_check.py --video renders/final.mp4 --out qa/explainer-check \
      [--state working/editor_state.json] [--keyword 雪茄@4.0 ...] \
      [--transcript working/transcript_words.json --keywords 雪茄,香菸] \
      [--caption-band 0.22] [--strict]

1. richness.png   one frame every 2.5 s; cells inside a still stretch get a red frame.
                  Stillness is measured every 0.5 s on the picture above the caption band
                  (captions changing do not count as motion); a stretch still for more than
                  2 s is listed so a secondary motion can be added there.
2. beats.png      for every keyword: the frame 0.1 s before it is spoken and 0.35 s after.
                  "on beat" = little change just before, a clear change by +0.35 s.
3. small480.png   keyword frames (or the 2.5 s samples) scaled to 480 px wide, to eyeball
                  whether captions and keywords still read on a phone.
report.json       numbers behind the three sheets. --strict exits 1 when anything is flagged.

Distilled from chuspeeism/dashi-animationstyle (MIT): richness, beat-hit and 480-wide checks.
Needs ffmpeg/ffprobe, numpy and Pillow. Read-only on the video.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ANALYSIS_W = 270
STEP_S = 0.5
SHEET_STEP_S = 2.5
STILL_MAX_S = 2.0
STILL_DIFF = 1.2      # mean abs grey difference (0–255) below this = no visible motion
HIT_DIFF = 4.0        # change by +0.35 s must reach this
BEFORE_RATIO = 0.5    # change just before the word must stay under half the hit change
PRE_S, POST_S = 0.1, 0.35


def probe(video: Path) -> tuple[float, int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration", "-of", "json", str(video)],
        capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    st = d["streams"][0]
    return float(d["format"]["duration"]), int(st["width"]), int(st["height"])


def grey_at(video: Path, t: float, w: int, h: int) -> np.ndarray:
    """One grey frame at time t, scaled to ANALYSIS_W wide."""
    sh = max(2, round(h * ANALYSIS_W / w / 2) * 2)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", str(video), "-frames:v", "1",
         "-vf", f"scale={ANALYSIS_W}:{sh},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True).stdout
    if len(raw) < ANALYSIS_W * sh:
        return np.zeros((sh, ANALYSIS_W), dtype=np.float32)
    return np.frombuffer(raw[: ANALYSIS_W * sh], dtype=np.uint8).reshape(sh, ANALYSIS_W).astype(np.float32)


def rgb_at(video: Path, t: float, width: int) -> Image.Image:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", str(video), "-frames:v", "1",
         "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
        capture_output=True, check=True).stdout
    from io import BytesIO
    return Image.open(BytesIO(raw)).convert("RGB")


def diff(a: np.ndarray, b: np.ndarray, band: float) -> float:
    keep = int(a.shape[0] * (1.0 - band))
    return float(np.abs(a[:keep] - b[:keep]).mean())


def still_ranges(times: list[float], diffs: list[float]) -> list[tuple[float, float]]:
    """diffs[i] = change between times[i] and times[i+1]."""
    ranges, start = [], None
    for i, d in enumerate(diffs):
        if d < STILL_DIFF:
            start = times[i] if start is None else start
        else:
            if start is not None and times[i] - start > STILL_MAX_S:
                ranges.append((start, times[i]))
            start = None
    if start is not None and times[-1] - start > STILL_MAX_S:
        ranges.append((start, times[-1]))
    return ranges


def keywords_from(args: argparse.Namespace) -> list[tuple[str, float]]:
    found: list[tuple[str, float]] = []
    for item in args.keyword or []:
        word, _, sec = item.rpartition("@")
        found.append((word or item, float(sec)))
    if args.state:
        state = json.loads(Path(args.state).read_text("utf-8"))
        for o in state.get("overlays", []):
            if o.get("type") in {"emphasis", "title", "card"} and o.get("visible", True) and o.get("text"):
                found.append((str(o["text"])[:16], float(o.get("start", 0))))
    if args.transcript and args.keywords:
        words = [w for w in json.loads(Path(args.transcript).read_text("utf-8")).get("words", []) if isinstance(w, dict)]
        for kw in [k.strip() for k in args.keywords.split(",") if k.strip()]:
            text = ""
            spans = []
            for w in words:
                spans.append((len(text), float(w["start"])))
                text += str(w.get("text", ""))
            pos = text.find(kw)
            while pos != -1:
                start = max(s for off, s in spans if off <= pos)
                found.append((kw, start))
                pos = text.find(kw, pos + len(kw))
    seen, out = set(), []
    for word, t in sorted(found, key=lambda x: x[1]):
        key = (word, round(t, 1))
        if key not in seen:
            seen.add(key)
            out.append((word, t))
    return out


def font(size: int):
    for path in ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc",
                 "/System/Library/Fonts/Hiragino Sans GB.ttc"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def sheet(cells: list[tuple[Image.Image, str, bool]], cols: int, path: Path, title: str) -> None:
    if not cells:
        Image.new("RGB", (480, 80), "white").save(path)
        return
    cw, ch = cells[0][0].size
    rows = (len(cells) + cols - 1) // cols
    pad, label = 8, 26
    img = Image.new("RGB", (cols * (cw + pad) + pad, 40 + rows * (ch + label + pad) + pad), "white")
    d = ImageDraw.Draw(img)
    d.text((pad, 8), title, fill="black", font=font(18))
    for i, (cell, text, flag) in enumerate(cells):
        x = pad + (i % cols) * (cw + pad)
        y = 40 + (i // cols) * (ch + label + pad)
        img.paste(cell, (x, y))
        if flag:
            d.rectangle([x - 3, y - 3, x + cw + 2, y + ch + 2], outline="#d62728", width=4)
        d.text((x, y + ch + 4), text, fill="#d62728" if flag else "black", font=font(15))
    img.save(path)


def run(args: argparse.Namespace) -> dict[str, Any]:
    video = Path(args.video)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    duration, w, h = probe(video)
    band = args.caption_band

    # 1. richness
    times = [round(i * STEP_S, 3) for i in range(int(duration / STEP_S) + 1) if i * STEP_S < duration - 0.05]
    greys = [grey_at(video, t, w, h) for t in times]
    diffs = [diff(a, b, band) for a, b in zip(greys, greys[1:])]
    still = still_ranges(times, diffs)
    cell_w = 160
    cells = []
    t = 0.0
    while t < duration - 0.05:
        flag = any(a <= t <= b for a, b in still)
        cells.append((rgb_at(video, t, cell_w), f"{t:.1f}s" + (" 靜止" if flag else ""), flag))
        t += SHEET_STEP_S
    sheet(cells, 6, out / "richness.png", f"①豐富度：每 {SHEET_STEP_S}s 一格；紅框＝超過 {STILL_MAX_S:.0f}s 沒有動作（字幕帶不算）")

    # 2. beats
    kws = keywords_from(args)
    beats, bcells = [], []
    for word, t in kws:
        g_prev = grey_at(video, t - PRE_S - 0.2, w, h)
        g_pre = grey_at(video, t - PRE_S, w, h)
        g_post = grey_at(video, min(t + POST_S, duration - 0.05), w, h)
        before = diff(g_prev, g_pre, band)
        change = diff(g_pre, g_post, band)
        hit = change >= HIT_DIFF and before < change * BEFORE_RATIO
        if hit:
            verdict = "卡上"
        elif before >= HIT_DIFF and before >= change:
            verdict = "提早"        # the big change already happened before the word
        elif change >= HIT_DIFF:
            verdict = "前後都在動"   # constant motion (e.g. presenter moving): cannot tell, look at the pair
        else:
            verdict = "沒變化"       # nothing new appears when the word is spoken
        beats.append({"word": word, "t": round(t, 2), "before": round(before, 2), "change": round(change, 2), "verdict": verdict})
        bcells.append((rgb_at(video, t - PRE_S, cell_w), f"{word} −0.1s", False))
        bcells.append((rgb_at(video, min(t + POST_S, duration - 0.05), cell_w), f"+0.35s {verdict}",
                       verdict in ("沒變化", "提早")))
    sheet(bcells, 6, out / "beats.png", "②卡點：每個關鍵詞前 0.1s／後 0.35s；紅框＝沒卡上（沒變化或提早）")

    # 3. 480 wide
    sample = [t for _, t in kws] or [c for c in np.arange(0, duration - 0.05, SHEET_STEP_S)]
    small = [(rgb_at(video, float(t), 480), f"{float(t):.1f}s", False) for t in sample[:8]]
    sheet(small, 4 if w < h else 2, out / "small480.png", "③縮到 480 寬：字幕和關鍵字要一眼讀得到（人工看）")

    report = {
        "video": str(video), "duration_s": round(duration, 2), "size": [w, h], "caption_band": band,
        "still_ranges": [[round(a, 2), round(b, 2)] for a, b in still],
        "beats": beats,
        "beats_missed": [b for b in beats if b["verdict"] in ("沒變化", "提早")],
        "beats_unclear": [b for b in beats if b["verdict"] == "前後都在動"],
        "keywords_source": "none" if not kws else "given",
        "images": {k: str(out / f"{k}.png") for k in ("richness", "beats", "small480")},
        "thresholds": {"still_diff": STILL_DIFF, "still_max_s": STILL_MAX_S, "hit_diff": HIT_DIFF,
                       "before_ratio": BEFORE_RATIO, "pre_s": PRE_S, "post_s": POST_S},
    }
    if not kws:
        report["warning"] = "沒有關鍵詞（--state／--keyword／--transcript＋--keywords），卡點圖是空的"
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--state", help="editor_state.json; emphasis/title/card overlays become keywords")
    ap.add_argument("--keyword", action="append", help="詞@秒，可重複")
    ap.add_argument("--transcript", help="transcript_words.json of the FINAL cut")
    ap.add_argument("--keywords", help="逗號分隔，配 --transcript 找開口時間")
    ap.add_argument("--caption-band", type=float, default=0.22, help="底部字幕帶占畫面高度比例（不算動作）")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    report = run(args)
    print(json.dumps({k: report[k] for k in ("still_ranges", "beats_missed", "images")}, ensure_ascii=False))
    flagged = bool(report["still_ranges"] or report["beats_missed"])
    return 1 if (args.strict and flagged) else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Evidence-backed visual review for a rendered local video.

This tool deliberately does not identify faces or decide whether a caption
obscures a person.  It extracts the frames that a reviewer or a vision model
must inspect and reports the deterministic faults it can prove: black frames,
declared off-frame overlays, and declared overlay collisions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageStat

import visual_collision


BLACK_MEAN_MAX = 8.0
BLACK_DARK_SHARE_MIN = 0.985


class VisualReviewError(ValueError):
    """Raised for a source that cannot produce auditable visual evidence."""


def _tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise VisualReviewError(f"required media tool is unavailable: {name}")
    return found


def _run(command: list[str], *, timeout: int = 90) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(command, capture_output=True, timeout=timeout)
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace")[-600:]
        raise VisualReviewError(f"media command failed: {detail}")
    return result


def _finite(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise VisualReviewError(f"{label} must be a number") from exc
    if not math.isfinite(number):
        raise VisualReviewError(f"{label} must be finite")
    return number


def video_info(video: Path) -> dict[str, Any]:
    """Return only stream facts needed to bind evidence to this render."""
    if not video.is_file():
        raise VisualReviewError(f"rendered video is missing: {video}")
    result = _run([
        _tool("ffprobe"), "-v", "error", "-select_streams", "v:0",
        "-show_entries", "format=duration:stream=width,height,avg_frame_rate",
        "-of", "json", str(video),
    ], timeout=30)
    try:
        payload = json.loads(result.stdout)
        stream = payload["streams"][0]
        duration = _finite(payload["format"]["duration"], "duration")
        width, height = int(stream["width"]), int(stream["height"])
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise VisualReviewError("video has no measurable visual stream") from exc
    if duration <= 0 or width <= 0 or height <= 0:
        raise VisualReviewError("video dimensions and duration must be positive")
    return {
        "duration_s": round(duration, 3), "width": width, "height": height,
        "sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
    }


def sample_times(duration: float, interval: float = 2.0, requested: list[float] | None = None) -> list[float]:
    """Choose deterministic evidence times, including the last visible frame."""
    duration = _finite(duration, "duration")
    if duration <= 0:
        raise VisualReviewError("duration must be positive")
    if requested is not None:
        values = [_finite(value, "sample time") for value in requested]
        if any(value < 0 or value >= duration for value in values):
            raise VisualReviewError("sample times must be inside the video duration")
        return sorted(set(round(value, 3) for value in values))
    interval = _finite(interval, "interval")
    if interval <= 0:
        raise VisualReviewError("interval must be positive")
    values = [round(index * interval, 3) for index in range(int(duration // interval) + 1)]
    last = round(max(0.0, duration - min(0.1, duration / 10)), 3)
    if last not in values:
        values.append(last)
    return sorted(set(values))


def extract_frame(video: Path, at: float, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    _run([
        _tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{at:.3f}", "-i", str(video), "-frames:v", "1",
        "-vf", "scale='min(640,iw)':-2", str(destination),
    ])
    if not destination.is_file() or destination.stat().st_size == 0:
        raise VisualReviewError(f"frame extraction wrote no evidence at {at:.3f}s")


def frame_metrics(path: Path) -> dict[str, float | bool]:
    with Image.open(path) as opened:
        image = opened.convert("L")
        values = list(image.getdata())
    mean = float(ImageStat.Stat(image).mean[0])
    dark_share = sum(value <= BLACK_MEAN_MAX for value in values) / len(values)
    return {
        "mean_luma": round(mean, 3), "dark_share": round(dark_share, 5),
        "black": mean <= BLACK_MEAN_MAX and dark_share >= BLACK_DARK_SHARE_MIN,
    }


def _placements(layout_path: Path | None) -> tuple[list[dict[str, Any]], str]:
    if layout_path is None:
        return [], "not_provided"
    try:
        payload = json.loads(layout_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VisualReviewError(f"layout cannot be parsed: {layout_path}") from exc
    rows = payload.get("placements") if isinstance(payload, dict) else payload
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise VisualReviewError("layout must be a placement list or an object with placements")
    return rows, "declared_layout"


def _layout_findings(placements: list[dict[str, Any]], supplied: str) -> list[dict[str, Any]]:
    if supplied == "not_provided":
        return []
    findings = visual_collision.find_off_frame(placements)
    findings.extend(visual_collision.find_collisions(placements))
    for finding in findings:
        finding["evidence"] = "declared_layout"
        finding["suggestion"] = (
            "move or resize the overlay, render a new candidate, then run visual_review with --previous"
        )
    return findings


def _contact_sheet(frames: list[dict[str, Any]], destination: Path) -> None:
    if not frames:
        return
    thumbs: list[Image.Image] = []
    for row in frames:
        with Image.open(row["path"]) as source:
            image = source.convert("RGB")
            image.thumbnail((300, 190))
            card = Image.new("RGB", (640, 260), "#151515")
            card.paste(image, ((320 - image.width) // 2, 8))
            draw = ImageDraw.Draw(card)
            draw.text((10, 210), f"candidate  {row['time_s']:.3f}s", fill="white")
            reference_path = row.get("reference_path")
            if reference_path:
                with Image.open(str(reference_path)) as reference:
                    ref = reference.convert("RGB")
                    ref.thumbnail((300, 190))
                    card.paste(ref, (320 + (320 - ref.width) // 2, 8))
                draw.text((330, 210), "reference", fill="white")
            else:
                draw.text((330, 210), "reference not provided", fill="#bbbbbb")
            thumbs.append(card)
    columns = min(3, len(thumbs))
    rows = math.ceil(len(thumbs) / columns)
    sheet = Image.new("RGB", (columns * 640, rows * 260), "#101010")
    for index, thumb in enumerate(thumbs):
        sheet.paste(thumb, ((index % columns) * 640, (index // columns) * 260))
    sheet.save(destination, "PNG")


def _fingerprint(finding: dict[str, Any]) -> str:
    parts = [str(finding.get(key, "")) for key in ("kind", "time_s", "overlay", "between")]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:16]


def review(
    video: Path,
    evidence_dir: Path,
    *,
    times: list[float] | None = None,
    interval: float = 2.0,
    layout: Path | None = None,
    reference: Path | None = None,
    previous: Path | None = None,
) -> dict[str, Any]:
    """Create independent local review evidence and a structured report."""
    info = video_info(video)
    if reference is not None:
        # Bind reference facts only. A different cut need not have matching pixels.
        reference_info: dict[str, Any] | None = video_info(reference)
    else:
        reference_info = None
    if evidence_dir.exists() and (not evidence_dir.is_dir() or any(evidence_dir.iterdir())):
        raise VisualReviewError("Choose a new, empty evidence directory")
    evidence_dir.mkdir(parents=True, exist_ok=True)
    frame_dir = evidence_dir / "frames"
    rows: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for index, at in enumerate(sample_times(info["duration_s"], interval, times)):
        path = frame_dir / f"frame-{index:03d}-{at:09.3f}.png"
        extract_frame(video, at, path)
        reference_path: Path | None = None
        if reference is not None:
            reference_path = evidence_dir / "reference-frames" / path.name
            # A revised candidate can be shorter than its original.  Its own
            # valid timestamps still provide a useful before/after comparison.
            assert reference_info is not None
            if at < float(reference_info["duration_s"]):
                extract_frame(reference, at, reference_path)
            else:
                reference_path = None
        metrics = frame_metrics(path)
        row = {"time_s": at, "path": str(path), **metrics}
        if reference_path is not None:
            row["reference_path"] = str(reference_path)
        rows.append(row)
        if metrics["black"]:
            findings.append({
                "kind": "black_frame", "time_s": at, "evidence": "decoded_frame",
                "detail": f"mean luma {metrics['mean_luma']}, dark share {metrics['dark_share']:.1%}",
                "suggestion": "check whether this is intentional; otherwise repair the source/transition and render again",
            })
    placements, layout_status = _placements(layout)
    findings.extend(_layout_findings(placements, layout_status))
    for finding in findings:
        finding["id"] = _fingerprint(finding)
    old_findings: list[dict[str, Any]] = []
    if previous is not None:
        try:
            old_findings = list(json.loads(previous.read_text()).get("findings", []))
        except (OSError, json.JSONDecodeError) as exc:
            raise VisualReviewError(f"previous report cannot be parsed: {previous}") from exc
    current_ids = {str(row["id"]) for row in findings}
    previous_ids = {str(row.get("id")) for row in old_findings}
    unverified_ids: set[str] = set()
    measured_times = {round(float(row["time_s"]), 3) for row in rows}
    for old in old_findings:
        identifier = str(old.get("id"))
        if old.get("evidence") == "decoded_frame" and round(float(old.get("time_s", -1)), 3) not in measured_times:
            unverified_ids.add(identifier)
        if old.get("evidence") == "declared_layout" and not placements:
            unverified_ids.add(identifier)
    resolved_ids = previous_ids - current_ids - unverified_ids
    report = {
        "schema_version": 1,
        "source": "local_visual_review",
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "candidate": {"path": str(video), **info},
        "reference": reference_info,
        "face_occlusion": "not_checked_requires_human_or_vision_model",
        "layout_evidence": layout_status,
        "frames": rows,
        "contact_sheet": str(evidence_dir / "contact-sheet.png"),
        "findings": findings,
        "recheck": None if previous is None else {
            "previous": str(previous), "resolved_ids": sorted(resolved_ids),
            "remaining_ids": sorted(previous_ids & current_ids),
            "unverified_ids": sorted(unverified_ids), "new_ids": sorted(current_ids - previous_ids),
        },
        "status": "pass" if placements and not findings and not unverified_ids else "review_required",
        "next_step": "run the established delivery QA after visual changes; this review does not replace it",
    }
    _contact_sheet(rows, Path(report["contact_sheet"]))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract auditable local video-review evidence")
    parser.add_argument("video", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="evidence directory")
    parser.add_argument("--layout", type=Path, help="JSON overlay placements to check")
    parser.add_argument("--reference", type=Path, help="optional original video facts to bind")
    parser.add_argument("--previous", type=Path, help="prior visual-review JSON for recheck")
    parser.add_argument("--times", default="", help="comma-separated sample seconds")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()
    times = None if not args.times.strip() else [float(value) for value in args.times.split(",")]
    try:
        report = review(args.video, args.out, times=times, interval=args.interval,
                        layout=args.layout, reference=args.reference, previous=args.previous)
    except (VisualReviewError, ValueError) as exc:
        parser.error(str(exc))
    report_path = args.out / "visual-review.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(report_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

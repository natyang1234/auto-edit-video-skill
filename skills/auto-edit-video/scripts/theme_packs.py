#!/usr/bin/env python3
"""Generate checked-in style packs from palette-catalog colour themes.

Each theme from ``palette-catalog`` (``pal.py theme <id>``) becomes two packs:

* ``theme-<id>-paper`` – light paper cards, ink text, dark captions with a
  paper outline.
* ``theme-<id>-navy`` – dark cards, light text, light captions with a dark
  outline.

Titles and stat values use the serif display face.  The generated files and
``contracts/theme_packs.manifest.json`` are written next to the three original
packs; ``structured_card_compositor`` registers exactly the ids listed in
that manifest, so a pack only becomes selectable after it is generated here.

Usage::

    python3 theme_packs.py build              # the palette-catalog presets
    python3 theme_packs.py build 075 021      # specific themes
    python3 theme_packs.py list
    python3 theme_packs.py brand dtown --color "#C8102E" --name D-Town [--accent "#F2C14E"]

``brand`` turns one brand primary colour (plus an optional accent) into the
same paper/navy pack pair, so captions get the brand's own text, outline and
keyword colours.  Contrast is enforced by ``fx_theme.derive_roles`` (ink 9:1,
navy 7:1, accent 3:1 on paper, accent-2 4.5:1 on navy) and re-checked here.
The pack stays in the manifest, so the brand setting is reusable per project.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
INSTANCES = SKILL_ROOT / "contracts" / "instances"
MANIFEST = SKILL_ROOT / "contracts" / "theme_packs.manifest.json"
TEMPLATE = INSTANCES / "style_pack__editorial_paper.json"
PALETTE_CATALOG = Path.home() / ".claude" / "skills" / "palette-catalog"
THEME_ID_RE = re.compile(r"^theme-[a-z0-9]+-(paper|navy)$")
FILE_RE = re.compile(r"^style_pack__theme_[a-z0-9]+_(paper|navy)\.json$")
VARIANT_LABELS = {"paper": "紙底", "navy": "深底"}


def _fx_theme():
    if str(PALETTE_CATALOG) not in sys.path:
        sys.path.insert(0, str(PALETTE_CATALOG))
    import fx_theme  # noqa: PLC0415 – optional sibling skill

    return fx_theme


def _palettes() -> list[dict[str, Any]]:
    return json.loads((PALETTE_CATALOG / "palettes.json").read_text("utf-8"))


def _theme_source(theme_no: str) -> dict[str, Any]:
    fx = _fx_theme()
    if theme_no == "kwons":
        return fx.KWONS
    no = theme_no.zfill(3)
    for entry in _palettes():
        if entry["no"] == no:
            return entry
    raise SystemExit(f"unknown palette-catalog theme: {theme_no}")


def _readable_mix(fx, text: str, ground: str) -> str:
    """A softened text colour that still reads at 4.5:1 on its ground."""
    for share in (0.45, 0.35, 0.25, 0.15, 0.0):
        colour = fx.mix(text, ground, share)
        if fx.contrast(colour, ground) >= 4.5:
            return colour
    return text


def pack_for(theme_no: str, variant: str) -> dict[str, Any]:
    """Build one style pack dict for a palette-catalog theme and variant."""
    return pack_for_source(_theme_source(theme_no), variant)


HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
BRAND_SLUG_RE = re.compile(r"^[a-z][a-z0-9]{1,23}$")


def brand_source(slug: str, color: str, accent: str | None = None, name: str | None = None,
                 paper: str | None = None, ink: str | None = None) -> dict[str, Any]:
    """A palette source for one brand colour: tinted paper, near-black ink, brand main, accent gilt."""
    if not BRAND_SLUG_RE.fullmatch(slug):
        raise SystemExit("brand slug must be 2–24 chars, lowercase letters/digits, starting with a letter")
    for label, value in (("--color", color), ("--accent", accent), ("--paper", paper), ("--ink", ink)):
        if value is not None and not HEX_RE.fullmatch(value):
            raise SystemExit(f"{label} must look like #RRGGBB, got {value!r}")
    fx = _fx_theme()
    main = color.upper()
    paper = (paper or fx.mix(main, "#FFFFFF", 0.94)).upper()
    ink = (ink or fx.mix(main, "#000000", 0.86)).upper()
    gilt = (accent or fx.mix(main, "#F2C14E", 0.65)).upper()
    return {
        "no": slug,
        "zh": name or slug,
        "brand": True,
        "roles": {"paper": paper, "ink": ink, "main": main, "gilt": gilt},
    }


def caption_contrast(pack: dict[str, Any]) -> dict[str, float]:
    """Caption text vs outline, keyword colour vs outline (what viewers actually read)."""
    fx = _fx_theme()
    palette = pack["tokens"]["palette"]
    return {
        "text_on_outline": round(fx.contrast(palette["ink"], palette["bg"]), 2),
        "keyword_on_outline": round(fx.contrast(palette["caption_emphasis"], palette["bg"]), 2),
    }


def pack_for_source(source: dict[str, Any], variant: str) -> dict[str, Any]:
    """Build one style pack dict from a palette source (catalog theme or brand)."""
    if variant not in VARIANT_LABELS:
        raise ValueError(f"unknown variant: {variant}")
    fx = _fx_theme()
    roles, _notes = fx.derive(source)
    template = json.loads(TEMPLATE.read_text("utf-8"))
    paper, ink = roles["paper"], roles["ink"]
    if variant == "paper":
        palette = {
            "bg": paper,
            "panel": paper,
            "ink": ink,
            "accent": roles["accent"],
            "muted": _readable_mix(fx, ink, paper),
            "caption_emphasis": roles["accent"],
        }
        panel_alpha = 0.96
    else:
        palette = {
            "bg": roles["navy"],
            "panel": roles["navy"],
            "ink": roles["on-navy"],
            "accent": roles["accent-2"],
            "muted": _readable_mix(fx, roles["on-navy"], roles["navy"]),
            "caption_emphasis": roles["accent-2"],
        }
        panel_alpha = 0.92
    palette.update(
        {
            "amber": roles["gilt"],
            "surface": paper,
            "surface_ink": ink,
            "surface_muted": _readable_mix(fx, ink, paper),
            "surface_accent": roles["accent"],
            "border": roles["gilt"],
        }
    )
    slug = str(source["no"]).lower()
    return {
        "schema_version": 1,
        "id": f"theme-{slug}-{variant}",
        "version": 1,
        "tokens": {
            "palette": palette,
            "typography": {
                "title": "font-noto-serif-tc-bold",
                "body": "font-noto-sans-tc",
                "mono": "font-jetbrains-mono",
            },
            "spacing": {
                "unit": 8,
                "safe_margin": 24,
                "card_radius": 12,
                "border_width": 2,
                "panel_alpha": panel_alpha,
            },
        },
        "components": template["components"],
        "license": "internal-original",
    }


def _label(theme_no: str, variant: str) -> dict[str, str]:
    return _label_for_source(_theme_source(theme_no), variant)


def _label_for_source(source: dict[str, Any], variant: str) -> dict[str, str]:
    name = source["zh"]
    if source.get("brand"):
        main = source["roles"]["main"]
        return {
            "label": f"品牌 {name}｜{VARIANT_LABELS[variant]}",
            "description": f"品牌主色 {main} 推出的字幕與字卡配色；"
            + ("淺底深字。" if variant == "paper" else "深底亮字。"),
        }
    return {
        "label": f"主題 {source['no']} {name}｜{VARIANT_LABELS[variant]}",
        "description": (
            f"palette-catalog「{name}」配色；宋體標題、"
            + ("米白紙卡與墨色字。" if variant == "paper" else "深色卡片與亮色字。")
        ),
    }


def build(theme_nos: list[str], replace: bool = False) -> list[dict[str, str]]:
    """Generate packs; merge into the manifest unless ``replace`` is set."""
    return build_sources([_theme_source(no) for no in theme_nos], replace=replace)


def build_sources(sources: list[dict[str, Any]], replace: bool = False) -> list[dict[str, str]]:
    import contract_registry  # noqa: PLC0415

    entries = []
    for source in sources:
        for variant in ("paper", "navy"):
            pack = pack_for_source(source, variant)
            errors = contract_registry.validate_artifact("style_pack", pack)
            if errors:
                raise SystemExit(f"{pack['id']} failed validation: {'; '.join(errors)}")
            filename = pack["id"].replace("theme-", "style_pack__theme_").replace("-", "_") + ".json"
            (INSTANCES / filename).write_text(
                json.dumps(pack, ensure_ascii=False, indent=2) + "\n", "utf-8"
            )
            if source.get("brand"):
                check = caption_contrast(pack)
                if check["text_on_outline"] < 4.5 or check["keyword_on_outline"] < 3.0:
                    raise SystemExit(f"{pack['id']} caption contrast too low: {check}")
            entries.append({"id": pack["id"], "file": filename, **_label_for_source(source, variant)})
    merged = entries
    if not replace:
        fresh = {entry["id"] for entry in entries}
        merged = [e for e in load_manifest() if e["id"] not in fresh] + entries
    MANIFEST.write_text(
        json.dumps({"schema": "theme-pack-manifest/1", "packs": merged}, ensure_ascii=False, indent=2)
        + "\n",
        "utf-8",
    )
    return entries


def load_manifest(path: Path | None = None) -> list[dict[str, str]]:
    """Read and strictly validate the theme-pack manifest (empty if absent)."""
    path = MANIFEST if path is None else path
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"unreadable theme-pack manifest: {path}") from exc
    if not isinstance(data, dict) or data.get("schema") != "theme-pack-manifest/1":
        raise RuntimeError(f"invalid theme-pack manifest: {path}")
    packs = data.get("packs")
    if not isinstance(packs, list):
        raise RuntimeError(f"invalid theme-pack manifest: {path}")
    seen: set[str] = set()
    for entry in packs:
        pack_id = entry.get("id") if isinstance(entry, dict) else None
        filename = entry.get("file") if isinstance(entry, dict) else None
        if not (isinstance(pack_id, str) and THEME_ID_RE.fullmatch(pack_id)):
            raise RuntimeError(f"invalid theme pack id in manifest: {pack_id!r}")
        if not (isinstance(filename, str) and FILE_RE.fullmatch(filename)):
            raise RuntimeError(f"invalid theme pack file in manifest: {filename!r}")
        for key in ("label", "description"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                raise RuntimeError(f"theme pack {pack_id} is missing {key}")
        if pack_id in seen:
            raise RuntimeError(f"duplicate theme pack id in manifest: {pack_id}")
        seen.add(pack_id)
    return packs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="generate packs and the manifest")
    b.add_argument("themes", nargs="*", help="palette-catalog numbers or 'kwons'")
    b.add_argument("--replace", action="store_true", help="rewrite the manifest with only these themes")
    sub.add_parser("list", help="show packs in the manifest")
    br = sub.add_parser("brand", help="generate a paper/navy pack pair from one brand colour")
    br.add_argument("slug", help="pack id part, e.g. dtown → theme-dtown-paper / theme-dtown-navy")
    br.add_argument("--color", required=True, help="brand primary colour #RRGGBB")
    br.add_argument("--accent", help="optional brand accent #RRGGBB (default: derived)")
    br.add_argument("--name", help="display name, e.g. D-Town")
    br.add_argument("--paper", help="optional official light background #RRGGBB")
    br.add_argument("--ink", help="optional official text colour #RRGGBB")
    args = parser.parse_args(argv)
    if args.cmd == "brand":
        source = brand_source(args.slug, args.color, args.accent, args.name, args.paper, args.ink)
        catalog_ids = {f"theme-{str(e['no']).lower()}-paper" for e in _palettes()} | {"theme-kwons-paper"}
        if f"theme-{args.slug}-paper" in catalog_ids:
            raise SystemExit(f"{args.slug} collides with a palette-catalog theme id")
        for entry in load_manifest():
            if entry["id"] in (f"theme-{args.slug}-paper", f"theme-{args.slug}-navy") \
                    and not entry["label"].startswith("品牌 "):
                raise SystemExit(f"{args.slug} would overwrite existing non-brand pack {entry['id']}")
        for entry in build_sources([source]):
            pack = json.loads((INSTANCES / entry["file"]).read_text("utf-8"))
            print(json.dumps({"id": entry["id"], "label": entry["label"],
                              "palette": pack["tokens"]["palette"],
                              "caption_contrast": caption_contrast(pack)}, ensure_ascii=False))
        return 0
    if args.cmd == "build":
        themes = args.themes or list(_fx_theme().PRESETS)
        for entry in build(themes, replace=args.replace):
            print(f"{entry['id']:<22} {entry['label']}")
        return 0
    for entry in load_manifest():
        print(f"{entry['id']:<22} {entry['label']}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())

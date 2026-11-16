---
name: auto-edit-video
description: "Edit a local video file end to end: transcript, conservative cuts (silence, fillers, stutters, repeats), export MP4, QA. Use when the user gives a video path and asks to auto edit, clean up speech, or make a short highlight. Local Studio UI only if asked. No external upload; CapCut only as the semi-auto `export-capcut` draft (nat polishes in CapCut)."
---

# Auto Edit Video

Create a non-destructive, reviewable project before rendering. Use the bundled
FFmpeg cut, page-editor, timeline-render, and QA core. Discover optional installed
skills for premium captions, visual packages, creator profiles, or cloud voices;
their absence must not block the standalone core.

## Agent-first mode (default)

### 八階段流程索引
流程、skill 路由與既有審查點見 [剪輯工作流程](references/EDITING_WORKFLOW.zh-TW.md)。
技能文件可讀不代表 runtime 或 UI 已驗收。

### Story and rhythm route

When the request specifically calls for story-first structure, pacing repair
(too fast, too dense, or emotion not landing), or documentary sound design, read
the matching recipe in `~/.claude/skills/story-rhythm-sound/SKILL.md` and use only
the requested recipe. Keep conservative cut-only cleanup and transcoding on the
existing path; do not force a three-act structure on dialogue-free music videos.
If the optional skill is absent, continue the existing workflow.

### Optional filmcraft references

For a creative edit that needs shot choice, composition, grading, motivated edit points, slide speed ramps, or explicitly requested cinematic sound, consult the relevant item in `~/.claude/skills/edit-style-profiles/references/filmcraft-foundations/README.md` on this workstation; open only the required recipe. Put the selected source timecodes, decision and clip scope in `working/filmcraft-decisions.md`, with unperformed checks marked `PENDING`. This route contributes planning guidance only; keep this package’s current renderer, cut, asset and approval gates intact. Cut-only and transcode jobs do not acquire a creative checkpoint.

### Automatic asset-gap sourcing (nat, 2026-10-29)

At edit intake, storyboarding, revisions, and final QA, check whether the requested edit lacks footage, stills, SFX, BGM, templates, or grading assets. If a gap exists, read the installed `edit-style-profiles/references/asset-gap-sourcing.md` (on this workstation: `~/.claude/skills/edit-style-profiles/references/asset-gap-sourcing.md`) and execute its local-first, category-specific search workflow automatically. Record actual queries, candidates, provenance, placement, and unresolved gaps in `working/asset-gaps.md`; don't stop at suggesting websites. No gaps or cut-only cleanup means no external sourcing. Preserve all applicable storyboard, asset import, cue, timeline, and final-review gates; searching itself needs no repeated permission. This is an agent workflow, not a background downloader or Studio provider implementation. If the optional reference is absent, report that routing is unavailable and continue the standalone core without inventing sources.

Read [references/AGENT_FIRST.zh-TW.md](references/AGENT_FIRST.zh-TW.md). The user-facing contract has one required input: a local video file that the agent can read. The agent owns every internal artifact and must return an edited MP4, not instructions asking the user to prepare Whisper JSON, SRT, a manifest, or a browser preview.

Example user request:

```text
/auto-edit-video automatically edit /path/to/input.mp4 and return the MP4.
```

Do not launch the page editor in this mode unless the user explicitly asks for an interface. Do not upload or deliver the result to another service unless that is a separate authorized request.

Internally, run preflight, initialize a project, generate a local word-timed transcript with an installed Whisper-compatible engine, import it, analyze edits, write conservative decisions, record the user's auto-edit request as the low-risk destructive-edit authorization, render, and run QA. High-risk cuts default to keep.

If no highlight or length is requested, clean the full video conservatively. When the user selects a platform and `short`, `medium`, or `long`, use the platform matrix in the Agent-first specification. A user-specified number of seconds overrides the profile. Use `auto` only when the user asks the agent to choose: after transcription, select the smallest profile that preserves a complete idea. Never pad, stretch, or change playback speed merely to hit a target.

## Local Studio GUI (only when explicitly requested)

Read [references/PAGE_EDITOR.md](references/PAGE_EDITOR.md), then launch:

```bash
python3 "$SKILL/scripts/auto_edit.py" studio \
  --projects-root /absolute/path/to/auto-edit-projects \
  --host 127.0.0.1 --port 8765 --open
```

The Studio accepts one browser File stream over loopback, validates its size,
extension, MIME, container, streams, duration, resolution, and frame rate, then
atomically creates an immutable project-owned source copy. It runs local
Whisper, a default-on loopback Ollama whole-transcript context pass, low-risk
edit analysis, overlay planning, and transcript-grounded highlight planning
without setting any human approval. Partial semantic coverage stops planning.

The GUI supports platform and duration presets, a natural-language editing
brief, five deterministic strategy profiles, up to ten sourced highlight
proposals, per-clip keep/reject and timing/title edits, editable captions,
title/cards/animations and licensed project assets, clip-scoped timeline
preview, separate clip rendering, and one-queue final rendering for every
explicitly approved highlight. These profiles are tested heuristic
strategies, not five autonomous LLM agents.

Studio source language includes `zh-en` for Chinese/English code switching and
an optional semicolon-separated terminology glossary. The separate subtitle
calibration field accepts audited `canonical=alias|alias` rules such as
`複數=富數;It is=意思;例句=音譽句`; replacements preserve the matched source time
span, reuse Whisper word boundaries where possible, and optional manifest
`start`/`end` scopes constrain ambiguous aliases. Auto and Chinese source modes also prompt local Whisper to retain
incidental English spelling. Import writes both
`working/transcript_review.json`, `working/transcript_calibration.json`, and
`working/transcript_orthography.json`. The contextual pass writes
`working/transcript_semantic_review.json`, checks every caption against the
numbered whole-document transcript plus previous and next context, separately
verifies proposed patches, applies only exact
minimal time-scoped high-confidence corrections, and leaves uncertain wording
pending. It never treats model confidence as approval and never sends the
transcript beyond loopback. Import then
bounds the prompt and excludes long glossary sentences so English hints do not
degrade adjacent Chinese, safely repairs close spellings or split tokens, and
creates readable caption chunks from word timings. After declared-rule/glossary
correction and before contextual review, `zh-TW`, `zh-en`, and auto-detected
Chinese transcripts are normalized with the vendored OpenCC `s2twp` Taiwan
dictionary. Contextual patches therefore target Taiwan Traditional text. Every
step completes before any SRT, GUI, highlight, or card artifact is built. Latin
text and word timings remain unchanged. Explicit `zh-CN` is the supported
opt-out.

Director profiles control copy, captions, cards, and motion language. The
separate video-template selector controls source framing and compositing: three
templates are fixed (`camera_motion=none`), two opt into reframe/punch motion,
and three use a local rembg subject mask over solid, project-owned image, or
project-owned looping-video backgrounds. Cutout controls include subject X/Y/
scale. Treat the browser cutout view as a positioning guide and render a preview
MP4 to review real mask edges. Never substitute a cloud background-removal API.
If the local rembg environment or model is absent, leave those templates
disabled and report the missing capability.

Brand caption colours (2026-11-16): `scripts/theme_packs.py brand <slug> --color "#RRGGBB" [--accent "#RRGGBB"] --name 品牌名`
turns one brand colour into a `theme-<slug>-paper|navy` pack pair (caption text,
outline and keyword colours derived from it, contrast-checked: text 4.5:1, keyword
3:1); pin the pack like any theme. Do not invent brand colours — ask nat for them.
Colour themes (`theme-<no>-paper|navy` style packs; `scripts/theme_packs.py list|build`)
and the `fx` effect-layer overlay (HyperFrames blocks from `edit-style-profiles`,
rendered by `scripts/fx_overlay.py`; Studio "加入特效" and `/fx-menu`;
`AUTO_EDIT_DISABLE_FX=1` disables it) are documented in
[references/THEMES_AND_FX.md](references/THEMES_AND_FX.md). Read it before pinning a
theme pack or adding effect layers.

Keep the approval order:
`destructive_edit` → `highlight_selection` → `timeline` → `final`. Every request
uses the server-provided current revision. A final render freezes state/source/
asset/clip/approval hashes, renders to an atomic versioned MP4, normalizes
audible audio, runs mechanical QA, and creates a contact sheet. The GUI exposes
single or batch final downloads only after the current delivery receipt and
contact sheets are human-approved. Batch final derives its clip set from the
approved server state, validates every clip separately, and exposes a hash-bound
ZIP only after the aggregate receipt passes the same final gate. If reviewed
decisions contain interior `delete` actions, the
page renderer fails closed; run `render_cut.py` first or change those decisions
to keep.

## Internal quick start

```bash
SKILL="/absolute/path/to/the/installed/auto-edit-video"

python3 "$SKILL/scripts/auto_edit.py" preflight

python3 "$SKILL/scripts/auto_edit.py" duration-presets

python3 "$SKILL/scripts/auto_edit.py" init \
  --input /absolute/path/source.mp4 \
  --project-dir /absolute/path/project \
  --platform youtube-shorts \
  --duration-profile long \
  --source-language zh-TW \
  --subtitle-mode bilingual \
  --target-language en \
  --voice-language zh-TW \
  --voice-gender female \
  --voice-provider rumi

python3 "$SKILL/scripts/auto_edit.py" validate \
  --manifest /absolute/path/project/project.json

python3 "$SKILL/scripts/auto_edit.py" import-whisper \
  --manifest /absolute/path/project/project.json \
  --whisper-json /absolute/path/whisper.json \
  --srt /absolute/path/whisper.srt \
  --model large-v3

python3 "$SKILL/scripts/auto_edit.py" semantic-calibrate \
  --manifest /absolute/path/project/project.json \
  --model qwen2.5:7b

python3 "$SKILL/scripts/auto_edit.py" analyze-edits \
  --manifest /absolute/path/project/project.json

python3 "$SKILL/scripts/auto_edit.py" plan-overlays \
  --manifest /absolute/path/project/project.json

python3 "$SKILL/scripts/auto_edit.py" plan-highlights \
  --manifest /absolute/path/project/project.json \
  --director teacher-punch --count 10 \
  --brief "Keep the clearest complete teaching points"

python3 "$SKILL/scripts/auto_edit.py" editor \
  --project-dir /absolute/path/project \
  --port 8765 --open
```

`editor`／`studio` 啟動時會自檢直譯器：字幕引擎（CoreText via pyobjc）與驗證器釘住的 fonttools 4.62.1
目前只裝在 `/opt/homebrew/bin/python3.14`，而 `python3` 指到 3.15；沒有引擎時會自動改用 3.14 重新啟動
（訊息寫 stderr，`AUTO_EDIT_INTERPRETER_CHECKED=1` 防止迴圈）。要跳過自檢就直接用 python3.14 啟動。

Omit every `--voice-*` flag to keep the original voice. Voiceover is opt-in.
The `editor` command is optional and is not part of the current agent-first
acceptance path.

For an automatic duration decision, initialize with `--duration-profile auto`,
transcribe locally, then persist the semantic decision before editing:

```bash
python3 "$SKILL/scripts/auto_edit.py" set-target \
  --manifest /absolute/path/project/project.json \
  --platform tiktok \
  --duration-profile medium
```

Use `--target-duration 75` on `init` or `set-target` when the user gives an
explicit approximate number of seconds. The target is editing metadata only;
this phase exports an MP4 and does not publish it.

## Advanced reviewed workflow

The sections below define the full captions/cards/voice/editor workflow. The
current agent-first cut-only path uses sections 1–4, re-checks the rendered MP4,
then runs the QA step in section 8 without opening the page editor.

### 1. Preflight and creator context

Run `preflight`. Stop when `ready` is false or `missing_required` is non-empty.
`mode: standalone` is valid; `mode: extended` means every legacy production
bridge was also discovered. Missing optional integrations are capability notes,
not installation failures.

Materialize exactly one `video-profile-context.md` before analysis. If an
installed creator-profile bridge is available, use it. Otherwise write a short
local context containing only user-provided audience, brand, tone, and platform
facts; mark all unknown fields as unknown. Never infer blank profile markers.

Use named creator presets only when the user selected them or the current project
contains verified profile data.

### 2. Initialize the project

Run `init`, then treat `project.json` as the single source of truth. Keep the
original media immutable. Read [references/ARTIFACTS.md](references/ARTIFACTS.md)
before writing pipeline artifacts.

Resolve `output_target` from the user's natural language. Default to `full` when
the request is only cleanup. Use `short`, `medium`, or `long` when explicitly
selected. Use `auto` only when the user requests a semantic choice, then call
`set-target` after reading the transcript so the manifest contains the chosen
platform, profile, range, and target seconds.

Defaults are deliberately conservative:

- balanced edit preset;
- destructive-edit review required;
- original audio retained;
- clean rail subtitles with sparse keyword emphasis;
- content-matched cards, assets, and animations enabled;
- CapCut: not used by default; semi-auto draft only when nat asks (`export-capcut`, see Hard rules).

### 3. Transcribe and propose cuts

Transcribe locally with AutoClip/Whisper or HyperFrames Whisper. Always pin a
multilingual model for non-English audio; never use `small.en` on Chinese.
For Chinese/English teaching or interview footage, use source language `zh-en`
and supply known English terms through `--transcription-glossary`. When exact
ASR homophones are known, add `--transcription-calibration
"複數=富數;雪茄=學家|雪家"`. A mechanical issue count of zero is not semantic
clearance: `not_configured`, `applied_needs_review`, and human approval are
separate states. Do not treat the local transcript as reviewed merely because
glossary checks are clear or calibration rules were applied.

Apply [references/EDITING_RULES.md](references/EDITING_RULES.md). If
`chengfeng-cut-narration` is installed, its review UI may be used, but do not use
any temporary public upload path unless the user explicitly authorizes sending
audio to that service.

Write:

- `working/transcript_words.json`
- `working/transcript_calibration.json`
- `working/transcript_orthography.json`
- `working/transcript_review.json`
- `working/edit_candidates.json`
- `working/edit_decisions.json`

Detect silence, filler, stutter, repetition, and false starts separately. Apply
the rule **delete the earlier failed attempt and retain the later complete one**.
Do not cut a word tail or unique claim.

`import-whisper` accepts a local Whisper JSON with word timestamps.
`analyze-edits` auto-proposes silence, standalone filler, immediate short
stutter, and (since 2026-11-16, when `editing.remove_false_starts` is true)
retakes: an opening of 2+ tokens that is abandoned and restarted within a few
words is typed `false_start`, risk `medium`, pre-selected for deletion
(earlier attempt deleted, later complete take kept) and still `pending` until the
destructive-edit gate. Retakes whose abandoned words would not reappear in the
later take are not proposed (no unique claim lost); intentional parallel
phrasing must be unticked in the review page.

### 4. Stop at the destructive-edit gate

Generate the existing review page and stop. The user may toggle every proposed
deletion. Do not call the cut endpoint or simulate the approval click.

After explicit approval, record it:

```bash
python3 "$SKILL/scripts/auto_edit.py" status \
  --manifest PROJECT/project.json

python3 "$SKILL/scripts/auto_edit.py" approve \
  --manifest PROJECT/project.json \
  --gate destructive_edit \
  --expected-revision REVISION_FROM_STATUS \
  --confirmed-by user
```

Only then render `source_cut.mp4`. Re-transcribe `source_cut.mp4`; never derive
final subtitle timings by subtracting deleted ranges from the original SRT.

The bundled renderer consumes only explicitly approved decisions:

```bash
python3 "$SKILL/scripts/render_cut.py" \
  --manifest PROJECT/project.json
```

### 5. Build subtitle and emphasis tracks

Use the manifest mode:

- `source`: corrected subtitles in the spoken language;
- `zh`: Traditional Chinese output;
- `en`: English output;
- `bilingual`: paired Chinese/English lines on one timing rail;
- `off`: no visible subtitle track.

Keep translations semantically faithful and preserve names, figures, units, and
claims. The audio/final transcript remains the timing truth.

Write `working/emphasis_plan.json`. Emphasize meaningful nouns, figures,
contrasts, promises, and conclusions. Default to one emphasized phrase per
caption line and allow at most two when both are essential to the idea; do not
animate every word.

Run `plan-overlays` for the conservative local baseline. It derives sparse
numeric/contrast emphasis, one opening title proposal, and a few transcript-
grounded data/contrast cards. Every item is `pending` and labeled as an
unverified transcript proposal. It does not fetch arbitrary GIFs or stock media.

Use the bundled page editor and FFmpeg renderer for ordinary rail captions.
Use `video-autopilot-macos` Path 1 only when discovered and selected. Use
`embedded-captions` only when installed and suitable for a single-subject shot
where the user wants premium occlusion/VFX captions; follow its identity gate.

### 6. Match visuals to meaning

Run the automatic asset-gap sourcing workflow above before assembling visual
assets; use it again when a revision or QA reveals a missing or unsuitable asset.

Storyboard gate (nat, 2026-10-21): before adding effects or designed cards, draft
`storyboard.md` with `edit-style-profiles/tools/storyboard.py init` (effect codes,
one theme, card colour schemes, hook options A/B/C), get nat's pick, and pass
`storyboard.py check` first. Skip only for cut-only output with no effects.

Write `working/visual_plan.json` with a timed entry for each proposed asset,
title card, data card, illustration, animation, or B-roll insert. Every entry
must include transcript evidence, purpose, source/provenance, timing, and a
fallback. Never choose a merely similar-looking asset when it contradicts the
spoken content.

Studio provider search (Openverse/Wikimedia stills, fonts, SVG icons) is metadata-only until
an explicit, consented import. Read [references/ASSET_PROVIDERS.md](references/ASSET_PROVIDERS.md)
for the license allowlists, font-coverage gate, and `resvg` SVG sandbox setup.

Create transcript-grounded text cards in the bundled editor. When installed,
route richer designed cards to `talking-head-recut`, finished narration footage
with screenshots/HTML explanations to `chengfeng-narration-to-video`, and
synthetic motion scenes to HyperFrames. Use exactly one primary renderer and
treat every other workflow as an asset/overlay producer.

Generate the timeline preview and stop at the `timeline` gate before final render.

### 6.1 Open the local page editor

Read [references/PAGE_EDITOR.md](references/PAGE_EDITOR.md), then launch `editor`.
Use `studio` to import a new A-roll or `editor` to reopen an existing project.
Both are loopback-only by default. The editor supports reviewed semantic
highlights, clip-scoped video/timeline preview, project-private verified font
selection plus color/size and position
controls, selectable inline caption effects, drag-to-position caption/card
layers, card width/height, timed overlap warnings, text motions,
PNG/JPG/WEBP/GIF/MP4/MOV layers, platform safe zones, local publishing-copy
drafts, cover frames, preview render, QA-bound single or batch final render,
contact-sheet review, and approved MP4/ZIP download.

Treat the HTML preview as an editing surface, then render an MP4 preview for
truth checking. Highlight, timeline, and final approvals are bound to their
exact state revisions; changing a clip, caption, layer, canvas, or render style
invalidates the affected downstream approval. Final approval additionally
binds the output, render receipt, QA report, and contact-sheet hashes.

### 7. Add optional voiceover

Read [references/VOICE_AND_SUBTITLES.md](references/VOICE_AND_SUBTITLES.md).

- `rumi`: an optional installed Rumi voice system. Chinese female defaults to the
  JARVIS-matched Fish Audio `rumi` clone; Chinese male defaults to the selected
  Fish `溫暖磁性男聲旁白`. It reads the existing JARVIS configuration and never
  copies credentials into the project. Require cloud consent.
- `edge`: deterministic Chinese/English male/female presets and the free Chinese
  fallback. It is an online Microsoft service; require explicit cloud consent.
- `heygen`, `elevenlabs`, `kokoro`, or `auto`: require an installed
  `hyperframes-media/scripts/audio.mjs` engine; write an `audio_request.json`
  adapter and call that engine.
  Run `npx hyperframes auth status` first and obey its sign-in decision gate.

Pin both provider and voice ID. Gender is a selection constraint, not a voice ID.
For providers without native word timings, transcribe the generated narration
and use those timings for captions.

Run `synthesize-edge`, `synthesize-rumi` (both require `--allow-cloud`), or `audio-request`
for the shared HyperFrames engine. Exact commands and the Rumi credential rules are in
[references/VOICEOVER_COMMANDS.md](references/VOICEOVER_COMMANDS.md). Never copy voice
credentials or clone identifiers into this skill.

### 7.1 Built-in SFX layer

> **本機分工（2026-10-24 nat 核可）**：成片音效預設走 `suggest-sfx`（852 筆素材庫、cue 表給 nat 審、`mix_sfx.py --check` 量 RMS）。本節內建層只在 `kinetic-explainer` 導演模式需要字卡自動卡點時開；**同一支片只用一套**，開了內建層就不再跑 suggest-sfx 混音，反之在 director_mode 設 `experience.sfx.mode: "disabled"` **並把 `catalog_profile` 改成 `"v1"`**（kinetic-explainer 預設 v2，`v2＋disabled` 會被 `contract_registry.py` 拒絕）。

Read [references/SFX.md](references/SFX.md) before enabling or editing sound effects.
It covers the six semantic SFX categories, the 7 fixed trigger roles, the `v1`/`v2`
catalog profiles (`experience.sfx.catalog_profile`), `working/sfx_hints.json`
placement (`cut --sfx-hints`), `sfx_suggest.py`, `sfx_import.py` library management,
density limits, and the rule that Studio `audio_event_edits` work only under `v1`.
License evidence for the bundled `v2` assets: [assets/sfx/README.md](assets/sfx/README.md).

### 8. Render and verify

**Explainer check sheets (2026-11-16, distilled from dashi-animationstyle, MIT).**
For kinetic-explainer / card-heavy videos, before showing nat the final, run
`python3 "$SKILL/scripts/explainer_check.py" --video renders/final.mp4 --state working/editor_state.json --out qa/explainer-check`
(keywords come from emphasis/title/card overlays; or `--keyword 詞@秒`, or
`--transcript <final-cut transcript_words.json> --keywords 詞,詞`). It writes three
sheets plus `report.json`: ① `richness.png` — a frame every 2.5 s, red when the
picture above the caption band has not moved for more than 2 s (add a secondary
motion there); ② `beats.png` — each keyword 0.1 s before and 0.35 s after it is
spoken: 卡上 / 提早 / 沒變化 (fix these) / 前後都在動 (presenter moving, judge by eye);
③ `small480.png` — keyword frames at 480 px wide: captions and keywords must still
read. Look at all three images, fix, re-render, re-run; `--strict` exits 1 while
anything is flagged. Pure talking-head cut-only output skips this.

Render original-resolution assets with the bundled page-editor FFmpeg renderer,
or choose one discovered primary renderer before building the timeline. Final
renders started from the Studio automatically run the bundled delivery QA and
bind its artifacts to the final gate. For a cut-only manual output where the
advanced editor final gate is not applicable, run QA and inspect its contact
sheet:

```bash
python3 "$SKILL/scripts/qa_video.py" \
  --video PROJECT/renders/final.mp4 \
  --report PROJECT/qa/qa-report.json \
  --contact PROJECT/qa/final-contact.png
```

Do not mark the project final when QA returns exit code 2. Treat mechanical QA
as necessary but not sufficient: inspect the full contact sheet, captions,
claims, transitions, and audio before requesting final approval. If
`video-autopilot-macos` is installed, its deeper audio/scene/dead-air QA may be
run as an additional gate.

## Routing table

| Need | Primary route |
|---|---|
| Detect/propose silence, filler, short stutters | bundled analyzer + local Whisper JSON |
| Render explicitly approved cuts | bundled `render_cut.py` |
| Clean timed captions and final render | bundled editor + deterministic FFmpeg renderer |
| Premium subject-occluded caption climax | optional `embedded-captions` |
| Timed title/data/quote/PiP cards | bundled editor; optional `talking-head-recut` |
| Existing cut + SRT + screenshots/HTML scenes | optional `chengfeng-narration-to-video` |
| Chinese Rumi/Fish voice | optional safe catalog via `RUMI_VOICE_SYSTEM` |
| Other TTS, word timing, BGM | Edge or optional `hyperframes-media` |
| SFX cue placement | Built-in SFX layer (six categories, v1/v2 catalog); see [Built-in SFX layer](#71-built-in-sfx-layer) |
| Delivery QA/contact sheet | bundled `qa_video.py`; optional deeper QA bridge |
| Live page editing/social presets/cover draft | bundled `editor_server.py` |

Read [references/ROUTING.md](references/ROUTING.md) before selecting a renderer.

## Gates and boundaries

- In agent-first cut-only mode, the user's explicit request to auto-edit the
  supplied file may authorize conservative low-risk decisions when that request
  is recorded in `destructive_edit`; high-risk decisions still default to keep.
- Require `highlight_selection`, `timeline`, and `final` approvals when the
  optional Studio/page-editor highlight, captions/cards, or publishing workflow
  is used. Highlight selection is not applicable when no highlight plan exists;
  timeline/final may be marked not applicable for a cut-only output that is not
  externally delivered.
- Treat all AI outputs as editable proposals.
- Use only owned/licensed media, fonts, music, and voices; store provenance.
- Do not fabricate B-roll evidence, quotes, product screens, or numerical cards.
- CapCut semi-auto mode only (nat 2026-08-23): the one allowed CapCut write is
  `python3 "$SKILL/scripts/auto_edit.py" export-capcut PROJECT [--name N] [--srt S] [--no-captions] [--force]`,
  which builds a Mac CapCut 9.x draft from the cut timeline and captions for nat to polish by hand.
  Never drive the CapCut UI, never write a draft while CapCut is open (auto-save overwrites it),
  and export to a test draft root unless nat asks for the real draft library.
- Keep voice generation opt-in and disclose whether text leaves the machine.
- Report project path, manifest, selected route, voice provider/ID, preview URL,
  final MP4, QA report, contact sheet, and unresolved risks.
- Do not claim that a browser-only AI surface can execute this skill without a
  local filesystem, Python, FFmpeg, and permission to access the source video.
- Do not describe the five director profiles as autonomous LLM agents. They are
  deterministic, tested semantic-selection and visual-style strategies whose
  duration, pacing, signal weights, typography, motion, and density differ.

## Output Contract

- Output a filesystem project and report its paths, verification, and remaining
  risks in the conversation.
- In agent-first mode, the only required user input is the readable source
  video. Return a real edited MP4 after QA; do not return only a plan or preview.
- Agent-first cut-only output requires `project.json`, edit decisions, recorded
  low-risk authorization, an immutable source, the edited MP4, and a QA report.
- The advanced visual workflow additionally requires all four human approval
  gates when highlights are present, selected renderer, voice provider/ID or
  explicit voice-disabled state, asset provenance, a current delivery receipt,
  and contact-sheet inspection.

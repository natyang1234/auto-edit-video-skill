# Studio import, transcript review and visual planning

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

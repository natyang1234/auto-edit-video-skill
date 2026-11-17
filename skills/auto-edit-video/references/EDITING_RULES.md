# Editing rules

## Table of contents

- Candidate classes
- Deletion rules
- Risk tiers
- Timing and re-transcription

## Candidate classes

Analyze each class independently so one heuristic does not hide another:

- `silence`: internal pause above the preset threshold; preserve intentional
  rhetorical breaths.
- `filler`: standalone hesitation with no semantic payload.
- `stutter`: immediate accidental syllable/word restart.
- `repetition`: earlier incomplete/duplicated clause followed by a complete one.
- `false_start`: abandoned sentence or technical-term retry.

Do not classify discourse markers such as「所以」「但是」「其實」as filler just
because they are frequent.

## Deletion rules

1. Delete the earlier failed attempt; retain the later complete attempt.
2. Preserve unique names, figures, qualifications, negations, and examples.
3. Include internal gaps when deleting an entire abandoned range.
4. Add short handles around cuts only when required to protect consonant/word
   tails; never cut exactly through a phoneme.
5. Compare video duration with the last transcript word. Inspect untranscribed
   heads/tails for room noise, gestures, and intentional holds.
6. Keep a source-to-final `cut_map.json` even though final subtitles are created
   by re-transcription.

## Risk tiers

Low risk, still visible on the review page:

- clear silence;
- isolated hesitation;
- short literal stutter where the kept phrase fully contains the deleted text.

High risk, require adversarial review:

- full-sentence deletion;
- long repetition;
- two similar sentences with different nouns, figures, negation, or qualifiers;
- technical-term retries;
- any edit that changes a claim or narrative order.

When uncertain, default to keep.

## Timing and re-transcription

- Perform destructive cuts on frame-accurate time ranges and match source video
  parameters.
- After the cut, re-extract audio and transcribe the rendered cut.
- Correct words while preserving the new timestamps.
- Treat ASR output as a draft; never add speech that is absent from the audio.

## Pacing reference（剪輯節奏參考，2026-11-18 蒸餾）

來源：appariciojunior/video-editor-skills `vlog-pacing`／`rough-cut`（CC BY-NC 4.0，只取數字與判斷原則、沒有照抄原文；原技能是 DaVinci Resolve 專用）。下列是對照本技能現行參數的**參考值**，程式預設沒有改；要套用時用 manifest `editing` 覆寫或在審查頁調整，並在交付報告寫明用了哪一組。

### 依內容類型選停頓
| 內容 | 停頓超過多久才縮 | 縮到剩多少 | 感覺 |
|---|---|---|---|
| 教學／課程／口播乾貨 | 0.5 s | 0.3 s | 緊湊（≈ 本技能 `balanced` 0.30 s 門檻＋兩側各留 0.12 s） |
| 生活 vlog／故事／情緒片 | **1.0 s** | **0.6 s** | 有呼吸；用 0.5／0.3 會一直跳 |

- 先出「停頓報告」比較再決定：例如門檻 0.5 s 會切幾刀、省幾秒；門檻 1.0 s 又是多少。慢節奏開場用 0.5 s 可能 20 秒內 7 個跳切，用 1.0 s 是 53 秒內 3 個。
- 縮停頓時剩下的空白**前 40%、後 60%**（下一句前多留一點），比兩側平均自然。
- 只看音量切（整檔 silencedetect）會碎成幾百段；**一律以逐字時間軸為準**，波形只用來微調切點。字和字之間的空檔要有 ≥85% 真的是靜音才算停頓（沒被轉錄的聲音不是停頓）。

### 切點留白
- 字頭前留 0.08 s、字尾後留 0.12 s，再往最近的靜音邊緣對齊（前 0.25 s／後 0.3 s 內），避免切掉輕子音；不准伸進被刪掉的字。
- **每段素材的第一句前留 0.5 s、最後一句後留 0.6 s**；但先看畫面，講者伸手關鏡頭之前要停。

### 跳切與縮放（若有做畫面推近）
- 同一場景內的跳切輪流 100% ／ 107.5%，看起來像換機位。
- 換場景（新素材、B-roll 後）一律從 100% 開始；換場也切縮放會更跳。
- 115% 推近只給「金句」本身：在金句第一個字切一刀、最後一個字後再切一刀，否則推近會一直撐著。大約每 2–3 分鐘一次。B-roll 一律 100%。

### 粗剪判斷補充
- 拿不準就保留並標記（flag）：刪錯了創作者看不到，標記只要 5 秒決定。常見要標的：連續兩句幾乎一樣（刻意重複還是重講？）、自我更正。
- 講給剪輯師聽的口頭備註（「這裡放影片」）要刪掉，並在接點留標記。
- 生活 vlog 的語助詞可以留；只有單獨成段、純空白的才刪（本技能預設會刪 filler，vlog 時在審查頁取消勾選）。

### 被說「太跳／太碎」時
先量再改：統計刀數各來自哪裡（縮停頓、場景邊緣、縮放），針對真正原因修——通常是放寬停頓、多留場景頭尾、換場不要切縮放。不要用猜的。

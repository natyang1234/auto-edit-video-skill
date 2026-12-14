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
| 極緊短片／Reels 乾貨（2026-12-12 新增，出處 @frede.richhh AI 剪輯工作流：停頓 0.12 s→0.04 s） | 0.12 s | **0.04 s** | 一句接一句、幾乎沒有空檔；只用在 60 秒內的資訊型 Reels。此模式**取代**下方的 0.08／0.12 s 留白與「前 40%、後 60%」分配（不要兩套疊加）：字頭前、字尾後留白各縮到 0.02 s（先對齊到波形真靜音邊緣），兩字間剩下的空白＝max(0.04 s, 兩側留白合計)；試聽有切到輕子音就退回下方 0.08／0.12 s |

- 先出「停頓報告」比較再決定：例如門檻 0.5 s 會切幾刀、省幾秒；門檻 1.0 s 又是多少。慢節奏開場用 0.5 s 可能 20 秒內 7 個跳切，用 1.0 s 是 53 秒內 3 個。
- 縮停頓時剩下的空白**前 40%、後 60%**（下一句前多留一點），比兩側平均自然。
- 只看音量切（整檔 silencedetect）會碎成幾百段；**一律以逐字時間軸為準**，波形只用來微調切點。字和字之間的空檔要有 ≥85% 真的是靜音才算停頓（沒被轉錄的聲音不是停頓）。

### 語速統一（2026-12-12 新增，出處同上：統一語速 1.00–1.12x）
- 適用：同一支片的語速要一致，包括多段實拍 take 拼接，以及 TTS 一句一句生成後再拼起來的情況（Rumi 配音每句語速會飄）。
- 做法：先量每段「字數 ÷ 有聲秒數」（`cut_check.py script` 報告的 `rate`），以整片中位數為準，把慢的段往上拉到接近中位數。
  - **純音訊、還沒排進時間軸的（TTS 單句 wav、口播原始音檔）**：直接 `atempo`，之後的畫面、字幕、音效照新長度排。
  - **已經有畫面的段（實拍 take、已合成的片段）**：影音要一起變速（`setpts=PTS/倍率` 配 `atempo=倍率`），而且字幕、特效、音效時間全部照新長度重算；做不到就改重錄／重生，**不准只拉音訊**（會音畫不同步）。倍率只在 **1.00–1.12x** 之間，**只加速、不減速**；超過 1.12x 才能拉齊的段，改重錄或重生該句，不要硬拉（會變調、聽起來趕）。
- 偏快的段（高於中位數）不減速：聽起來不趕就保留；聽起來趕就重錄或重生該句。
- 跟 auto-edit-video `SKILL.md`「Never pad, stretch, or change playback speed merely to hit a target」不衝突：這裡是為了整片語速一致，不是為了湊秒數。交付報告寫明哪幾段拉了多少倍。

### 精剪重點上限（2026-12-12 新增，出處同上：畫面規劃 2–3 個重點＋卡片）
- 一支短片的「重點強調」（金句推近、重點字卡、動畫解說卡）抓 **2–3 個**，其他段落讓畫面乾淨。15d §3 規定最少要有一個開場特效，這條補上限，避免每句都在跳。
- 動畫解說和卡片放同一軌，不要兩層同時搶畫面。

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

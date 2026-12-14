# 逐字動態字幕

`word_captions.py` 是既有字幕合成器以外的選配交付工具。它不更新專案、逐字稿或核可狀態。使用前仍需完成既有字幕、內容、品牌與成片 QA。

```bash
python3 scripts/word_captions.py --srt captions.srt --words words.json \
  --mode follow --out captions.ass --receipt captions.receipt.json
```

- `follow` 使用 ASS karaoke 追色。`focus` 以同一句的低亮底字加上目前詞高亮；高亮覆蓋在原句同一個詞的位置，不會另置中顯示單詞。
- `--words` 可讀 Whisper 類 JSON 的 `segments[].words[]` 或詞物件陣列，每個詞需 `word` 或 `text`、`start`、`end`。這是正式逐字字幕的必要輸入。
- 詞時碼必須與 SRT 分詞完全一致才會採用。英文保留連字號、縮寫與數字。繁中逐字保留，標點不丟。缺失或不匹配時，預設失敗，請退回既有句級字幕或修正時碼。
- 只有明確加上 `--allow-estimated-draft` 才會依 cue 時長平均估時，receipt 會記錄 `estimated` 與 `draft_estimates_allowed`。這種草稿不可交付，需回到真實時碼。

詞時碼 JSON 範例：

```json
{"segments":[{"words":[
  {"word":"臺北","start":1.00,"end":1.36},
  {"word":"，","start":1.36,"end":1.44}
]}]}
```
- CLI 拒絕覆寫既有輸出、輸入 SRT 或 receipt；請為每次匯出指定新檔名。
- 燒錄需要帶 `ass` 濾鏡的 FFmpeg。本機可用：`/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg -i input.mp4 -vf "ass=captions.ass" -c:a copy output.mp4`。先抽查首、中、末和每個 cue 接點，確認繁中字型、標點、字幕安全區與聲音未被變更。

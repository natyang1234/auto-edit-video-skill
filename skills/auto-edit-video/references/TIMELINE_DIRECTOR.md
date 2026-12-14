# 自然語言時間軸精修

`scripts/timeline_director.py` 是一個窄範圍、可審核的 FFmpeg 編修器。它沒有角色或人物追蹤，不能從已混音影片分離音樂，也不會改寫原片、既有專案或正式輸出。

先建立計畫，再套用。計畫會固定來源及附帶字幕、B-roll、背景音樂的 SHA-256。任何一個檔案變動後都必須重建計畫。

```sh
python3 scripts/timeline_director.py \
  --input /path/source.mp4 \
  --instruction '第12秒放大人物；字幕往上移；背景音樂降低6dB；第8秒到第10秒替換B-roll' \
  --subtitles /path/captions.ass --bgm /path/bgm.m4a --broll /path/cutaway.mp4 \
  --plan /path/review/timeline-plan.json

# 人工檢視 JSON 後，才輸出新檔。
python3 scripts/timeline_director.py --apply \
  --plan /path/review/timeline-plan.json --output /path/review/source-v2.mp4
```

支援的語句只有下列四種，可用 `；` 組合。

- `第12秒放大人物` 或 `第12秒到第15秒放大人物`。固定中心放大 1.15 倍，不辨識或追蹤人物。
- `字幕往上移` 或 `字幕往上移10%`。需提供可重燒的 `--subtitles`。舊影片已燒入的字幕無法分離移動。
- `背景音樂降低6dB`。需提供獨立 `--bgm`，且原影片必須有可讀音軌；沒有原音軌時工具會拒絕，避免假稱「保留原音」。原音保留，工具只降低再混入的背景音樂。
- `第8秒到第10秒替換B-roll`。需提供 `--broll`。B-roll 裁切填滿原畫幅，原片聲音保留。

未知指令、沒有指定的素材、超出來源長度的範圍、既存輸出、來源雜湊變動都會停止。渲染後仍須走既有時間軸核可與 QA，不可把成功轉檔當成人工視覺與聽感驗收。

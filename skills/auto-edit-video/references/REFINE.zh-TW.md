# 局部精修與回看

以下從技能目錄執行。用專案工作區的新路徑代換範例檔名，保留原始素材。需要 FFmpeg、FFprobe，燒字幕需要 libass，視覺回讀另需 Pillow。所有步驟均在本機執行。

1. 有逐詞時碼時可用[動態字幕](WORD_CAPTIONS.md)。先核對文字、停頓和中文詞組。缺時碼保留句級字幕。估時草稿不可交付。
2. 依[時間軸指令](TIMELINE_DIRECTOR.md)產生計畫。逐項確認起訖、素材和裁切位置後才套用。放大固定在中心，人物偏側時改用既有手動構圖工具。放大已燒字的影片可能裁掉底部文字。優先用無字原片先放大、再疊字幕，抽看放大區間及切回原比例的畫面。移動字幕需未燒字的原片和獨立字幕。
3. 用[畫面比對](VISUAL_REVIEW.md)查看切點前、中、後的並排影格。由能看圖的 Agent 或剪輯者實際檢視遮臉、截字、錯景與構圖，記下秒數與修正理由。修改原計畫的輸入後重建新計畫，另存新片，以相同時點、更新後的版面資料與上一份報告重驗。漏驗不得視為修復。另播放聽音與檢查字幕同步。
4. 記錄版本後，復原或重做只切換 history 的選用檔案。後續工作明確使用 status 回傳的 active.path。保留各版檔案，若從舊版分支請另建 history。每次交付仍要走既有 QA 與核可。

```sh
python3 scripts/auto_edit.py word-captions --srt text.srt --words words.json --mode follow --out text.ass --receipt words-receipt.json
python3 scripts/auto_edit.py timeline-director --input source.mp4 --subtitles text.ass --instruction '第3秒到第5秒放大人物；字幕往上移5%' --plan plan.json
# 確認計畫後
python3 scripts/auto_edit.py timeline-director --apply --plan plan.json --output v2.mp4
python3 scripts/auto_edit.py visual-review v2.mp4 --reference source.mp4 --times 2,4,6 --out review-v2
python3 scripts/auto_edit.py revision record --history versions.json --before source.mp4 --after v2.mp4
python3 scripts/auto_edit.py revision undo --history versions.json
python3 scripts/auto_edit.py revision redo --history versions.json
python3 scripts/auto_edit.py revision status --history versions.json
```

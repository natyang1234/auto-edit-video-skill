# 視覺回讀與修正驗收

成片局部修改後，以 `visual_review.py` 抽取實際影格、接觸表與 JSON 報告。這是獨立的可視證據，不能取代既有的交付 QA、字幕 QA 或人工核可。

```bash
python3 scripts/visual_review.py candidate.mp4 \
  --out qa/visual-review --layout overlays.json --reference original.mp4
```

`overlays.json` 可是一個 placement 陣列，或 `{ "placements": [...] }`。每個 placement 使用既有的 `id`、`kind`、`start`、`end` 與中心座標 `x`、`y`、`width`、`height`，數值均為畫面比例。工具會檢查聲明的越界和重疊，並將其標成 `declared_layout`。沒有 layout 時，報告會清楚記為 `not_provided`，整體狀態為 `review_required`。空白版面清單也不能判定通過。

黑畫面檢查來自實際解碼影格。刻意黑場仍會列為 `review_required`，由剪輯者確認是否保留。人物臉部、字幕遮臉、美感與品牌正確性無法由這個離線工具辨識，報告固定標為 `not_checked_requires_human_or_vision_model`。要請視覺模型審圖時，交付接觸表和對應時間碼，禁止把模型推測寫成自動測量結果。

修正後，保留前一輪 JSON，加入 `--previous` 重跑：

```bash
python3 scripts/visual_review.py revised.mp4 --out qa/visual-review-r2 \
  --layout revised-overlays.json --previous qa/visual-review/visual-review.json
```

報告會列出 `resolved_ids`、`remaining_ids` 和 `new_ids`。它只比對可確定的黑影格與聲明的版面問題。未知問題需要保留待驗狀態。修正失敗時回到前一個成片或專案版本，不覆寫原片，重新跑同一組樣本與既有 QA 後才送人工審稿。

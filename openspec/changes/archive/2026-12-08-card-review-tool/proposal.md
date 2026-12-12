## Why

163 張卡的資料全部是 `verified: false`。現有的核對頁是靜態網頁,使用者看完要口頭回報、由 agent 改檔,所以一直沒有做。使用者 2026-12-08 決定:只核對讀不準的欄位與官方卡表沒有的欄位(方案 B),其餘接受「轉錄與官方卡表一致」為依據,並以 `verified_basis` 留下依據。

## What Changes

- 卡片資料新增 `verified_basis`(`image` / `official` / null),`verified` 的定義改為「資料可以信任」,依據寫在 `verified_basis`。**BREAKING**(資料格式):`verified` 與 `verified_basis` 必須一致,載入時檢查。
- 54 隻沒有讀不準欄位的仲魔標為 `verified: true`、`verified_basis: official`。
- 新的核對工具 `tools/card_review_server.py`(只在本機跑):屬性圖示總覽、逐張核對、待修清單;按「正確」直接寫回資料。核對進度記在 `data/card_review.json`。
- 移除 `tools/build_card_review.py`(靜態核對頁)。
- AGENTS.md「權威來源」中關於 `verified` 的句子改為新的定義。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: `verified` 的定義、新欄位 `verified_basis`、核對進度檔與核對狀態的規則。

## Impact

- `src/devil/cards.py`(欄位與驗證)、新增 `src/devil/card_review.py`、`tools/card_review_server.py`、`tools/card_review.html`。
- `data/cards.json`(每張卡多一欄;54 張改為已核對)、新增 `data/card_review.json`。
- `/api/cards` 的每張卡多 `verified_basis`;對戰畫面的「資料未核對」字樣在這 54 張上消失。
- 新測試 `tests/test_card_review.py`。

# card-data Design

## 資料來源與流程

- 權威來源是卡圖上的日文卡面。卡圖(megatenwiki 掃描)與舊 OCR 結果(`card_text/cards_bilingual.json`)在 Google Drive 的 `DevilChildrenTCG/`,不進 git;OCR 只當提示,缺費用與屬性。
- `data/cards.json` 由 agent 逐張看卡圖轉錄,使用者以 `build/card_review.html`(`tools/build_card_review.py` 產生,卡圖與欄位並排,`review_notes` 不為空的卡排在前面)抽查。使用者回報的修正直接改 `cards.json`;整張確認無誤的卡改 `verified: true`。
- `src/devil/cards.py` 的 `load_cards()` / `load_decks()` 載入並驗證,結果快取;`validate_deck()` 回傳問題清單,供引擎開局與之後的牌組構築使用。
- 卡圖由 `tools/sync_card_images.py` 依 `download_manifest.csv` 複製到 `frontend/assets/cards/`(git 忽略)。

## 卡面圖示的讀法

- 費用:左上直排圖示,白圈=白、紅色長方塊=紅、藍色水滴=藍。目前收錄的卡中,仲魔費用都是白 + 紅,降魔與魔裝都是白 + 藍。
- 魔源:マグネタイト=紅寶石(紅 1)、魔石=藍寶石(藍 1)、マッカ=金幣(送墓地換白 3)。
- 屬性:仲魔看右上圓章的漢字;降魔 / 封魔看左下圖示。
- 結界的屬性與仲魔本身的屬性無關,另記在 `ability.barrier_attribute`。

## 預組

兩副 40 張:「熱之試煉」與「水風之試煉」,各 16 仲魔、10 降魔 / 魔裝、14 魔源(紅寶石 9、藍寶石 4、金幣 1)。只用香草仲魔、結界仲魔、加減數值的魔裝與傷害 / 回復類降魔。官方沒有預組,這兩副是本專案為測試設計的;隨機自我對戰中水風之試煉勝率約 79%,待 NPC 完成後再調整。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 降魔 / 封魔左下的六芒星圖示視為無屬性(`attribute: null`) | Project Decision(使用者 2026-11-17) | 說明書寫「畫齒輪圖示的表示無屬性」,卡面上沒有齒輪而有六芒星 |
| 第一版只收兩副預組所需的 56 種卡,由 agent 轉錄、使用者抽查 | Project Decision(使用者 2026-11-16) | 先讓引擎有足夠的卡跑完整局,其餘卡隨效果分批加入 |

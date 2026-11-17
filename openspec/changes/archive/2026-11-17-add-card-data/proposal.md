## Why

規則引擎需要可靠的卡片資料,但現有的 OCR 卡表(`cards_bilingual.json`)沒有召喚費用、魔法費用與屬性,攻擊力 / HP / 得點也只讀到約四成。使用者決定第一階段只收「能組成兩副 40 張測試牌組」的量,由 agent 看卡圖轉錄、使用者抽查。

## What Changes

- 新增 `data/cards.json`:降魔殿(FD)56 種卡的轉錄資料(類型、屬性、種族、召喚費用、攻擊力 / HP / 得點、魔裝加減值、特殊能力與其費用、魔源產出、日文效果文、中文卡名草稿、核對狀態)。
- 新增 `src/devil/cards.py`:載入並驗證 `cards.json`,提供 `CardDef`。
- 新增 `data/decks/`:兩副 40 張測試用預組(熱、 水風),只用已轉錄的卡。
- 新增 `tools/sync_card_images.py`:把卡圖從 Google Drive 複製到 `frontend/assets/cards/<卡號>.webp`(不進 git)。
- 新增 `tools/build_card_review.py`:產生卡圖與轉錄並排的核對頁,供使用者抽查。
- 把既有的 OCR / 翻譯腳本移到 `tools/card_ocr/`,規則整理與說明書照片移到 `docs/`。

## Capabilities

### New Capabilities

- `card-data`:卡片資料的欄位、來源、核對狀態、預組資料與卡圖資產。

### Modified Capabilities

(無)

## Impact

- 新增 `data/`、`src/devil/cards.py`、`tools/`、`tests/test_cards.py`。
- 之後的 `game-engine` 會以 `CardDef` 為輸入。

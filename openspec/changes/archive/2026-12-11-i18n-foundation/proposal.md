## Why

使用者 2026-12-09 決定介面要和 gash_card_battle 一樣支援繁中、簡中、日文、英文,2026-12-11 決定在部署之前做。目前中文直接寫在前端程式(`app.js` 約 320 行、`anim.js` 53、`decks.js` 46、`index.html` 35)、行動記錄以中文語序組字串、伺服器錯誤只有中文 `message`、卡片的中文名與譯文放在 `cards.json` 裡和日文權威資料混在一起。多語分四個 change(本 change → 簡中 → 日文 → 英文),這是第一個:建好基礎,把現有繁中全部搬進字典,畫面不變。

## What Changes

- 前端加 `t(key, params)`、`frontend/i18n/languages.json` 與 `zh-TW.json`;首頁、對戰畫面、構築頁、提示、動畫浮動文字的字串全部改用它。語言選單(首頁、構築頁),選擇記在瀏覽器。照 gash 的做法。
- 行動記錄 `describe()` 的 56 種事件改成帶參數的句型。
- **BREAKING(資料)**:`cards.json` 移除 `name_zh`、`effect_zh`;新增 `data/cards.zh-TW.json`(卡號 → `{name, effect, magic, race}`),由 `tools/translate_effects.py` 產生。新 API `GET /api/card-text/{lang}`。
- 錯誤回應加 `params`;前端依 `error.<code>` 查表,沒有翻譯時用伺服器的 `message`。`validate_deck()` 改回傳結構化的問題 `{key, params}`(前後端的牌組檢查訊息都由前端組)。
- 預組名稱:前端以 `deck.<id>` 查表,沒有時用 JSON 的 `name`。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 卡片資料檔不再有中文欄位;各語言的卡片文字;牌組檢查的結構化結果。
- `battle-api`: 卡片文字 API;錯誤回應的 `params`。
- `battle-ui`: 介面語言;錯誤與行動記錄依語言顯示。
- `deck-builder`: 搜尋與放大檢視用目前語言的文字。

## Impact

- 前端:`app.js`、`anim.js`、`decks.js`、`index.html`;新增 `frontend/i18n/`。
- 資料與工具:`data/cards.json`、新增 `data/cards.zh-TW.json`、`tools/translate_effects.py`、`tools/card_review_server.py`(若讀 `name_zh`)、`src/devil/cards.py`(`Card` 移除兩個欄位、`validate_deck`)。
- 伺服器:`api/app.py`(錯誤回應、`/api/card-text`)、`engine.py` 的 `deck.invalid`。
- 測試:字典完整、卡片文字涵蓋全部卡號、錯誤碼都有翻譯、既有測試中比對中文訊息的部分。
- 後續:簡中、日文、英文三個 change,排在部署之前(`todo.md`)。

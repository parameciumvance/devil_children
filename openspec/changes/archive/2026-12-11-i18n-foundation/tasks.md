## 1. 卡片文字拆檔

- [x] 1.1 先寫失敗測試:`cards.zh-TW.json` 涵蓋全部卡號、`name` 與 `names_zh.json` 相同;`/api/card-text/zh-TW` 與 404
- [x] 1.2 `translate_effects.py` 改寫 `cards.zh-TW.json`(含 `magic`、`race`);`cards.json` 移除 `name_zh`、`effect_zh`;`Card` 與驗證、核對工具、其他讀取處跟著改
- [x] 1.3 `GET /api/card-text/{lang}`

## 2. 錯誤與牌組檢查

- [x] 2.1 先寫失敗測試:錯誤回應有 `params`;`deck.invalid` 的 `problems` 是結構化的
- [x] 2.2 `IllegalCommand` / `RoomError` 的 `params` 與 `reason`、帶動態內容的錯誤、API 回應;`validate_deck()` 回 `{key, params}`

## 3. 前端字典

- [x] 3.1 `t()`、`languages.json`、`zh-TW.json`、`detectLang`、語言選單、載入順序
- [x] 3.2 抽出 `index.html`、`app.js`、`anim.js`、`decks.js` 的字串;卡名與效果文改讀卡片文字;錯誤依 `error.<code>` 查表;預組名 `deck.<id>`
- [x] 3.3 `describe()` 的 56 種事件改句型;改寫前後逐字比對
- [x] 3.4 測試:前端用到的 key 都在字典;前端原始碼(註解以外)沒有殘留的中日文字;每個錯誤碼都有翻譯

## 4. 驗證與文件

- [x] 4.1 `pytest` 全部通過(含慢測)
- [x] 4.2 瀏覽器:首頁、本機對戰、NPC 房、線上房、構築頁與改寫前的截圖比對;行動記錄逐字相同;錯誤提示;語言選單;沒有頁面錯誤
- [x] 4.3 `todo.md`(多語改成後續三個 change)、AGENTS.md 若提到 `name_zh` / `effect_zh`

## 5. 歸檔

- [x] 5.1 同步規格;更新 card-data、battle-api、battle-ui、deck-builder 的 design.md 與 capability map

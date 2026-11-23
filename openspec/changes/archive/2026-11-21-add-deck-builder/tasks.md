## 1. 後端

- [x] 1.1 `validate_deck`:同名以卡名累計、張數必須是正整數
- [x] 1.2 `POST /api/rooms`:`decks` 接受預組 id 或 `{name?, cards}`;`deck.bad_request` / `deck.invalid` / `deck.not_found`
- [x] 1.3 `GET /api/decks` 附 `cards`
- [x] 1.4 測試:自訂牌組開局、各種不合法的牌組、預組卡表

## 2. 前端

- [x] 2.1 `decks.js`:`DeckStore`、`validateDeckCards`、`encodeDeck` / `decodeDeck`
- [x] 2.2 `Builder`:卡池與篩選、加減張數、狀態列、儲存 / 另存 / 刪除、從預組複製、匯出 / 匯入牌組碼
- [x] 2.3 首頁:牌組選單列出預組與已儲存的合法牌組;「牌組構築」按鈕
- [x] 2.4 Playwright:從預組複製、篩選與搜尋、同名第 5 張被擋、儲存、牌組碼來回一致、不足 40 張的提示、回首頁後選單出現新牌組並用它開局

## 3. Reconciliation

- [x] 3.1 新增 `deck-builder` 的 spec / design;更新 `battle-api`、`battle-ui` 的 spec / design 與 capability map;`docs/pending-decisions.md` K 節;歸檔

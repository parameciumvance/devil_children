## Why

目前只能用兩副預組對戰。163 張卡都能用之後,要能自己組牌才測得到全部的卡,也才是這個遊戲的玩法。這是開發順序的第 5 步。

## What Changes

- 新的「牌組構築」頁:瀏覽 163 張卡(依類型、屬性、文字篩選)、加減張數、即時檢查構築規則(40 張以上;魔源以外同名卡最多 4 張)。
- 牌組存在瀏覽器的 localStorage(可存多副、另存、刪除、從預組複製);伺服器不儲存牌組。
- 牌組碼(`DC1:FD-053x3,…`)匯出 / 匯入,用來交換牌組。
- 建房時每副牌組可以是預組的 id,或直接附上卡表;伺服器以 `validate_deck` 檢查。
- `GET /api/decks` 附上每副預組的卡表(供「從預組複製」)。
- 同名卡的上限改以卡名計算(之後不同卡號的再版也算同一種)。

## Capabilities

### New Capabilities

- `deck-builder`:牌組構築頁、瀏覽器儲存、牌組碼。

### Modified Capabilities

- `battle-api`:建房接受自訂牌組;預組清單附卡表。
- `battle-ui`:首頁的牌組選單列出預組與已儲存的合法牌組,並有進入構築頁的按鈕。

## Impact

- 後端:`api/app.py` 的 `_deck_ids`、`cards.py` 的 `validate_deck`(同名以卡名計)。
- 前端:新檔 `frontend/decks.js`(`DeckStore`、`Builder`、驗證與牌組碼);`index.html` 新增 `#builder` 區塊,`#modal` / `#toast` 移到各頁共用;`app.js` 首頁選單。

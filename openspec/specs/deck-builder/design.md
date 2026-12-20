# deck-builder Design

## 結構

- `frontend/decks.js`:`DeckStore`(localStorage)、`validateDeckCards`、`encodeDeck` / `decodeDeck`(純邏輯,不碰 DOM)與 `Builder`(構築頁的狀態與畫面)。依賴 `i18n.js` 的 `t`、`langSelect` 與 `app.js` 的全域(`CARDS`、`PRESETS`、`el`、`cardImg`、`cardName`、`presetName`、`zoomCard`、`toast`、`show`、`refreshDeckSelects`)。
- `validateDeckCards` 回 `[{key, params}]`,與伺服器 `validate_deck` 的結構與 key 相同;`deckProblemText` 依目前語言組成說明(同名卡的 `name_ja` 換成目前語言的卡名)。
- `index.html` 的 `#builder` 區塊由 `Builder.render()` 整個重畫;卡池另有 `renderPool()`,搜尋輸入時只重畫卡池(輸入框不會失去焦點)。
- 伺服器端沒有牌組的儲存;開局時的檢查在 `api/app.py` 的 `_deck_ids`(見 battle-api design)。

## 資料

```
localStorage["dc-decks"] = [{ id, name, cards: [{id: 卡號, count}], updated_at }]
牌組碼 = "DC1:" + "<卡號>x<張數>" 以逗號相連(依卡號排序),例 DC1:FD-053x3,FD-162x9
```

- 不合法的牌組也可以存(編輯到一半);首頁的選單(`refreshDeckSelects`)只列 `validateDeckCards` 通過的。
- 首頁選單的值是 `preset:<id>` 或 `saved:<id>`;開局時 `deckSpec` 把後者轉成 `{name, cards}` 送給伺服器。

## 畫面

- 上方列:回首頁、牌組選單((新牌組)/ 已儲存的 / 從預組複製)、名稱、儲存、另存新牌組、刪除、匯出 / 匯入牌組碼、語言選單(靠右;有未儲存的變更時切換前先確認)。
- 左:類型與屬性的篩選鈕、產品篩選(見「產品篩選」)、搜尋(卡號、日文卡名與效果文、目前語言的卡名與效果文、種族;`searchText()`)、卡池(依卡號排序);點卡加一張,右鍵或「詳」放大(放大檢視在卡圖旁列出資料與效果文,見 battle-ui design;構築頁看效果文靠它,使用者 2026-12-09 從三個方案中選的,沒有做常駐面板或滑鼠移入預覽);已在牌組中的卡加框並標張數。
- 右:狀態列(合法時「共 N 張(合法)」,否則列出每一條違規)與依類型分組的清單:每列是卡圖縮圖(40×58,`cardImg(id, "thumb")`,點它或卡名開放大檢視)、張數、卡名、− / +(同名達 4 張時 + 停用)。縮圖放在列中、不改成格狀,保留張數與加減(change `builder-deck-thumbnails`,2026-12-11,Inferred);一副約 19 列,右欄要捲動。
- 800px 以下改成上下排。
- `#modal` 與 `#toast` 在 `index.html` 移到各區塊之外,構築頁也能用放大檢視與提示。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 牌組存 localStorage,伺服器零儲存;牌組碼是純文字 | Pending Confirmation(agent 2026-11-21) | 沿用 gash_card_battle;沒有帳號系統。見 `docs/pending-decisions.md` K 節 |
| 同名卡以日文卡名計(魔源不限) | Pending Confirmation(agent 2026-11-21) | 說明書寫「同名卡」;為之後的再版卡預留 |
| 沒有張數上限 | Pending Confirmation(agent 2026-11-21) | 說明書只寫 40 張以上 |
| 隨機生成的比例:仲魔 16(費用 7 / 6 / 3)、降魔 6、魔裝 3、封魔 1、魔源 14(金幣 1,寶石依紅藍費用比例) | Inferred(agent 2026-12-18,使用者核准提案) | 取自 7 副預組的平均;使用者要「合理比例」 |
| 隨機生成不考慮屬性、主題與卡片搭配 | Project Decision(使用者 2026-12-18 核准提案) | 使用者要的是合法、比例合理;搭配列為不做 |
| 產品篩選照 gash:單選、產品圖網格;類型、屬性的篩選鈕不改 | Project Decision(使用者 2026-12-19) | 使用者要求參考 gash;其他篩選沒有要求 |

## 隨機生成(change `random-deck`)

- 生成在伺服器 `src/devil/deckgen.py`:`generate_deck(rng, cards)` 依 `SLOTS`(類型、召喚費用合計的範圍、張數)逐格填:洗亂該格的卡池,依序取還沒選過的日文卡名,每種 1 或 2 張(不超過該格剩下的張數),填滿為止。仲魔 1–2 / 3–4 / 5 以上 = 7 / 6 / 3,降魔 6、魔裝 3、封魔 1。
- 魔源:金幣 1 張;紅 / 藍寶石 13 張,紅 = `round(13 × R / (R + B))`(R、B 是其他 26 張的紅、藍費用合計),限制在 3–10;R + B = 0 時紅 7。卡號取該種魔源依卡號的第一張。
- 同名只選一種卡號、每種最多 2 張,所以不會違反同名上限;`tests/test_deckgen.py` 以 200 個種子驗證合法與比例。
- 構築頁的選單在「(新牌組)」之後有「隨機生成一副」:選了(有未儲存的變更時先確認)呼叫 `generateDeck()`,`deck = {name, cards}`、`dirty = true`;重畫後選單回到「(新牌組)」,所以可以再選一次重新生成。

## 產品篩選(change `product-filter`)

- `Builder.productFilter()` 產生一顆按鈕(`#builder-product`)與浮在卡池上的網格(`#builder-products`,不把卡池往下推);清單是 `PRODUCTS`,圖是 `/products/<代號>.webp`,載入失敗時移除圖、只留名稱。
- 選擇存在 `Builder.filter.product`(空字串 = 全部),`pool()` 以 `c.sets.includes(product)` 篩選。開關狀態不存:選擇後 `render()` 重畫即收起,焦點回到按鈕。點外面、按 Esc 由 `closeProducts()` 收起(`decks.js` 檔尾的兩個 document 監聽)。
- 降魔傳的圖是三個包裝等高並排,主產品(補充包)在最左;來源見 `frontend/products/README.md`。
- 瀏覽器檢查(2026-12-19,四種語言,寬 1400 / 768 / 390):展開、選擇、再點取消、Esc 與點外面收起、與類型同時篩選、缺圖。

## 驗收方式

Playwright 腳本:從預組複製 → 篩選與搜尋 → 同名第 5 張被擋 → 儲存 → 牌組碼來回一致 → 減到 38 張的提示 → 回首頁選單出現新牌組 → 用它開局。後端的檢查在 `tests/test_api.py`、`tests/test_cards.py`。

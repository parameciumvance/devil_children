## Why

使用者 2026-12-19 要求:構築頁的卡池篩選要能選產品,而且有產品圖,參考 gash_card_battle。現在只能依類型、屬性篩選與文字搜尋,看不出哪張卡出自哪個產品。

## What Changes

- `data/cards.json` 每張卡多一個 `sets`(收錄產品的代號清單)。目前只有一個產品 `goumaden`(降魔傳),205 張都屬於它:兩款起始包(黑之傳承、赤之傳承)與轉卡機版都不另外列(使用者 2026-12-19)。之後收錄其他系列時再加。
- 構築頁的篩選區多一顆「產品」按鈕,點了展開產品圖的網格(做法照 gash):單選、有「全部」、再點一次取消、點外面收起;按鈕上顯示目前選的產品。和類型、屬性、搜尋同時符合。
- 產品圖放 `frontend/products/<代號>.webp`,取自使用者的 `DevilChildrenTCG/package/`;降魔傳是補充包、黑之傳承、赤之傳承三個包裝(主產品在最左)拼成一張。
- 產品名稱四種語言。
- **不做**:把類型、屬性的篩選也改成 gash 的圖示徽章;金手指的卡片搜尋;稀有度;尚未收錄的系列(包裝圖已有,收錄卡片時再加)。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 新增「收錄產品」。
- `deck-builder`: 新增「依產品篩選卡池」。

## Impact

- `data/cards.json`、`src/devil/cards.py`(載入驗證)、`frontend/decks.js`、`frontend/style.css`、i18n 四種語言(簡中用工具產生)、`frontend/products/`(新)。
- 產品圖進 git 與映像檔(照 gash);卡圖仍然不進。

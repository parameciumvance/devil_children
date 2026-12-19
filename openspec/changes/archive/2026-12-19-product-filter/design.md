## Context

動機見 proposal.md。參考 gash_card_battle 的 `renderCardPoolFilters`(`frontend/app.js`)、`frontend/products/`、`cards.json` 的 `sets`。

## Goals / Non-Goals

**Goals:** 以產品圖篩選卡池;之後加系列只要補 `sets`、圖與名稱。

**Non-Goals:** 改寫現有的類型、屬性篩選。

## Decisions

- **D1 資料放 `cards.json` 的 `sets`**(同 gash),不放前端設定:收錄產品是卡片資料,一張卡可以屬於多個產品。代號與順序的清單在 `src/devil/cards.py`,載入時驗證。
- **D2 起始包與轉卡機版併入降魔傳**(Project Decision,使用者 2026-12-19):起始包完整卡表找不到,代理版卡表也把兩者合列為「黑之傳承及降魔傳」,不區分。
- **D3 產品圖**:`DevilChildrenTCG/package/` 的 `DCG_Expansion_Pack`、`DCG_Black_Legend_Starter_Pack`、`DCG_Red_Legend_Starter_Pack` 三張,等高並排,主產品(補充包)在最左(使用者 2026-12-19)。
- **D4 圖進 git**(同 gash):包裝的縮圖,高 384px。
- **D5 網格浮在卡池上**,不把卡池往下推;開關狀態不存,切換篩選時整頁重畫後仍保留選擇。

## Risks / Trade-offs

- 產品圖是原廠包裝的照片,會出現在公開的 repo 與映像檔;不想公開時可改放卡圖的 volume,但要另外上傳。

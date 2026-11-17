# battle-ui Design

## 結構

`frontend/index.html`、`style.css`、`app.js`,vanilla JS,沒有建置步驟。首頁(選雙方預組與先攻)與對戰畫面在同一頁切換。

## 資料流

- 啟動時讀 `/api/cards`(卡號 -> 卡片定義)與 `/api/decks`。
- 每次指令或金手指的回應都帶完整快照,前端以它整個重畫盤面,並把回應的事件附加到行動記錄;沒有增量更新。
- 行動記錄需要已離場的卡名,所以前端累積一份 uid -> 卡號的對照(每次快照中看得到的卡都記下)。
- 房號與兩個 token 存在 `localStorage`(`dc-local-room`);重新整理時以 `GET /state` 與 `GET /events` 重建,失敗就清掉並回首頁。

## 操作模型

```
點手牌 / 場上仲魔 / 魔源 --> 從 legal 篩出與這個 uid 有關的指令
    (card == uid;swap 的 target == uid;attack 則是點己方交戰區仲魔)
  --> 浮動選單列出動作 --> 以該指令 player 的 token 送出 --> 以回應的快照重畫
```

- 放置封魔要再選一張送進墓地的魔源(上或下魔力場皆可),選單第二層列出;攻擊備戰區時,每個可攻擊目標是一個選單項目。
- 有可用動作的卡加黃框;「結束回合」只在 `legal` 含 `end_turn` 時可按。
- 錯誤以提示框顯示伺服器的中文訊息與錯誤碼。
- 事件的中文說明在 `app.js` 的 `describe`;不認得的事件類型會原樣印出 JSON,方便發現漏網。
- 盤面上方是玩家 2、下方是玩家 1,回合玩家那一半加框,不翻轉視角。魔源以紅 / 藍 / 金色塊表示;仲魔顯示攻擊力、剩餘 HP、傷害、得點,以及調和張數、狀態、結界、魔裝的標籤;橫置轉 90 度,沉睡轉 180 度。

## 驗收方式

目前沒有進 pytest 的瀏覽器測試。畫面以 Playwright 腳本驅動 headless Chromium 驗收(實際點擊與依 `legal` 隨機下指令打完整局);dev 依賴含 `playwright`,WSL 需先 `playwright install-deps chromium`。

## Why

開發順序的第 6 步:讓兩個人各用自己的瀏覽器對戰(使用者 2026-11-26 指示)。目前只有本機雙方與對 NPC。另依使用者要求,把回首頁改成左上角的圖示。

## What Changes

- 新模式 `online`:建房者拿到房號與加入連結,對手以房號加入後開局,先攻隨機。
- WebSocket 推送:每批事件依各自視角推給房間的連線;重連時補上錯過的事件;快照帶雙方的連線狀態。
- 棄權(線上房與 NPC 房)。
- 閒置 2 小時的房間在建立新房間時回收。
- 前端:首頁的線上模式、等待畫面、依自己的座位擺放盤面(自己在下)、投降按鈕、對手離線提示;頂列左上角的回首頁圖示取代原本的文字按鈕。
- **這一版不做**(參考專案 gash_card_battle 有,留待之後):回合計時與逾時代打、對手沒有回應的判定、觀戰、暱稱、牌桌。

## Capabilities

### New Capabilities

- `online-room`: 房號約戰、token 身分、推送連線、斷線重連、連線狀態、棄權、閒置回收。

### Modified Capabilities

- `battle-api`: 建房支援 `online` 模式;事件記錄支援 `since`,回應帶 `seq`。
- `game-engine`: 新增棄權。
- `battle-ui`: 線上對戰的首頁與對戰畫面、投降、回首頁圖示。

## Impact

- `src/devil/api/app.py`、`rooms.py`;`src/devil/engine/engine.py`(`forfeit`)。
- `frontend/index.html`、`app.js`、`style.css`。
- 新測試 `tests/test_api_online.py`。
- 部署:WebSocket 需要反向代理放行升級連線;房間只在單一行程的記憶體內,不能開多個 worker。

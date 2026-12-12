## Why

線上對戰(online-room)做完後,對手關掉分頁或放著不動時,另一方只能投降或乾等(online-room design 的已知風險)。使用者 2026-12-08 指示補上計時與「沒有回應」的處理。

## What Changes

- 線上房建房時可選計時:不計時、30、60、120 秒。每個被接受的指令之後重新計時。
- 逾時由伺服器代送預設指令(結束回合、保留手牌、不翻封魔、不使用可選效果;非選不可時取第一個合法選項),事件記錄多一筆 `timed_out`。逾時不判負。
- 判定「沒有回應」:計時房連續被代打 2 次;不計時房輪到的一方沒有連線滿 60 秒。另一方可以結束對局(獲勝,原因 `absent`)或繼續等。
- 雙方都沒有回應時關閉房間。
- 前端:建房的計時選項、頂列的倒數、對手沒有回應時的兩個按鈕、房間被關閉時回首頁。
- NPC 房與本機房不計時。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `online-room`: 建房的計時選項;新增計時與逾時代打、沒有回應的判定與處理、關閉房間。
- `game-engine`: 棄權可以指定結束原因(`absent`)。
- `battle-ui`: 計時選項、倒數、沒有回應的提示與按鈕。

## Impact

- `src/devil/api/rooms.py`、`app.py`,新增 `autoplay.py`;`src/devil/engine/engine.py`(`forfeit` 的 `reason`)。
- `frontend/index.html`、`app.js`、`style.css`。
- 新測試 `tests/test_api_timer.py`。
- 伺服器多一個每秒執行的背景工作(FastAPI lifespan)。

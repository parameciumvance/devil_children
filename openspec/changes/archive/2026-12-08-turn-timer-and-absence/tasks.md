## 1. 伺服器

- [x] 1.1 引擎 `forfeit(game, player, reason)`
- [x] 1.2 房間層:計時選項、期限、連續逾時次數、沒有連線的起點、`unresponsive`;可替換的時鐘
- [x] 1.3 `autoplay.default_command`:逾時代打的預設指令
- [x] 1.4 API:建房的 `timer_seconds`、快照的 `timer_seconds` / `time_left` / `unresponsive`、背景檢查 `tick`、`/absence`、4404 關閉房間
- [x] 1.5 測試 `tests/test_api_timer.py`

## 2. 前端

- [x] 2.1 首頁的計時選項
- [x] 2.2 頂列倒數
- [x] 2.3 行動記錄的逾時、對手沒有回應的提示與按鈕、結束畫面
- [x] 2.4 房間被關閉(4404)時回首頁

## 3. 驗證

- [x] 3.1 `pytest` 通過
- [x] 3.2 瀏覽器(兩個獨立的 context;計時相關以加速的時鐘):倒數、連續逾時 → 繼續等 → 結束對局、雙方都不動 → 房間關閉、不計時房輪到的人關掉分頁 → 結束對局
- [x] 3.3 瀏覽器回歸:本機雙方與 NPC 模式

## 4. 歸檔

- [x] 4.1 同步規格;更新 online-room、battle-ui、game-engine 的 design.md 與 capability map

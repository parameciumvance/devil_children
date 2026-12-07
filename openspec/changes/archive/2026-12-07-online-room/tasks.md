## 1. 伺服器

- [x] 1.1 引擎 `forfeit(game, player)`
- [x] 1.2 房間層:線上房(開局前沒有對局)、加入、連線清單、閒置回收
- [x] 1.3 API:`online` 建房、`/join`、`/forfeit`、`events?since`、回應帶 `seq`、`/ws` 推送與連線狀態
- [x] 1.4 測試 `tests/test_api_online.py`(建房 / 加入 / 錯誤、身分、推送的視角過濾、重連、連線狀態、棄權、回收)

## 2. 前端

- [x] 2.1 首頁的線上模式、加入連結、等待畫面
- [x] 2.2 推送連線、依序演出、自動重連、依座位擺放、「你 / 對手」
- [x] 2.3 投降、對手離線提示
- [x] 2.4 頂列左上角的回首頁圖示

## 3. 驗證

- [x] 3.1 `pytest` 通過
- [x] 3.2 瀏覽器:兩個獨立的瀏覽器建房、用連結加入、輪流操作、重新整理接回、離開再返回、投降、第三人加入被拒
- [x] 3.3 瀏覽器回歸:本機雙方隨機對局 7 局、NPC 模式

## 4. 歸檔

- [x] 4.1 同步規格;新增 online-room 的 design.md;更新 battle-api、battle-ui、game-engine 的 design.md 與 capability map

## 1. 服務

- [x] 1.1 `src/devil/api/rooms.py`:`Room`、`RoomStore`(建房、房號與 token、依 token 找玩家);以單元測試驗證房號格式與 token 對應
- [x] 1.2 `src/devil/api/views.py`:`snapshot(game, viewer)`、`filter_events(events, viewer)`;以 `tests/test_api_views.py` 驗證 spec「對局快照」「依觀看者過濾」的情境(含觀看者 0 / 1)
- [x] 1.3 `src/devil/api/app.py`:`POST /api/rooms`、`POST /commands`、`GET /state`、`GET /events`、`GET /api/decks`、`GET /api/cards`、靜態檔;以 `tests/test_api.py`(FastAPI TestClient)驗證 battle-api 的全部情境,錯誤碼精確比對,非法指令後狀態不變
- [x] 1.4 `src/devil/api/debug.py` 與 `POST /debug`:四種操作與 `debug_edit` 留痕;以 `tests/test_api_debug.py` 驗證 local-test-mode 的全部情境(含超出範圍被拒且狀態不變)

## 2. 前端

- [x] 2.1 `frontend/index.html` / `style.css`:首頁(選雙方預組)與盤面版面;開服務後在瀏覽器確認雙方各區域都顯示
- [x] 2.2 `frontend/app.js`:讀取快照畫盤面(卡圖、仲魔數值 / 傷害 / 狀態、疊放與魔裝、得點、回合標示)、墓地檢視、重新整理後回到同一局;在瀏覽器確認
- [x] 2.3 操作:點選卡片依 `legal` 列出動作、攻擊備戰區選目標、結束回合、錯誤碼中文說明、遊戲結束畫面;在瀏覽器實際打完一局確認
- [x] 2.4 行動記錄的中文事件說明與金手指面板;在瀏覽器確認加卡、加魔源、調得點與傷害都反映在盤面與記錄

## 3. 驗收

- [x] 3.1 `.venv/bin/python -m pytest tests -q` 全部通過;開服務用兩副預組在瀏覽器從開局打到有人勝利

## 4. Reconciliation

- [ ] 4.1 同步 delta spec 到 `openspec/specs/battle-api/`、`battle-ui/`、`local-test-mode/` 的 `spec.md`,並各寫 `design.md`(現行設計與行為決定與理由)
- [ ] 4.2 更新 `openspec/capability-map.md` 三個 capability 的覆蓋程度與狀態,然後歸檔

## 1. 版本號

- [x] 1.1 先寫失敗測試:`GET /api/meta` 未設定時是 `dev`、設定 `DEVIL_VERSION` 時是該值
- [x] 1.2 `/api/meta`;首頁顯示版本號(各語言字典加 `ui.home.version`,簡中由工具產生),取得失敗時留空

## 2. 映像檔

- [x] 2.1 `requirements.lock`、`requirements-dev.lock`(`uv pip compile --generate-hashes`);README 寫更新方式
- [x] 2.2 `Dockerfile`(python:3.12-slim 釘 digest、依 lock 安裝、editable 安裝專案、`DEVIL_VERSION`、單一 uvicorn)與 `.dockerignore`
- [x] 2.3 測試:`.dockerignore` 沒有排掉映像檔要的檔案(`src/`、`frontend/` 的程式與字典、`data/` 的卡片與牌組),有排掉卡圖、測試、工具、文件
- [x] 2.4 本機建置並啟動映像檔(有 Docker 時):首頁、卡圖(掛 volume)、`/api/meta`、一局線上對戰;沒有 Docker 時記下,改在 VPS 上驗

## 3. 編排與 CI

- [x] 3.1 `docker-compose.yml`:`app`(volume、標籤、healthcheck)與 `cloudflared`(`TUNNEL_TOKEN` 必填),不發布埠,不含 watchtower;註解說明沿用 gash 的 watchtower
- [x] 3.2 `.github/workflows/test.yml` 與 `deploy.yml`(權限、觸發條件、action 釘 SHA)
- [x] 3.3 測試:workflow 的觸發條件與權限;compose 不發布埠、帶標籤、token 必填

## 4. 卡圖同步

- [x] 4.1 先寫失敗測試(以假的 Remote 取代 ssh):只補缺的、重傳指定的、已同步、不刪 VPS 上多的
- [x] 4.2 `tools/vps.py cards`

## 5. 文件與公開前的處理

- [x] 5.1 `README.md`:專案簡介、開發方式、部署的一次性設置(GitHub 公開倉庫與 GHCR 套件設為公開、parameciumvance.com 加進 Cloudflare 與建立通道、VPS 部署目錄與 `.env`、上傳卡圖、確認 gash 的 watchtower)、發布流程、已知限制
- [x] 5.2 請使用者決定歷史中的照片與提交者 email 的處理(design.md「公開倉庫前的處理」),依決定執行或記錄(2026-12-12:照樣公開,不改寫歷史)
- [x] 5.3 `todo.md`、`AGENTS.md`(發布方式、卡圖同步)
- [x] 5.4 `pytest` 全部通過

## 6. 上線(使用者操作,agent 依 README 協助)

歸檔時(2026-12-12)還沒做,移到 `todo.md`「部署」,依 README「一次性設置」進行。

- [ ] 6.1 建立 GitHub 公開倉庫並推送 `main`、`dev`
- [ ] 6.2 Cloudflare 網域與通道、VPS 部署目錄與 `.env`、卡圖上傳
- [ ] 6.3 打第一個版號(`dev` 併入 `main`、`v0.1.0`),確認 `/api/meta`、首頁與兩人線上對戰

## 7. 歸檔

- [x] 7.1 同步規格;新增 docker-deployment 的 design.md,更新 battle-api、battle-ui 的 design.md 與 capability map

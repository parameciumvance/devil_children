## Why

線上房、計時、封魔的自動 pass,目前都只在本機用兩個分頁驗過。要和朋友對打,需要一個外面連得進來的網址。多語已完成(使用者 2026-12-11 決定先做多語、再部署)。照 gash_card_battle 的 docker-deployment 做,但只做最小可上線版(使用者 2026-12-12 決定)。

## What Changes

- **映像檔**:production `Dockerfile`,單一 uvicorn 行程。
  - 依帶 hash 的 lock 檔(`requirements.lock`)安裝相依,基底映像檔以 digest 釘住。
  - 映像檔不含卡圖、測試、工具與文件。
  - 版本號由 build arg 帶入。
- **`GET /api/meta`**:回傳版本號,也是容器的健康檢查端點。首頁顯示版本號。
- **`docker-compose.yml`**:`app`(卡圖放在 named volume)與 `cloudflared`(Cloudflare Tunnel)兩個服務,都不發布埠。
  - 自動更新沿用同一台 VPS 上 gash 既有的 watchtower(它管理主機上所有帶啟用標籤的容器),不另開第二個。
- **CI(GitHub Actions)**:
  - push 或 PR 到 `main` / `dev` 時,只跑全套測試。
  - 推 `v*` tag 時,先測試,再建置映像檔並推到 GHCR(標版號與 `latest`)。
  - CI 不持有任何連進 VPS 的憑證。
- **`tools/vps.py cards`**:經 ssh 把 VPS 上還沒有的卡圖傳進 volume,不重啟容器。
- **README**:部署的一次性設置。包括建立 GitHub 公開倉庫、新網域 parameciumvance.com 加進 Cloudflare 並建立通道、VPS 部署目錄與 `.env`、上傳卡圖、發布流程。
- **公開倉庫前的檢查**:倉庫會公開(使用者 2026-12-12 決定),第一次推送前要處理 git 歷史裡不宜公開的內容(說明書與場地墊的照片、提交者 email),做法請使用者決定。

不在範圍內(之後再做):更新內容(release note)頁、維護公告、正式站狀態查詢、Dependabot。

## Capabilities

### New Capabilities

- `docker-deployment`:production 映像檔、CI 的測試與發布、VPS 上的容器編排與自動更新、經 Cloudflare Tunnel 對外、卡圖同步。

### Modified Capabilities

- `battle-api`:新增 `GET /api/meta`(版本號)。
- `battle-ui`:首頁顯示版本號。

## Impact

- 新增:`Dockerfile`、`.dockerignore`、`docker-compose.yml`、`requirements.lock`、`requirements-dev.lock`、`.github/workflows/test.yml`、`.github/workflows/deploy.yml`、`tools/vps.py`、`README.md`、對應的測試。
- 修改:`src/devil/api/app.py`(`/api/meta`)、`frontend/index.html` 與 `app.js`(首頁版本號)、各語言字典(版本號的字串)。
- 外部(由使用者操作,README 說明步驟):
  - GitHub 公開倉庫與 GHCR 套件。
  - Cloudflare 的網域與通道。
  - VPS 上的部署目錄、`.env`、卡圖 volume。
- 部署後,每次發布(推 `v*` tag)重啟 `app`,當下進行中的對局都會消失。房間狀態只存在單一行程的記憶體。

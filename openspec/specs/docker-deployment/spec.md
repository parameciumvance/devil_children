# docker-deployment Specification

## Purpose
正式站的部署:production 容器映像檔、CI 的測試與發布、VPS 上的容器編排與自動更新、經 Cloudflare Tunnel 對外服務,以及卡圖同步。

## Requirements

### Requirement: Production 容器映像檔
專案 SHALL 提供 production `Dockerfile`:基底映像檔 MUST 以 digest 指定;相依 MUST 依帶 hash 的 lock 檔安裝(hash 不符就建置失敗),只含 `pyproject.toml` 的核心相依與建置專案用的 setuptools;進入點是單一 uvicorn 行程(不帶 `--reload`、不用多 worker)。映像檔 MUST NOT 含卡圖、測試、工具、文件與規格。映像檔 SHALL 以 build arg `DEVIL_VERSION` 帶入版本號並設為同名環境變數。房間狀態存在行程記憶體,服務 MUST NOT 以多 worker 或多 replica 執行。

#### Scenario: 映像檔不含開發用的檔案
- **WHEN** 建置 production 映像檔
- **THEN** 映像檔內沒有 `tests/`、`tools/`、`docs/`、`openspec/`、`frontend/assets/cards/` 的內容,也沒有 `pytest`、`playwright` 等開發用套件

#### Scenario: 容器啟動即提供服務
- **WHEN** 以此映像檔啟動容器並掛上卡圖 volume
- **THEN** 瀏覽器可連上首頁、看到卡圖,並能建立線上房完成一局對戰

#### Scenario: 映像檔帶版本號
- **WHEN** 以 build arg `DEVIL_VERSION=v0.1.0` 建置並啟動容器
- **THEN** `GET /api/meta` 的 `version` 是 `v0.1.0`

### Requirement: CI 的測試與發布
CI SHALL 區分兩種流程:push 或 pull request 到 `main`、`dev` 時只執行全套測試,MUST NOT 建置或推送映像檔;推送符合 `v*` 的 tag 時,先執行全套測試,通過後才建置映像檔並推到 GHCR,標上該版號與 `latest`。CI 的 token 權限 MUST 預設為無,只在需要的 job 開啟(測試唯讀、推送映像檔 `packages: write`)。CI MUST NOT 持有任何能連進 VPS 的憑證。

#### Scenario: 一般 push 只跑測試
- **WHEN** push commit 到 `dev`
- **THEN** CI 執行全套測試,不建置映像檔,線上服務不受影響

#### Scenario: 打版號 tag 發布
- **WHEN** 推送 tag `v0.1.0`,且測試通過
- **THEN** CI 推送 `ghcr.io/<owner>/devil_children:v0.1.0` 與 `:latest`

#### Scenario: 測試失敗不發布
- **WHEN** 推送 tag `v0.1.1`,但測試失敗
- **THEN** CI 不建置映像檔,線上服務維持原版本

### Requirement: VPS 上的容器編排與自動更新
VPS 部署目錄的 `docker-compose.yml` SHALL 有 `app` 與 `cloudflared` 兩個服務,兩者都帶 watchtower 的啟用標籤,由同一台主機上既有的 watchtower 輪詢 GHCR、自動拉取新版並重啟;本專案 MUST NOT 另開 watchtower。`app` SHALL 以 `GET /api/meta` 做健康檢查,卡圖 SHALL 放在掛到 `/app/frontend/assets/cards` 的 named volume。重啟 `cloudflared` MUST NOT 連帶重啟 `app`。

#### Scenario: 新版自動生效
- **WHEN** GHCR 出現新的 `latest` 映像檔
- **THEN** 下一次輪詢後 `app` 換成新版,`/api/meta` 回報新版號,不需人工或 CI 連線

#### Scenario: 更新映像檔不影響卡圖
- **WHEN** `app` 換成新版映像檔
- **THEN** 卡圖仍在 volume 中,首頁與對局的卡圖照常顯示

### Requirement: 經 Cloudflare Tunnel 對外服務
服務 SHALL 經 Cloudflare Tunnel 對外:`cloudflared` 主動向 Cloudflare 建立連線,公開網域的請求經通道轉送到 `app`。compose 內任何服務 MUST NOT 發布埠到主機;HTTPS 由 Cloudflare 處理。通道 MUST 正確轉發 WebSocket(`/api/rooms/{code}/ws`)。通道 token MUST 只存在 VPS 部署目錄的 `.env`,不進 repo;未設定時 `docker compose up` MUST 失敗並指出缺少 `TUNNEL_TOKEN`。

#### Scenario: 以 HTTPS 對戰
- **WHEN** 兩個瀏覽器開啟公開網域的 `https://` 網址,一方建立線上房、另一方加入
- **THEN** 雙方經 `wss://` 完成一局對戰

#### Scenario: 缺少通道 token
- **WHEN** 部署目錄沒有設定 `TUNNEL_TOKEN` 就執行 `docker compose up -d`
- **THEN** 指令失敗並指出缺少 `TUNNEL_TOKEN`,不啟動任何容器

### Requirement: 卡圖同步
`tools/vps.py cards` SHALL 經 ssh 比對 VPS 卡圖 volume 已有的檔案與本機 `frontend/assets/cards/` 的檔案,只上傳 VPS 上沒有的;指定卡號重傳時,這些卡 SHALL 覆蓋 VPS 上的檔案。上傳前 SHALL 列出要上傳的檔案與數量,沒有要上傳的檔案時 SHALL 說明並結束;上傳後 SHALL 回報 VPS 上的檔案總數。只存在於 VPS 的檔案 MUST NOT 被刪除;同步 MUST NOT 重啟任何容器,VPS 上 MUST NOT 留下暫存檔。

#### Scenario: 只補缺的卡
- **WHEN** 本機有 FD-001 與 FD-002 的卡圖,VPS 只有 FD-001
- **THEN** 只上傳 FD-002,VPS 上的 FD-001 不變,回報的總數多 1

#### Scenario: 重傳指定的卡
- **WHEN** 指定重傳 FD-001,VPS 上已有 FD-001
- **THEN** VPS 上的 FD-001 換成本機的檔案

#### Scenario: 已經同步
- **WHEN** VPS 上已有本機全部的卡圖
- **THEN** 不上傳任何檔案,並說明已經同步

### Requirement: 發布前檢查更新內容
推送 `v*` tag 時,CI SHALL 在建置映像檔之前確認更新內容(battle-ui「更新內容」)的最新一版等於該 tag。不相等時 MUST NOT 建置或推送映像檔,並 SHALL 在記錄中說明缺少的版本。

#### Scenario: 有寫更新內容
- **WHEN** 更新內容的最新一版是 v1.2.0,推送 tag `v1.2.0`,且測試通過
- **THEN** 檢查通過,照常建置並推送映像檔

#### Scenario: 忘了寫
- **WHEN** 更新內容的最新一版是 v1.2.0,推送 tag `v1.2.1`
- **THEN** 不建置映像檔,線上維持原版本,記錄指出缺少 v1.2.1

#### Scenario: tag 打成舊版號
- **WHEN** 更新內容的最新一版是 v1.2.0,推送 tag `v0.2.8`
- **THEN** 不建置映像檔,記錄指出最新一版是 v1.2.0

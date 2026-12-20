# docker-deployment 設計

來源 change:`docker-deployment`(2026-12-12)。操作步驟在 `README.md`「部署」。

## 概觀

- 正式站 https://devil-children.parameciumvance.com(子網域;根網域 parameciumvance.com 是使用者的品牌網域,留給其他服務),和 gash_card_battle 同一台 VPS。
- 映像檔推到 GHCR(`ghcr.io/parameciumvance/devil_children`);VPS 上 gash 的 watchtower 約 5 分鐘輪詢一次,看到新版就拉取、重啟。
- 對外走 Cloudflare Tunnel,VPS 不開任何 inbound 埠;CI 只負責測試與 build + push,不連進 VPS。
- 實作:`Dockerfile`、`.dockerignore`、`docker-compose.yml`、`.github/workflows/test.yml` 與 `deploy.yml`、`requirements*.lock`(由 `pyproject.toml` 與 `requirements-build.in` 產生)、`tools/vps.py`。
- 測試:`tests/test_deployment.py`(`.dockerignore`、compose、workflow 的關鍵條件)、`tests/test_vps_tool.py`(以假的 Remote 測卡圖同步)、`tests/test_api_meta.py`。

## 設計

### 映像檔

- **基底**:`python:3.12-slim`,以 digest 釘住。和開發環境同版本,避免測試和線上的直譯器不同。
- **相依**:用 `uv pip compile --generate-hashes` 由 `pyproject.toml` 產生兩份 lock 檔。
  - `requirements.lock`:只含核心相依,映像檔用。
  - `requirements-dev.lock`:加上 dev extras,CI 用。
  - 映像檔以 `pip install --require-hashes -r requirements.lock` 安裝,hash 不符就建置失敗。
  - 專案本身以 `pip install --no-deps --no-build-isolation -e .` 安裝;建置用的 setuptools 由 `requirements-build.in` 一併鎖進兩份 lock 檔。必須是 editable:路徑以 `__file__` 推算,非 editable 會把程式碼裝進 site-packages,算錯 `frontend/` 與 `data/` 的位置。
- **內容**:只 COPY `pyproject.toml`、`src/`、`frontend/`、`data/`。
  - `.dockerignore` 排除 `frontend/assets/cards/`、`tests/`、`tools/`、`docs/`、`openspec/`、`card`、`.venv` 等。
  - `data/card_review.json` 是核對記錄,前端不需要,一併排除。
- **版本號**:build arg `DEVIL_VERSION`(預設 `dev`)設成同名環境變數。
- **進入點**:`uvicorn devil.api.app:app --host 0.0.0.0 --port 8000`,單一行程,不加 `--reload`。

### `/api/meta` 與首頁版本號

- `GET /api/meta` 回 `{"version": <DEVIL_VERSION 或 "dev">}`。
- 這個端點同時當容器的健康檢查。不另外新增健康檢查專用端點,照 gash 的做法。
- 首頁的副標題下以小字顯示版本號(`ui.home.version`,例如「v0.1.0」)。`dev` 時也照樣顯示,本機開發看得出不是正式版。

### 卡圖

- 卡圖不進映像檔,也不進 git:版權屬於原廠,而且映像檔是公開的。
- compose 的 named volume `card-assets` 掛到 `/app/frontend/assets/cards`。路徑和開發時相同,程式不用改。
- 上傳用 `tools/vps.py cards`,照 gash `vps.py` 的做法精簡:
  - 經 ssh(`BatchMode`)對 VPS 部署目錄執行 `docker compose exec -T app`,先列出 volume 裡已有的檔名。
  - 本機 `frontend/assets/cards/` 有、VPS 沒有的檔案打成 tar,從 ssh 的 stdin 串流進容器解開。VPS 上不留暫存檔。
  - `--force 卡號…` 時,這些卡覆蓋 VPS 上的檔案。
  - 只存在於 VPS 的檔案不刪除,也不重啟容器。
  - 上傳前列出要傳的檔案與張數,上傳後回報 VPS 上的總數。
  - ssh 目標取 `DEVIL_VPS`(預設 `dev@dev-vps`,和 gash 相同的主機別名),部署目錄取 `DEVIL_VPS_DIR`(預設 `/opt/devil-children`)。

### 容器編排與自動更新

- `docker-compose.yml` 有兩個服務:
  - `app`:`ghcr.io/<owner>/devil_children:latest`。
  - `cloudflared`:`cloudflare/cloudflared:latest`,`tunnel --no-autoupdate run`。
  - 兩者都 `restart: unless-stopped`,帶 watchtower 啟用標籤,不發布任何埠。
  - `app` 的 healthcheck 用 python 打 `http://localhost:8000/api/meta`。
  - `cloudflared` 的 `TUNNEL_TOKEN` 用 `${TUNNEL_TOKEN:?…}`:`.env` 沒設定時直接失敗。
- **不另開 watchtower**:gash 的 watchtower 已經會更新本專案帶標籤的容器。兩個 watchtower 會重複輪詢,而且可能同時重啟同一個容器。代價是本專案的自動更新依賴 gash 的 compose。README 註明:如果 gash 的 watchtower 停用或加上 scope,本專案要自己加一個。
- **兩個專案各用一條通道**(各自的 token):網域不同(devil-children.parameciumvance.com 與 gash 的網域),分開管理,撤換 token 時互不影響。

### CI

- `test.yml`:push 或 PR 到 `main` / `dev`,以及被 `deploy.yml` 呼叫時執行。
  - 用 Python 3.12 依 `requirements-dev.lock` 安裝,跑 `pytest tests -q`(全套)。
  - `permissions: contents: read`。
- `deploy.yml`:推 `v*` tag 時執行。
  - 先呼叫 `test.yml`,通過後以 `tools/release_notes.py check <tag>` 確認更新內容的最新一版就是這個 tag(change `release-notes`),不同就不建置;再登入 GHCR、建置、推送 `:<tag>` 與 `:latest`,build arg 帶 tag 名稱。
  - 預設 `permissions: {}`,只在 build job 開 `packages: write`。
  - 第三方 action 以 commit SHA 釘住。
- **不做**:gash 的「分支已有 tag 時跳過測試」、GitHub Release。最小版先不做,測試只要 30 秒,重複跑的成本很低。
- 測試要確認兩件事:workflow 的觸發條件與權限照上面設定;映像檔要的檔案都沒被 `.dockerignore` 排掉。

### 公開倉庫前的處理

倉庫公開前確認過兩件事,使用者 2026-12-12 決定都照樣公開,不改寫歷史:

1. `docs/rule/` 的說明書與場地墊照片(1 張 jpg、3 張 webp),從第一個提交就在歷史裡。
2. 所有提交的作者 email。

### 版號與發布

- 第一次發布照 todo.md「定版」:`dev` 併入 `main`,打 `v0.1.0`。版號和併入 `main` 都等使用者指示。
- 次版號對應開放到第幾系列:第 2 系列「真王封印」是 v1.2.0,第 3 系列是 v1.3.0;同一系列內的功能與修正遞增最後一碼。v0.x 是第 1 系列時期的版號,不回頭改。
- 定版前在 `frontend/i18n/releases.<lang>.json` 最前面加入這一版(格式與畫面見 `battle-ui`),日期是發布當天。
- 推 tag 後約 5 分鐘內(watchtower 輪詢間隔),VPS 上的 `app` 更新;進行中的對局會消失。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 和 gash 同一台 VPS、Cloudflare Tunnel、公開倉庫、最小可上線版 | Project Decision(使用者 2026-12-12) | — |
| 網址用子網域 devil-children.parameciumvance.com,不佔用根網域 | Project Decision(使用者 2026-12-12) | parameciumvance.com 是品牌網域,之後其他服務也要用 |
| 沿用 gash 的 watchtower,不另開 | Inferred(agent 2026-12-12) | 它沒有 scope,已經會管理本專案帶標籤的容器;兩個會重複輪詢、可能同時重啟 |
| 兩個專案各用一條 Cloudflare Tunnel | Inferred(agent 2026-12-12) | 網域不同;token 外洩或撤換時互不影響 |
| 卡圖用 named volume,不進映像檔 | Inferred(agent 2026-12-12,照 gash) | 原廠版權;映像檔公開 |
| 基底用 Python 3.12 | Inferred(agent 2026-12-12) | 與開發環境相同 |
| CI 每次都跑全套測試,不做 tag 跳過 | Inferred(agent 2026-12-12) | 全套約 30 秒,不值得多一套判斷 |
| 歷史中的照片與提交者 email 照樣公開,不改寫歷史 | Project Decision(使用者 2026-12-12) | — |
| 建置專案用的 setuptools 也鎖進 lock 檔(`requirements-build.in`),以 `--no-build-isolation` 安裝專案 | Inferred(agent 2026-12-12,照 gash 的 `--all-build-deps`) | 不鎖的話建置時會另外下載未驗證 hash 的 setuptools;uv 沒有 `--all-build-deps`,改以輸入檔列出 |
| 伺服器自己註冊 `.webp` 的 MIME 類型 | Inferred(agent 2026-12-12) | 本機建置映像檔時發現 python:3.12-slim 沒有 `/etc/mime.types`,卡圖會以 `application/octet-stream` 送出 |
| `tools/vps.py cards` 同步卡圖目錄裡的所有檔案(含 `emblem.png`、`icon.png`、`back.webp`),`--force` 可寫卡號或檔名 | Inferred(agent 2026-12-12) | 首頁標誌與卡背也在同一個目錄,不同步的話正式站沒有 |
| 版號照 gash:次版號對應開放到第幾系列 | Project Decision(使用者 2026-12-20) | 和 gash 一致 |
| 更新內容的最新一版必須等於 tag,否則不建置 | Inferred(agent 2026-12-20,使用者核准提案) | 忘了寫就發布不出去;只檢查「有這一版」的話,tag 打成舊版號不會被擋 |

## Risks / Trade-offs

- **每次發布都會中斷對局**:房間存在單一行程的記憶體裡,發布重啟 `app` 時,進行中的對局會消失。→ 用推 tag 觸發發布,讓使用者挑沒人在玩的時間。
- **自動更新依賴 gash 的 watchtower**:gash 那邊改設定時,本專案會悄悄停止自動更新。→ README 與 compose 註解寫明;部署後用 `/api/meta` 確認版本。
- **GHCR 套件的可見度**:第一次推送映像檔後,套件可能預設為私有,watchtower 會拉不到。→ README 列出要到 GitHub 把套件設為公開;沒設的話 VPS 要另外登入 GHCR。
- **新網域 DNS 生效需要時間**:parameciumvance.com 要先加進 Cloudflare、改 nameserver,生效可能要數小時。→ README 把這步放在最前面。

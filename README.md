# Devil Children Card Game Online

台灣代理版「魔力寶貝—黑的傳承卡片遊戲」(Devil Children TCG)的**非官方**對戰網頁:規則全自動裁決,可以對 NPC、同一台電腦兩人輪流,或開線上房和朋友對打。介面有繁中、簡中、日文、英文。

正式站:<https://devil-children.parameciumvance.com>

卡片名稱、卡面文字與卡圖的著作權屬於原權利人(©ATLUS 2000 ©MEDIA FACTORY 2001)。本倉庫與映像檔都不含卡圖。

## 開發

需要 Python 3.12。

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn devil.api.app:app --reload      # http://localhost:8000
```

- **卡圖**:不在 git 裡(原廠版權),來源是 Google Drive 的 `DevilChildrenTCG/` 資料夾。用 `.venv/bin/python tools/sync_card_images.py --root <資料夾>` 複製到 `frontend/assets/cards/`。沒有卡圖也能玩,卡片會以文字顯示。
- **測試**:`.venv/bin/python -m pytest tests -q`(全套約 30 秒);開發中可用 `-m "not slow"` 略過自我對戰。
- **工作慣例**(用語、卡片效果的實作原則、多語、分支):見 [AGENTS.md](AGENTS.md)。
- **規格與設計**:OpenSpec,見 [docs/specification-guide.md](docs/specification-guide.md) 與 [openspec/capability-map.md](openspec/capability-map.md)。

## 部署

```
玩家 --https--> Cloudflare --Tunnel--> VPS: cloudflared --> app (uvicorn :8000)
                                                          |
                                                          +-- volume card-assets(卡圖)

推 v* tag --> GitHub Actions: 全套測試 --> 建置映像檔 --> GHCR
                                                          ^
VPS 上的 watchtower(gash_card_battle 的)每 5 分鐘輪詢 ---+--> 拉新版、重啟 app
```

- 平常 push 到 `main`、`dev` 只跑測試;推版號 tag(`v*`)才建置映像檔 `ghcr.io/parameciumvance/devil_children` 並推上 GHCR。
- CI 不連進 VPS,不持有任何 VPS 憑證;VPS 也不開任何 inbound 埠,對外只經 Cloudflare Tunnel。
- 部署目錄(預設 `/opt/devil-children`)只需要 [docker-compose.yml](docker-compose.yml) 與 `.env`,不需要原始碼。

### 已知限制

- 房間存在單一行程的記憶體裡,**只能以單一 uvicorn 行程運作**,不可多 worker 或多 replica。
- **每次發布重啟 `app`,進行中的對局都會消失**。所以發布用推 tag 觸發,挑沒人在玩的時間。`cloudflared` 重啟只會讓連線斷一下,前端會自動重連。

### 一次性設置

依序完成。標 **(本機)** 的在開發機執行,**(VPS)** 的 ssh 進 VPS 執行。

1. **網域加進 Cloudflare**:`parameciumvance.com` 是在 Cloudflare Registrar 買的,已經在 Cloudflare 上,這步不用做。在其他註冊商買的網域要先在 Cloudflare 後台 Add a domain,到註冊商把 nameserver 改成 Cloudflare 給的兩個(有開 DNSSEC 的先關掉),等狀態變成 Active(可能要數小時)再做第 4 步。

2. **GitHub 倉庫**:建立公開倉庫 `parameciumvance/devil_children`,**(本機)** 推上 `main` 與 `dev`:
   ```bash
   git remote add origin git@github.com:parameciumvance/devil_children.git
   git push -u origin main dev
   ```
   倉庫 Settings → Actions → General → Workflow permissions 設為 **Read repository contents**(唯讀;`deploy.yml` 只在建置 job 自己開 `packages: write`)。

3. **(VPS)部署目錄**:
   ```bash
   sudo mkdir -p /opt/devil-children && sudo chown "$USER" /opt/devil-children
   ```

4. **Cloudflare Tunnel**(和 gash 分開,各用一條):
   1. Cloudflare 後台 → Zero Trust → Networks → Tunnels → Create a tunnel,類型選 **Cloudflared**,名稱例如 `devil-children`。
   2. 安裝連接器的頁面會顯示一段含 token 的指令,**只複製 token**(`eyJ` 開頭那一長串)。不用照它的指令安裝,連接器由 compose 的 `cloudflared` 容器執行。
   3. 新增路由:通道的 **Routes** 分頁 → Add route → **Published application**(舊版介面叫 Public Hostname)。Subdomain `devil-children`、Domain `parameciumvance.com`、Path 留空、Service URL **`http://app:8000`**(要用 http:Cloudflare 到 VPS 已由通道加密,app 只提供明碼 HTTP,填 https 會 502;`app` 是 compose 的服務名稱,不是 localhost)。`parameciumvance.com` 是使用者的品牌網域,根網域與其他子網域留給其他服務,本專案只用這個子網域。
   4. `parameciumvance.com` → SSL/TLS → Edge Certificates → 開啟 **Always Use HTTPS**(否則從 `http://` 進來的玩家連 WebSocket 會走明碼的 `ws://`)。這是整個網域的設定;之後其他子網域需要明碼 HTTP 時,改用只針對本子網域的 Redirect Rule。
   5. Caching → Configuration → Browser Cache TTL 設為 **Respect Existing Headers**:前端檔案帶 `Cache-Control: no-cache`,但 Cloudflare 預設會改寫成快取 4 小時,玩家要等很久才拿到新版。

5. **(VPS)寫入通道 token**:`read -s` 輸入不會留在 shell history,`umask 077` 讓 `.env` 只有自己能讀。
   ```bash
   cd /opt/devil-children
   (umask 077; read -rsp 'Tunnel token: ' t; echo; printf 'TUNNEL_TOKEN=%s\n' "$t" > .env)
   ```
   `.env` 只放在 VPS,不要 commit。沒有 `.env` 時 `docker compose` 會直接報錯。

6. **(本機)把 compose 檔傳到 VPS**:
   ```bash
   scp docker-compose.yml dev@dev-vps:/opt/devil-children/
   ```
   這是手動複製的快照,之後 repo 裡的 `docker-compose.yml` 有改,要重新 `scp`,並在 **(VPS)** `docker compose up -d` 套用。

7. **第一次發布**:依下面「發布新版本」推第一個 tag。Actions 跑完後,到 <https://github.com/parameciumvance?tab=packages> 把 `devil_children` 套件設為 **Public**(第一次推送時可能是私有的;私有的話 watchtower 與 VPS 都拉不到)。

8. **(VPS)啟動**:
   ```bash
   cd /opt/devil-children
   docker compose up -d
   docker compose logs -f cloudflared   # 出現 Registered tunnel connection 表示通道已連上
   ```

9. **(本機)上傳卡圖**:見下面「卡圖同步」。

10. **確認**:開 <https://devil-children.parameciumvance.com/api/meta> 看版本號;首頁副標題下方也會顯示「版本 v0.1.0」。實際開一間線上房兩個瀏覽器對打一局。

### 自動更新

本專案的 compose **沒有** watchtower,沿用同一台 VPS 上 gash_card_battle 的 watchtower:它設定 `WATCHTOWER_LABEL_ENABLE=true`、沒有設 scope,會更新主機上所有帶 `com.centurylinklabs.watchtower.enable=true` 標籤的容器,包括本專案的 `app` 與 `cloudflared`。開兩個 watchtower 會重複輪詢,也可能同時重啟同一個容器。

**gash 的 watchtower 停用、或加上 scope 時,本專案會悄悄停止自動更新。** 那時要在本專案的 `docker-compose.yml` 加一個 watchtower(照 gash 的設定,image 釘版本與 digest)。發布後用 `/api/meta` 確認版本有換。

想立刻更新,**(VPS)** `cd /opt/devil-children && docker compose pull && docker compose up -d`。

### 發布新版本

開發在 `dev` 進行;`main` 只放已發布的版本。定版時先寫這一版的更新內容(給玩家看,首頁會跳出):在 `frontend/i18n/releases.zh-TW.json`、`releases.ja.json`、`releases.en.json` 的**最前面**加入版本號、日期、可選的 `title` 與 `images`、條目(`new` 新功能、`change` 調整、`fix` 修正),跑 `tools/build_zh_cn.py` 產生簡中,提交到 `dev`。最新一版和 tag 不同時 CI 不會建置。版號規則見 AGENTS.md「部署」。

然後 **(本機)**:

```bash
.venv/bin/python -m pytest tests -q              # 全套通過
git switch main && git merge --no-ff dev
git tag v1.2.0
git switch dev && git merge --ff-only main
git push --atomic origin main dev v1.2.0
```

推 tag 後 GitHub Actions 的 Deploy 先跑全套測試,通過才建置並推送 `:v0.1.0` 與 `:latest`;測試失敗時不建置,線上維持原版本。tag 名稱就是版本號,以 build arg `DEVIL_VERSION` 帶進映像檔。watchtower 最慢約 5 分鐘內換上新版。

### 卡圖同步

卡圖放在 compose 的 volume `card-assets`(掛在容器的 `/app/frontend/assets/cards`),不在映像檔裡。**(本機)**:

```bash
.venv/bin/python tools/vps.py cards                       # 只上傳 VPS 上沒有的檔案
.venv/bin/python tools/vps.py cards --force FC-001 FD-002 # 換圖時覆蓋重傳指定的卡
```

- 經 ssh(`BatchMode`,不會停下來等密碼)對部署目錄執行 `docker compose exec -T app`,檔案以 tar 從 stdin 串流進容器,VPS 上不留暫存檔。第一次連 VPS 前先手動 `ssh` 一次接受主機金鑰。
- 只存在於 VPS 的檔案不刪除,也不重啟容器;上傳後立即生效。
- ssh 目標與部署目錄可用環境變數 `DEVIL_VPS`(預設 `dev@dev-vps`)、`DEVIL_VPS_DIR`(預設 `/opt/devil-children`)改。

### 更新相依套件

`requirements.lock`(映像檔用)與 `requirements-dev.lock`(CI 用)由 `pyproject.toml` 與 [requirements-build.in](requirements-build.in)(建置專案用的 setuptools)產生,帶每個套件的 hash,安裝時 `--require-hashes`。改了 `pyproject.toml` 的相依、或要升級時重新產生(需要 [uv](https://docs.astral.sh/uv/)):

```bash
uv pip compile pyproject.toml requirements-build.in --generate-hashes --python-version 3.12 --python-platform linux -o requirements.lock
uv pip compile pyproject.toml requirements-build.in --extra dev --generate-hashes --python-version 3.12 --python-platform linux -o requirements-dev.lock
```

本機開發照舊 `pip install -e ".[dev]"`,不受影響。

- **基底映像檔**:`Dockerfile` 的 `python:3.12-slim` 釘 digest。升級時 `docker pull python:3.12-slim`,用 `docker inspect --format '{{index .RepoDigests 0}}' python:3.12-slim` 取得新 digest 換上。
- **GitHub Actions**:一律以 commit SHA 引用、後面註解版本號(測試會檢查)。
- `cloudflared` 維持 `:latest`,由 watchtower 自動更新;更新後出問題時把 compose 的 image 改釘上一個正常的版本,再 `docker compose up -d`。

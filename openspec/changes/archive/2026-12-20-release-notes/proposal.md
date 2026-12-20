## Why

使用者 2026-12-20 要求:參考 gash_card_battle,讓網站能顯示版本公告。現在首頁只有版本號,玩家看不出每一版改了什麼;下一次發布會一次加入真王封印 104 張與多項修正,需要有地方告訴玩家。

## What Changes

- 給玩家看的「更新內容」:每一版有版本號、日期、可選的標題、可選的圖片,以及標示「新功能 / 調整 / 修正」的條目。四種語言,簡中由工具產生。
- 首頁版本號旁多一個「更新內容」,點了列出全部版本,新的在上。
- 發布新版後第一次進首頁時,自動跳出還沒看過的版本;按「確認」後不再跳出。第一次來的新訪客、對局中、用加入連結進站時不跳。
- 補寫已發布的 v0.1.0–v0.2.8。下一版的內容在定版時加入,草稿在 design.md。
- 發布前檢查:推版號 tag 時,更新內容的最新一版必須等於 tag,否則不建置,避免忘了寫。
- **不做**:gash 的維護公告(不發版就能即時張貼的頂端橫幅);自動建立 GitHub Release(要多給 CI 寫入倉庫的權限)。需要時再另開 change。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `battle-ui`: 新增「更新內容」「跳出沒看過的更新內容」。
- `docker-deployment`: 新增「發布前檢查更新內容」。

## Impact

- `frontend/i18n/releases.<lang>.json`(新)、四種語言的介面字典、`frontend/app.js`、`index.html`、`style.css`、`tools/build_zh_cn.py`。
- `tools/release_notes.py`(新)、`.github/workflows/deploy.yml`、README「發布新版本」、AGENTS.md「部署」。
- 引擎與 API 不變。

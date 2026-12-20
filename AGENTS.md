# Agent 工作慣例

## 專案

Devil Children TCG(台灣代理版「魔力寶貝—黑的傳承卡片遊戲」,©ATLUS 2000 ©MEDIA FACTORY 2001)的非官方對戰網頁。
架構與開發流程參考 `~/dev_home/projects/gash_card_battle`;遇到該專案已解決過的問題(房間、WebSocket、NPC、i18n、部署等),先看它怎麼做。

開發順序:卡片資料 → 規則引擎(無效果的香草卡) → 本機雙方操作(自由調查模式) → 卡片效果分批 → 牌組構築 → 線上對戰 → NPC。

## 對話語言與用語

與使用者的對話一律用繁體中文(zh-TW),包括進度說明、總結與背景工作的回報。程式碼識別字、檔名、指令維持原文。

用語以台灣代理版說明書《魔導指南書》為準:

| 日文 | 本專案用語 | 程式識別字 |
|---|---|---|
| マスター | 魔力戰士(玩家) | `player` |
| 仲魔 | 仲魔 | `demon` |
| 降魔 | 降魔 | `spell` |
| 魔装 | 魔裝 | `equip` |
| 封魔 | 封魔 | `seal` |
| 魔源 | 魔源 | `source` |
| バトルサークル | 交戰區 | `battle` |
| ベンチ | 備戰區 | `bench` |
| 上 / 下の魔力場 | 上魔力場 / 下魔力場 | `mana_up` / `mana_down` |
| トラッシュ | 墓地 | `trash` |
| 山札 / 手札 | 牌堆 / 手牌 | `deck` / `hand` |
| 気絶 | 氣絕 | `faint` |
| ダメージカウンター | 傷害標示 | `damage` |
| 得点 | 得點 | `score` |
| ハーモナイズ | 調和 | `harmonize` |
| 合体 | 合體 | `fusion` |
| 交渉 | 交涉 | `negotiate` |
| 【魔法】【必殺】【結界】 | 魔法、必殺、結界 | `magic` / `finisher` / `barrier` |
| 眠り(逆位) / 横向き | 沉睡 / 橫置 | `asleep` / `tapped` |

## 權威來源

- **規則**:台灣代理版說明書《魔導指南書》與場地墊(照片在 `docs/rule/`,整理稿 `docs/Devil Children TCG 規則整理.md`)。說明書沒寫清楚的地方,不可自行補完後默默實作:寫進 `game-engine` 的 `design.md`「行為決定與理由」標 `Pending Confirmation`,並告知使用者。
- **卡片**:卡圖上的日文卡面(數值、費用圖示、屬性、種族、效果文)。`data/cards.json` 由卡圖轉錄,OCR 結果(`tools/card_ocr/` 產生的 `cards_bilingual.json`)只是起點,不是權威;每張卡的 `verified` 與 `verified_basis` 標示核對狀態:`image` 是讀不準的欄位與官方卡表沒有的欄位已由人對照卡圖確認,`official` 是沒有讀不準的欄位、依據是轉錄與官方卡表一致(沒有人看過卡圖;使用者 2026-12-08 決定接受)。核對用 `tools/card_review_server.py`。中譯只供閱讀,不可作為實作依據。
- 卡圖與 OCR 資料在 Google Drive(`card` 連結指向的資料夾的上一層 `DevilChildrenTCG/`),不進 git。

## 分支

- `main`:已發布的版本。只在定版時由 `dev` 併入,併入後打版號 tag。
- `dev`:開發中的整合分支。
- 每個 change 從 `dev` 開 feature 分支(以 change 名稱命名),歸檔提交後以 `--no-ff` 合併回 `dev`,刪除該分支。
- 提交、合併、推送、打 tag 都等使用者指示。

## 規格與 OpenSpec 變更流程

進行規格驅動的開發(OpenSpec change)前,先讀 `docs/specification-guide.md` 並照它做;規格制度以該指南為準,本檔不重複。特別是:

- 開始 change 前依指南 §11 的閱讀程序,從 `openspec/capability-map.md` 找出受影響的 capability。
- 歸檔前依指南 §13 完成 reconciliation:同步 delta spec、更新受影響 capability 的 `design.md`(含行為決定與理由)、必要時更新 capability map。

## 實作 / 修改卡片效果

- 以日文效果文為準,逐字對照;「〜できる」是可選效果,要提供「不使用」;「選ぶ」由該玩家選,不可自動挑第一個;「」括起來的卡名完全相符比對,不用子字串。
- 效果文沒有明說的部分要做解讀時,記錄在對應 change 的 `design.md` 並告知使用者;自己的解讀只能標 `Inferred` 或 `Pending Confirmation`。
- **不可悄悄簡化**:因引擎限制暫時簡化或無法實作的效果,必須寫進 `design.md` / `tasks.md` 並告知使用者;程式碼註解不可宣稱尚未實作的功能。
- 發現既有實作與效果文不一致時,不要默默修正:列出差異請使用者決定,修正時先寫「依效果文應該如何」的失敗測試。

## 多語

- 介面字串放 `frontend/i18n/<lang>.json`,新增或修改時 `zh-TW.json`、`ja.json`、`en.json` 都要改(placeholder 一致,`tests/test_i18n.py` 會檢查),再跑 `tools/build_zh_cn.py` 產生簡中。
- 英文句型的 `{player}` 會代入 You / Opponent / NPC / Player N:行動記錄用過去式,不寫 `{player}'s`、`of {player}`、`{player} has` 之類會隨人稱變化的寫法(測試會擋)。
- 改了 `data/cards.json` 的卡名、效果文、種族、魔法名,要重跑 `tools/build_ja_card_text.py` 與 `tools/translate_effects_en.py`(新卡要先在 `data/names_en.json` 加英文名,效果文句型沒有規則時工具會報錯,補 `RULES`);改了繁中卡片文字要重跑 `tools/build_zh_cn.py`。
- 給玩家看的規則在 `frontend/i18n/rules.<lang>.json`(繁中、日文、英文手寫,結構要相同;簡中由 `tools/build_zh_cn.py` 產生)。改了 `game-engine` 等規格的規則時要同步改,內容以本站實際的裁決為準。

## 部署

- 正式站 https://devil-children.parameciumvance.com,步驟見 `README.md`「部署」。推 `v*` tag 才發布(CI 測試後建置映像檔推上 GHCR,VPS 上 gash 的 watchtower 自動更新);發布會讓進行中的對局消失,版號與推送都等使用者指示。
- 版號照 gash 的做法:次版號對應開放到第幾系列(第 2 系列「真王封印」是 v1.2.0,第 3 系列是 v1.3.0),同一系列內的功能與修正遞增最後一碼。
- 定版前要寫更新內容 `frontend/i18n/releases.<lang>.json`(繁中、日文、英文手寫,簡中由 `tools/build_zh_cn.py` 產生),寫給玩家看;最新一版必須等於 tag,否則 CI 不建置。
- 卡圖不進 git、不進映像檔;VPS 上的卡圖用 `tools/vps.py cards` 補上(換圖用 `--force 卡號`)。
- 改了 `pyproject.toml` 的相依要重新產生 `requirements.lock`、`requirements-dev.lock`(指令在 README「更新相依套件」)。

## 測試

- 規則與每張非香草卡都要有驗證可觀察結果的行為測試(手牌、場面、得點、事件、pending),不只驗證內部欄位。
- 涵蓋所有分支:擲骰成功 / 失敗、可選效果的使用 / 不使用、由正確的玩家選擇、非法指令被拒絕且狀態不變。錯誤碼要精確比對。
- 跑法:`.venv/bin/python -m pytest tests -q`。之後加入瀏覽器或自我對戰等慢測試時,標 `@pytest.mark.slow`,開發中用 `-m "not slow"` 略過。

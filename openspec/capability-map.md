# Capability Map

規格制度見 `docs/specification-guide.md`。本檔是導航用的概觀,詳細行為在各 capability 的 `spec.md`,設計與理由在 `design.md`。

## 系統概觀

Devil Children TCG(台灣代理版「魔力寶貝—黑的傳承卡片遊戲」,非官方)的對戰網頁。架構沿用 gash_card_battle:單一 Python 服務(FastAPI)提供 API 與靜態前端;遊戲規則由純 Python 引擎執行,房間狀態存在行程記憶體。

卡片範圍:最終支援全部系列。降魔傳的 FD(FD-001–FD-163)與 FC(FC-001–FC-042,降魔傳的轉卡機版)已收錄,接著是後續系列。

| 子系統 | Capabilities |
|---|---|
| 遊戲核心 | `game-engine`、`card-effects` |
| 卡片資料 | `card-data` |
| 對戰服務 | `battle-api`、`local-test-mode`、`online-room`、`npc-opponent` |
| 前端 | `battle-ui`、`deck-builder`、`tutorial` |
| 部署 | `docker-deployment` |

## Capabilities

需要使用者確認的決定集中在 `docs/pending-decisions.md`(agent 自行判斷後記錄,等使用者統一看)。

| Capability | 責任 | Spec 覆蓋 | Design 覆蓋 | 狀態 |
|---|---|---|---|---|
| `card-data` | 由卡圖轉錄的 `data/cards.json`(數值、費用、屬性、種族、日文效果文、核對狀態)、卡圖資產、預組 | `openspec/specs/card-data/spec.md` | `openspec/specs/card-data/design.md` | 309 張(降魔傳 FD 163 + FC 42、真王封印 104),全部已核對(FD 2026-12-08、FC 2026-12-10、真王封印 2026-12-20:238 張由使用者對照卡圖確認讀不準的欄位與屬性圖示,71 張依官方卡表);核對工具 `tools/card_review_server.py`;收錄產品 `sets`(降魔傳、真王封印);預組 7 副(入門組 1、主題組 6);顯示用卡片文字 `data/cards.<lang>.json`(繁中;簡中由繁中自動轉換;日文由 `cards.json` 產生;英文由規則式工具產生) |
| `game-engine` | 規則:開局、回合四階段、魔源與費用、召喚與換位、戰鬥與反擊、傷害累積與氣絕、得點與勝敗、沉睡 / 橫置、調和、合體、交涉 | `openspec/specs/game-engine/spec.md` | `openspec/specs/game-engine/design.md` | 已完成:香草卡規則、降魔與魔法、結算堆疊與中途的選擇(`pending` / `choose`)、擲骰、回合內的加減值、必殺、封魔的翻開、交涉與合體(以降魔使用)、魔法得到的魔力(魔力池)、回合開始時的選擇、魔裝給的橫置效果、操作提示(不能做的原因、攻擊的預測)、支付方式的選項、多個結界、限定屬性的魔裝、階級提升、付完回手牌的魔源與白色魔力、離場時的詢問、先制反擊、擲骰後的回應 |
| `local-test-mode` | 本機房的金手指(加卡進手牌、加魔源、調得點與傷害) | `openspec/specs/local-test-mode/spec.md` | `openspec/specs/local-test-mode/design.md` | 已完成金手指(加卡、加魔源、調得點與傷害、指定骰子) |
| `battle-api` | 對局指令、視角化快照與事件、WebSocket 推送 | `openspec/specs/battle-api/spec.md` | `openspec/specs/battle-api/design.md` | 已完成本機房、卡片 `implemented` 欄位、快照的 `pending`、自訂牌組開局、NPC 房、事件序號(`seq` / `since`)、快照的魔力池、各語言的卡片文字(`/api/card-text/{lang}`)、錯誤的 `reason` / `params`、服務資訊(`/api/meta` 版本號)、快照的操作提示、教學房、快照的牌組資訊、快照的支付方式、隨機生成牌組(`/api/random-deck`) |
| `battle-ui` | 對戰畫面:盤面、操作與決策、行動記錄 | `openspec/specs/battle-ui/spec.md` | `openspec/specs/battle-ui/design.md` | 已完成本機雙方對戰畫面(場地墊版面)、事件動畫、選擇對象、等待中的選擇面板(必殺、封魔、選卡 / 數量 / 區域)、封魔的自動 pass、首頁的模式與牌組選擇(NPC 的牌組預設隨機)、對 NPC 的對戰、線上對戰(依座位擺放、投降、計時倒數與對手沒有回應的處理)、兩列的場地墊、盤面依視窗縮放、介面語言(字典與語言選單;繁中、簡中、日文、英文,對不上時預設英文;魔法名依語言顯示)、首頁的版本號與倉庫連結、規則頁(含圖例)、指令處理中的鎖定與攻擊後回合結束的提示、不能做的原因與攻擊的預測、封魔以牌背加小圓圖顯示、查看自己的牌組、直式版面(手機與平板直放;手機橫放未處理)、支付預覽與換支付方式、選擇對象的提示條、首頁牌組選單的隨機生成、每一版的更新內容(發布新版後跳出) |
| `card-effects` | 逐卡效果(魔法、必殺、結界、降魔、魔裝、封魔) | `openspec/specs/card-effects/spec.md` | `openspec/specs/card-effects/design.md` | 已收錄的 309 張(FD、FC、真王封印)全部已實作;FC 的解讀使用者已確認(2026-12-10,`docs/pending-decisions.md` N 節) |
| `deck-builder` | 牌組構築(40 張以上、同名 ≤4、魔源不限)、瀏覽器儲存、牌組碼 | `openspec/specs/deck-builder/spec.md` | `openspec/specs/deck-builder/design.md` | 已完成構築頁、localStorage 儲存、牌組碼;建房可用自訂牌組、隨機生成牌組(伺服器生成,首頁與構築頁)、依產品篩選卡池(產品圖網格) |
| `online-room` | 房號約戰、token 身分、WebSocket 推送、斷線重連、棄權、計時與逾時代打、對手沒有回應的處理 | `openspec/specs/online-room/spec.md` | `openspec/specs/online-room/design.md` | 已完成房號約戰、推送、重連、連線狀態、棄權、閒置回收、計時與逾時代打、對手沒有回應的判定;觀戰、暱稱、回合總時限未做;已上線(見 `docker-deployment`) |
| `npc-opponent` | NPC 對手的決策 | `openspec/specs/npc-opponent/spec.md` | `openspec/specs/npc-opponent/design.md` | 已完成一步前瞻的 NPC 與 NPC 房(沒有難度分級;會用魔法得到的魔力、オニ的次數;必輸時照常出牌、必輸時拖延 / 能贏時當場贏;同分時比立刻的盤面、放魔源依手牌缺的顏色;評估計入剩下的牌堆;會升階、用天然石與重排牌堆,幾乎不主動用看牌堆的卡) |
| `tutorial` | 教學:固定局面的短局、步驟與鎖定、照劇本行動的對手、教學面板 | `openspec/specs/tutorial/spec.md` | `openspec/specs/tutorial/design.md` | 已完成 21 步(最後一回合是自由操作的挑戰,有重來與三層提示);調和、合體、交涉、必殺、沉睡只在結尾提到,沒有逐步教學 |
| `docker-deployment` | 正式站的部署:映像檔、CI 的測試與發布、VPS 上的 compose 與自動更新、Cloudflare Tunnel、卡圖同步 | `openspec/specs/docker-deployment/spec.md` | `openspec/specs/docker-deployment/design.md` | 2026-12-12 上線(https://devil-children.parameciumvance.com);自動更新沿用 gash 的 watchtower;發布前檢查更新內容 |

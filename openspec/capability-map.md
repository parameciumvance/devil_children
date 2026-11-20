# Capability Map

規格制度見 `docs/specification-guide.md`。本檔是導航用的概觀,詳細行為在各 capability 的 `spec.md`,設計與理由在 `design.md`。

## 系統概觀

Devil Children TCG(台灣代理版「魔力寶貝—黑的傳承卡片遊戲」,非官方)的對戰網頁。架構沿用 gash_card_battle:單一 Python 服務(FastAPI)提供 API 與靜態前端;遊戲規則由純 Python 引擎執行,房間狀態存在行程記憶體。

卡片範圍:最終支援全部系列。順序是先完成降魔殿的 FD(FD-001–FD-163),再做 FC(FC-001–FC-042,也屬於降魔殿),然後是後續系列。

| 子系統 | Capabilities |
|---|---|
| 遊戲核心 | `game-engine`、`card-effects` |
| 卡片資料 | `card-data` |
| 對戰服務 | `battle-api`、`local-test-mode`、`online-room`、`npc-opponent` |
| 前端 | `battle-ui`、`deck-builder` |

## Capabilities

| Capability | 責任 | Spec 覆蓋 | Design 覆蓋 | 狀態 |
|---|---|---|---|---|
| `card-data` | 由卡圖轉錄的 `data/cards.json`(數值、費用、屬性、種族、日文效果文、核對狀態)、卡圖資產、預組 | `openspec/specs/card-data/spec.md` | `openspec/specs/card-data/design.md` | 102 / 163 張 FD 卡(待使用者抽查);FC 與後續系列未收 |
| `game-engine` | 規則:開局、回合四階段、魔源與費用、召喚與換位、戰鬥與反擊、傷害累積與氣絕、得點與勝敗、沉睡 / 橫置、調和、合體、交涉 | `openspec/specs/game-engine/spec.md` | `openspec/specs/game-engine/design.md` | 已完成香草卡規則、降魔與魔法的使用(合體、交涉、必殺、封魔發動未支援) |
| `local-test-mode` | 本機房的金手指(加卡進手牌、加魔源、調得點與傷害) | `openspec/specs/local-test-mode/spec.md` | `openspec/specs/local-test-mode/design.md` | 已完成金手指(加卡、加魔源、調得點與傷害) |
| `battle-api` | 對局指令、視角化快照與事件、WebSocket 推送 | `openspec/specs/battle-api/spec.md` | `openspec/specs/battle-api/design.md` | 已完成本機房與卡片 `implemented` 欄位(WebSocket 待 online-room) |
| `battle-ui` | 對戰畫面:盤面、操作與決策、行動記錄 | `openspec/specs/battle-ui/spec.md` | `openspec/specs/battle-ui/design.md` | 已完成本機雙方對戰畫面(場地墊版面)、事件動畫、降魔與魔法的選擇對象(仲魔、魔源、魔裝、魔力戰士、攻擊對象) |
| `card-effects` | 逐卡效果(魔法、必殺、結界、降魔、魔裝、封魔) | `openspec/specs/card-effects/spec.md` | `openspec/specs/card-effects/design.md` | 已完成:傷害、全體傷害、取下傷害標示、抽牌、改變狀態、魔源 / 魔裝送墓、回手牌、捨手牌、使氣絕、交換位置、以降魔發動攻擊(目標:仲魔、魔力戰士、魔源、魔裝、全體);擲骰、持續效果、中途詢問與必殺、封魔未支援 |
| `deck-builder` | 牌組構築(40 張以上、同名 ≤4、魔源不限)、瀏覽器儲存、牌組碼 | None | None | 第 5 步 |
| `online-room` | 房號約戰、token 身分、斷線重連、觀戰 | None | None | 第 6 步 |
| `npc-opponent` | NPC 對手的決策 | None | None | 第 7 步 |

## Why

規則引擎已能打完香草卡的對局，但只能靠測試呼叫。要實際點著打一局、從操作中抓出規則問題，需要一個在瀏覽器上同時操作雙方的本機對戰畫面。

## What Changes

- 新增 FastAPI 服務：記憶體中的房間（目前只有本機房 `local`）、建房、提交指令、讀取快照、列出預組與卡片資料，並提供靜態前端。
- 快照依觀看者過濾（`0` / `1` / `all`），本機房使用 `all`，雙方手牌全開；過濾規則集中在一處，之後的線上對戰不用改寫。
- 快照附上該等待玩家目前合法的指令（取自引擎），前端依此決定可按的動作，不在前端重寫規則。
- 新增對戰畫面：雙方交戰區、備戰區、上下魔力場、封魔、牌堆、墓地、得點、手牌、行動記錄；點選手牌或仲魔後列出可用動作。
- 新增金手指：本機房可以把任一張卡加進手牌、把魔源加到上魔力場、調整得點與仲魔的傷害。
- 不包含：WebSocket 推送、線上 / NPC 房、手動指定付費魔源（一律自動挑選）、降魔與其他效果（仍回 `effect.unsupported`）、多語系。

## Capabilities

### New Capabilities

- `battle-api`：房間、建房、指令提交、依視角過濾的快照與事件、預組與卡片資料端點。
- `battle-ui`：本機對戰畫面的盤面呈現、操作與行動記錄。
- `local-test-mode`：本機房的金手指（加卡進手牌、加魔源、調得點與傷害）。

### Modified Capabilities

（無）

## Impact

- 新增 `src/devil/api/`（app、rooms、views）與 `frontend/`（index.html、app.js、style.css）。
- 依賴：`fastapi`、`uvicorn` 已在 `pyproject.toml`；測試用 `httpx`（dev 已有）。
- 引擎不改介面；只讀取 `legal_commands`、`awaited_player` 與狀態。

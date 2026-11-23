## Why

本機雙方對戰要一個人操作兩邊。有了 NPC 對手,一個人就能用自己組的牌組實際對戰,也能在對手資訊隱藏的情況下驗證封魔、必殺等互動。使用者 2026-11-21 指示把 NPC 做完(線上約戰不在這次範圍)。

## What Changes

- 新的房間模式 `npc`:真人是玩家 1(索引 0),NPC 是玩家 2(索引 1);只發真人的 token,真人只看得到自己的手牌。
- 輪到 NPC 時(它的回合,或真人的行動讓它要回答選擇:封魔、必殺、被迫捨牌),伺服器在同一個請求內讓 NPC 連續下指令,直到輪到真人或對局結束;事件一起回傳。
- NPC 的決策模組 `devil.npc`:對每個合法指令在複本上試跑並評估,取最好的;只使用 NPC 看得到的資訊。
- 首頁可以選模式(對 NPC / 本機雙方)與 NPC 的牌組;NPC 房不提供金手指。

## Capabilities

### New Capabilities

- `npc-opponent`:NPC 的決策。

### Modified Capabilities

- `battle-api`:`npc` 房;快照附 `mode` 與 `npc`。
- `battle-ui`:首頁的模式選擇;NPC 房的呈現(NPC 的名稱、蓋著的手牌、沒有金手指)。

## Impact

- 後端:新套件 `src/devil/npc/`(`__init__.py`、`simulate.py`、`evaluate.py`);`api/rooms.py`(`Room.npc`、只發真人的 token)、`api/app.py`(`_drive_npc`)。
- 引擎:合體素材的 pending 帶 `combos`(可選的組合),`legal_commands` 因此只列出選得下去的組合。
- 前端:`app.js` 的首頁、`P()` 顯示 NPC、NPC 房隱藏金手指。

## ADDED Requirements

### Requirement: NPC 房
`POST /api/rooms` 的 `mode` 為 `npc` 時 SHALL 建立真人對 NPC 的房間:`decks` 的第一副是真人(玩家 0)的、第二副是 NPC(玩家 1)的;`player_tokens` 只有真人的一個 token;回應與之後的快照 MUST 以真人為觀看者(NPC 的手牌只有張數、蓋著的封魔不含卡號、NPC 抽到的卡不含卡號),並附 `mode: "npc"` 與 `npc: 1`。輪到 NPC 輸入時(它的回合,或它要回答選擇),伺服器 SHALL 在同一個請求內讓 NPC 連續下指令,直到輪到真人或對局結束,並把這段期間的事件接在回應的 `events` 後面。NPC 先攻時,建房的回應 MUST 已經包含它的第一個回合。NPC 房 MUST NOT 提供金手指(403 `debug.forbidden`)。本機房的快照同樣附 `mode: "local"` 與 `npc: null`。

#### Scenario: 建立 NPC 房
- **WHEN** 以 `{mode: "npc", decks: [...], first_player: 0}` 建房
- **THEN** `player_tokens` 只有一個,`state.viewer` 為 0,`state.players[1].hand` 是 `{count: 7}`,`state.awaited` 為 0

#### Scenario: NPC 在同一個回應走完回合
- **WHEN** 真人提交 `end_turn`
- **THEN** 回應的事件依序含 NPC 的回合開始與下一個真人的回合開始,`state.awaited` 為 0;NPC 的 `card_drawn` 不含 `card`

#### Scenario: NPC 先攻
- **WHEN** 以 `first_player: 1` 建房
- **THEN** 回應的事件已含 NPC 的第一個回合,`state.awaited` 為 0

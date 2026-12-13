## MODIFIED Requirements

### Requirement: 建立線上房
`POST /api/rooms` 以 `{mode: "online", decks: [<自己的牌組>], timer_seconds?}` SHALL 建立線上房:建房者是玩家 0,回傳房號 `code`(6 碼英數)、只含建房者一個 token 的 `player_tokens`、`seat: 0`、加入連結 `join_url`(`/?room=<房號>`)與 `state`。此時對局尚未建立:`state` MUST 是 `{waiting: true, mode: "online", viewer: 0, connected, timer_seconds, time_left: null, unresponsive}`,沒有盤面。牌組格式與驗證同本機房(見 `battle-api`);`decks` 不是剛好一副 MUST 回 422 `deck.bad_request`,牌組不合法時不建立房間。`timer_seconds` 是計時選項:30、60、120 或省略 / `null`(不計時);其他值 MUST 回 422 `room.bad_timer`,不建立房間。本機房與 NPC 房 MUST NOT 採用計時選項。

#### Scenario: 建房後等待對手
- **WHEN** 以 `{mode: "online", decks: ["starter"]}` 建房
- **THEN** 回應含房號、一個 token、`seat` 為 0、`join_url` 為 `/?room=<房號>`,`state.waiting` 為 true 且沒有 `players`

#### Scenario: 牌組數量不對
- **WHEN** 以 `mode: "online"` 帶兩副牌組建房
- **THEN** 回應 422 `deck.bad_request`,房間數不變

#### Scenario: 計時選項不合法
- **WHEN** 以 `timer_seconds: 45` 建立線上房
- **THEN** 回應 422 `room.bad_timer`

#### Scenario: 其他模式不計時
- **WHEN** 以 `mode: "npc"` 帶 `timer_seconds: 30` 建房
- **THEN** 快照沒有 `timer_seconds` 與 `time_left`,對局不會逾時

### Requirement: 加入與開局
`POST /api/rooms/{code}/join` 以 `{deck: <自己的牌組>}` SHALL 讓第二位玩家以房號加入線上房,成為玩家 1,回傳他的 token(`player_tokens` 只含這一個)、`seat: 1`、開局事件與他視角的快照。雙方到齊時伺服器 MUST 以雙方各自的牌組建立對局(先攻隨機),並把開局事件推送給已連線的建房者。房號 MUST 不分大小寫。房號不存在 MUST 回 404 `room.not_found`;已有兩位玩家 MUST 回 409 `room.full`;本機房與 NPC 房 MUST 回 409 `room.not_joinable`;牌組不合法 MUST 回 422 且不佔座位。開局前提交指令或棄權 MUST 回 409 `room.not_started`。

#### Scenario: 對手加入即開局
- **WHEN** 第二位玩家以房號加入
- **THEN** 回應的 `seat` 為 1,事件含 `first_player_decided`;雙方各自讀取快照時,自己的手牌有 7 張卡號,對方的手牌只有張數

#### Scenario: 各用各的牌組
- **WHEN** 建房者用 `starter`、加入者用 `theme-magic`
- **THEN** 雙方的手牌都來自各自的牌組

#### Scenario: 房間已滿
- **WHEN** 已有兩位玩家的房間再收到加入請求
- **THEN** 回應 409 `room.full`

#### Scenario: 不合法的牌組不佔座位
- **WHEN** 以不存在的預組加入等待中的房間
- **THEN** 回應 422 `deck.not_found`,房間仍在等待,之後仍可以用合法牌組加入

#### Scenario: 開局前不能下指令
- **WHEN** 建房者在對手加入前提交指令
- **THEN** 回應 409 `room.not_started`

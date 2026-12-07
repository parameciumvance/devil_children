# online-room Specification

## Purpose
TBD - created by archiving change online-room. Update Purpose after archive.

## Requirements

### Requirement: 建立線上房
`POST /api/rooms` 以 `{mode: "online", decks: [<自己的牌組>]}` SHALL 建立線上房:建房者是玩家 0,回傳房號 `code`(6 碼英數)、只含建房者一個 token 的 `player_tokens`、`seat: 0`、加入連結 `join_url`(`/?room=<房號>`)與 `state`。此時對局尚未建立:`state` MUST 是 `{waiting: true, mode: "online", viewer: 0, connected}`,沒有盤面。牌組格式與驗證同本機房(見 `battle-api`);`decks` 不是剛好一副 MUST 回 422 `deck.bad_request`,牌組不合法時不建立房間。

#### Scenario: 建房後等待對手
- **WHEN** 以 `{mode: "online", decks: ["trial-heat"]}` 建房
- **THEN** 回應含房號、一個 token、`seat` 為 0、`join_url` 為 `/?room=<房號>`,`state.waiting` 為 true 且沒有 `players`

#### Scenario: 牌組數量不對
- **WHEN** 以 `mode: "online"` 帶兩副牌組建房
- **THEN** 回應 422 `deck.bad_request`,房間數不變

### Requirement: 加入與開局
`POST /api/rooms/{code}/join` 以 `{deck: <自己的牌組>}` SHALL 讓第二位玩家以房號加入線上房,成為玩家 1,回傳他的 token(`player_tokens` 只含這一個)、`seat: 1`、開局事件與他視角的快照。雙方到齊時伺服器 MUST 以雙方各自的牌組建立對局(先攻隨機),並把開局事件推送給已連線的建房者。房號 MUST 不分大小寫。房號不存在 MUST 回 404 `room.not_found`;已有兩位玩家 MUST 回 409 `room.full`;本機房與 NPC 房 MUST 回 409 `room.not_joinable`;牌組不合法 MUST 回 422 且不佔座位。開局前提交指令或棄權 MUST 回 409 `room.not_started`。

#### Scenario: 對手加入即開局
- **WHEN** 第二位玩家以房號加入
- **THEN** 回應的 `seat` 為 1,事件含 `first_player_decided`;雙方各自讀取快照時,自己的手牌有 7 張卡號,對方的手牌只有張數

#### Scenario: 各用各的牌組
- **WHEN** 建房者用 `trial-heat`、加入者用 `trial-water-wind`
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

### Requirement: 線上房的身分與視角
線上房的每個 token SHALL 只對應一位玩家:指令以 token 的玩家身分處理(自報的 `player` 被忽略),快照與事件依該玩家的視角過濾(見 `battle-api`「依觀看者過濾」)。線上房 MUST NOT 提供金手指(403 `debug.forbidden`)。

#### Scenario: 不能替對手下指令
- **WHEN** 不是回合玩家的一方以自己的 token 提交 `{type: "end_turn", player: <對手>}`
- **THEN** 回應 400 `turn.not_yours`,對局狀態不變

#### Scenario: 金手指被拒
- **WHEN** 線上房的玩家呼叫金手指
- **THEN** 回應 403 `debug.forbidden`

### Requirement: 推送連線
`/api/rooms/{code}/ws?token=<token>&since=<N>` SHALL 提供 WebSocket 推送(只有下行)。token 無效或房間不存在時 MUST 以關閉碼 4401 關閉。連上時伺服器 MUST 先送 `{type: "welcome", state, events, seq}`:`state` 是該玩家視角的快照,`events` 是序號 `since` 之後的事件(依視角過濾),`seq` 是事件記錄的長度。之後房間每產生一批事件(開局、指令、棄權),伺服器 MUST 對每條連線送 `{type: "update", actor, state, events, seq}`,內容依各自的視角過濾;`actor` 是送出指令的玩家,開局與連線狀態改變時為 null。

#### Scenario: 建房者收到開局
- **WHEN** 建房者連上推送連線後,對手加入
- **THEN** 建房者先收到 `welcome`(`state.waiting` 為 true),再收到 `update`,事件含 `first_player_decided`,`state` 是玩家 0 的視角

#### Scenario: 對手的指令
- **WHEN** 一方提交合法指令,另一方連著推送連線
- **THEN** 另一方收到 `update`:`actor` 是送出指令的玩家,事件的種類與順序和指令的回應相同,`seq` 相同;其中對手抽的牌沒有卡號,快照中對手的手牌只有張數

#### Scenario: 無效的 token
- **WHEN** 以不屬於該房間的 token 連線
- **THEN** 連線被關閉,沒有收到任何快照

### Requirement: 斷線重連
玩家重新連線 SHALL 能接續對局:以原本的 token 與已處理的序號 `since` 重新連上推送連線,`welcome` 的 `events` MUST 恰好是斷線期間錯過的事件,`state` 是最新的快照。對局 MUST NOT 因為斷線而暫停或判負。

#### Scenario: 補上錯過的事件
- **WHEN** 玩家 1 記下序號後斷線,期間對局又產生了事件,再以 `since=<那個序號>` 連線
- **THEN** `welcome.events` 等於事件記錄中那個序號之後的部分,`welcome.seq` 等於事件記錄的長度,`welcome.state` 等於當下讀取的快照

### Requirement: 連線狀態
線上房的快照 SHALL 帶 `connected: [玩家 0, 玩家 1]`,表示各座位目前有沒有推送連線。任一座位從有連線變成沒有、或從沒有變成有時,伺服器 MUST 對其他連線推送一則沒有事件的 `update`。

#### Scenario: 對手連上與離開
- **WHEN** 玩家 0 連著,玩家 1 連上後又斷開
- **THEN** 玩家 0 依序收到兩則沒有事件的 `update`,`state.connected` 分別是 `[true, true]` 與 `[true, false]`

### Requirement: 棄權
`POST /api/rooms/{code}/forfeit` SHALL 讓線上房與 NPC 房的玩家以自己的 token 棄權(見 `game-engine`「棄權」),不論是否輪到自己;回傳 `{actor, events, state, seq}`,並推送給房間的連線。本機房 MUST 回 409 `room.forfeit_unsupported`,狀態不變;對局已結束 MUST 回 400 `game.over`。

#### Scenario: 對手的回合棄權
- **WHEN** 線上房中不是輪到自己的一方棄權
- **THEN** 回應的事件是 `game_over`(對手獲勝,原因 `forfeit`);對手的推送連線收到同一事件;之後的快照 `phase` 為 `game_over`、沒有等待中的選擇與合法指令

#### Scenario: 本機房不能棄權
- **WHEN** 本機房呼叫棄權
- **THEN** 回應 409 `room.forfeit_unsupported`,快照與呼叫前相同

#### Scenario: NPC 房可以棄權
- **WHEN** NPC 房的玩家棄權
- **THEN** NPC 獲勝,原因 `forfeit`

### Requirement: 閒置房間回收
房間 SHALL 只存在於伺服器行程的記憶體。建立新房間時,伺服器 MUST 刪除超過 2 小時沒有任何指令、加入或連線,且目前沒有推送連線的房間(各種模式皆同)。

#### Scenario: 回收閒置的房間
- **WHEN** 一個房間超過 2 小時沒有活動,之後有人建立新房間
- **THEN** 舊房間的房號不再存在,新房間正常建立

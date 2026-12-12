# online-room Specification

## Purpose
房號約戰、無帳號的線上對戰:線上房的建立與加入、token 身分與視角、WebSocket 推送、斷線重連、連線狀態、棄權、計時與逾時代打、對手沒有回應的處理,以及閒置房間的回收。

## Requirements

### Requirement: 建立線上房
`POST /api/rooms` 以 `{mode: "online", decks: [<自己的牌組>], timer_seconds?}` SHALL 建立線上房:建房者是玩家 0,回傳房號 `code`(6 碼英數)、只含建房者一個 token 的 `player_tokens`、`seat: 0`、加入連結 `join_url`(`/?room=<房號>`)與 `state`。此時對局尚未建立:`state` MUST 是 `{waiting: true, mode: "online", viewer: 0, connected, timer_seconds, time_left: null, unresponsive}`,沒有盤面。牌組格式與驗證同本機房(見 `battle-api`);`decks` 不是剛好一副 MUST 回 422 `deck.bad_request`,牌組不合法時不建立房間。`timer_seconds` 是計時選項:30、60、120 或省略 / `null`(不計時);其他值 MUST 回 422 `room.bad_timer`,不建立房間。本機房與 NPC 房 MUST NOT 採用計時選項。

#### Scenario: 建房後等待對手
- **WHEN** 以 `{mode: "online", decks: ["trial-heat"]}` 建房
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

### Requirement: 計時與逾時代打
有計時的線上房 SHALL 在對局進行中為「目前被等待的玩家」(回合玩家,或要回答選擇的玩家)計時:開局時、以及每個被接受的指令之後,期限重設為 `timer_seconds` 秒後;被拒絕的指令 MUST NOT 重設期限。快照 SHALL 帶 `timer_seconds` 與 `time_left`(距離期限的秒數;不計時、尚未開局或對局結束時為 `null`)。

期限到了,伺服器 SHALL 代被等待的玩家送出預設指令,經與玩家相同的提交路徑處理,並重設期限:

| 局面 | 預設指令 |
|---|---|
| 自己的回合 | 結束回合 |
| 第一回合必須先放魔源 | 放合法指令中的第一張魔源 |
| 開局的重抽選擇 | 保留 |
| 封魔要不要翻開、可選的效果(可以回答「不使用」) | 不使用 |
| 非選不可的選擇 | 引擎列出的第一個合法選項;選卡時取張數最少的第一種 |

代打 SHALL 在事件記錄中留下 `{type: "timed_out", player}`,排在該指令產生的事件之前,並和這些事件一起依視角推送(`actor` 為被代打的玩家)。逾時 MUST NOT 直接判負。不計時的房間 MUST NOT 代打。

#### Scenario: 開局後開始計時
- **WHEN** 計時 30 秒的房間雙方到齊
- **THEN** 快照的 `time_left` 為 30;12 秒後為 18,沒有新事件

#### Scenario: 第一回合逾時
- **WHEN** 先攻玩家手上有魔源,第一回合 60 秒沒有動作
- **THEN** 事件為 `timed_out`、`source_placed`,仍是他的回合,期限重設;再 60 秒沒有動作,事件為 `timed_out`、`turn_ended`…,輪到對手

#### Scenario: 重抽選擇逾時
- **WHEN** 被問是否重抽的玩家逾時
- **THEN** 事件以 `timed_out` 開頭,他的手牌不變

#### Scenario: 指令重新計時
- **WHEN** 期限剩 10 秒時玩家送出被接受的指令
- **THEN** `time_left` 回到 `timer_seconds`;被拒絕的指令則維持 10 秒

#### Scenario: 不計時房
- **WHEN** 不計時的房間雙方都連著,一小時沒有動作
- **THEN** 沒有新事件,`time_left` 為 `null`

### Requirement: 對手沒有回應
線上房對局進行中,系統 SHALL 判定一方「沒有回應」,並公開在快照的 `unresponsive`(每個座位一個布林值),改變時推送給房間的連線:

- 計時房:該方連續被逾時代打 2 次(其間沒有自己送出指令)。
- 不計時房:輪到該方輸入,且該方沒有推送連線滿 60 秒;重新連上 SHALL 清除判定,再次斷線重新起算。

被判定的一方自己送出被接受的指令時 SHALL 清除判定與連續次數。`POST /api/rooms/{code}/absence` 以 `{action}` SHALL 讓另一方決定:`end` 使對局結束、自己獲勝,原因 `absent`(見 `game-engine`「棄權」),回應與推送同棄權;`wait` 清除這次的判定,之後該方再連續被代打 2 次(計時房)或再 60 秒沒有連線(不計時房)才再次判定。對手沒有被判定(包含被判定的是自己、非線上房、對局已結束)MUST 回 409 `room.not_absent`;`action` 不是 `end` 或 `wait` MUST 回 422 `room.bad_request`;兩者狀態都不變。對局結束後 `unresponsive` SHALL 全為 false。

#### Scenario: 連續逾時
- **WHEN** 計時房中玩家 0 連續 2 次被逾時代打
- **THEN** `unresponsive` 為 `[true, false]`,對局沒有結束

#### Scenario: 自己操作後清除
- **WHEN** 被判定的玩家送出被接受的指令
- **THEN** 他的 `unresponsive` 為 false,連續次數歸零

#### Scenario: 結束對局
- **WHEN** 玩家 0 被判定,玩家 1 以 `action: "end"` 呼叫
- **THEN** 事件為 `game_over`(玩家 1 獲勝,原因 `absent`);之後不再代打

#### Scenario: 繼續等
- **WHEN** 玩家 1 以 `action: "wait"` 呼叫,玩家 0 之後再被代打 1 次
- **THEN** 不判定;再被代打第 2 次時再次判定

#### Scenario: 對手沒有被判定
- **WHEN** 沒有人被判定時呼叫,或被判定的一方自己呼叫
- **THEN** 回應 409 `room.not_absent`,快照不變

#### Scenario: 不計時房斷線
- **WHEN** 不計時房輪到玩家 0,玩家 0 沒有連線滿 60 秒
- **THEN** 玩家 1 收到沒有事件的推送,`unresponsive` 為 `[true, false]`;沒有代打

#### Scenario: 不是輪到的人斷線
- **WHEN** 不計時房輪到玩家 0,玩家 1 沒有連線 5 分鐘
- **THEN** 不判定

### Requirement: 雙方都沒有回應時關閉房間
線上房對局進行中,計時房雙方都連續被逾時代打 2 次以上(不論是否選過「繼續等」)、或不計時房雙方都沒有推送連線滿 60 秒時,系統 SHALL 刪除房間,並以關閉碼 4404 關閉仍連著的推送連線;之後該房號回 404 `room.not_found`。

#### Scenario: 計時房雙方都不動
- **WHEN** 計時房雙方都連續被代打 2 次
- **THEN** 連著的推送連線以 4404 關閉,查詢該房間回 404

#### Scenario: 不計時房雙方都離線
- **WHEN** 不計時房雙方都沒有連線滿 60 秒
- **THEN** 查詢該房間回 404

### Requirement: 線上房每個時機都詢問封魔
線上房的對局 SHALL 開啟引擎的「每個時機都詢問」(`seal_ask_always`,見 game-engine「封魔的翻開」):封魔區有蓋著的卡的玩家,在對手每個可以回應的時機都被詢問,不論那張卡這時能不能翻開;對手只看得到在等他。本機房與 NPC 房 MUST NOT 開啟(只在能翻開時詢問)。計時房逾時時的代打與平常相同(不翻開)。

#### Scenario: 只有線上房開啟
- **WHEN** 分別建立線上房(雙方到齊)、本機房、NPC 房
- **THEN** 只有線上房的對局開啟每個時機都詢問

#### Scenario: 不能翻開時也詢問,對手看不出來
- **WHEN** 線上房中非回合玩家蓋著這個時機用不到的封魔,回合玩家放置魔源
- **THEN** 非回合玩家的快照有 `seal` 的詢問(`selections` 是空的,合法指令只有不翻開);回合玩家的快照只有 `{kind: "wait"}`;回答 `use: true` 回 400 `choice.invalid`,回答 `use: false` 後繼續

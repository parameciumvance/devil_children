## MODIFIED Requirements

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

## ADDED Requirements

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

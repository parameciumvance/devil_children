## MODIFIED Requirements

### Requirement: 建立本機房
`POST /api/rooms` SHALL 接受 `{mode: "local", decks: [<牌組>, <牌組>], seed?, first_player?}`,以兩副牌組開局,並回傳房號 `code`、雙方的玩家 token `player_tokens`(索引即玩家)、開局事件 `events` 與觀看者 `all` 的快照 `state`。每副牌組是預組的 id(字串),或自訂牌組 `{name?, cards: [{id, count}]}`。自訂牌組 MUST 由伺服器以構築規則檢查(40 張以上;魔源以外同名卡最多 4 張;卡號存在;張數是正整數),不合法時回 422 `deck.invalid`,訊息列出每一條違規;格式不對回 422 `deck.bad_request`。預組不存在、`decks` 不是兩副(線上房見 `online-room`),或 `mode` 不支援時 MUST 回 4xx 與錯誤碼,且不建立房間。同樣的 `seed` 與 `first_player` MUST 產生相同的開局。

#### Scenario: 建立本機房
- **WHEN** 以 `{mode: "local", decks: ["trial-heat", "trial-water-wind"], seed: 1}` 建房
- **THEN** 回應含 6 碼房號、兩個不同的 token、`first_player_decided` 等開局事件,`state` 的觀看者為 `all`,且雙方手牌都含卡號

#### Scenario: 不存在的預組
- **WHEN** `decks` 含不存在的預組 id
- **THEN** 回應 422,`code` 為 `deck.not_found`,房間數不變

#### Scenario: 尚未支援的模式
- **WHEN** 以 `local`、`npc`、`online` 以外的 `mode` 建房
- **THEN** 回應 422,`code` 為 `room.mode_unsupported`

#### Scenario: 自訂牌組
- **WHEN** `decks` 的第一副是合法的 `{cards: [...]}`(共 40 張)
- **THEN** 玩家 0 的手牌與牌堆合計 40 張,都是那副牌組裡的卡

#### Scenario: 不合法的自訂牌組
- **WHEN** 自訂牌組含 5 張同名的仲魔,或只有 39 張,或含不存在的卡號
- **THEN** 回應 422,`code` 為 `deck.invalid`,房間數不變

### Requirement: 事件記錄
`GET /api/rooms/{code}/events` SHALL 回傳該房自開局以來依觀看者過濾的全部事件(依發生順序),供前端重新整理後重建行動記錄。帶 `since=N` 時 SHALL 只回傳序號 N 之後的事件(序號 = 事件在記錄中的位置,從 0 起算)。指令、建房與加入的回應 SHALL 帶 `seq`(回應當下事件記錄的長度)。線上房尚未開局時回傳空清單。

#### Scenario: 重建記錄
- **WHEN** 開局後提交兩個合法指令,再讀取事件
- **THEN** 回應依序含開局事件與兩次指令產生的事件

#### Scenario: 只取後段
- **WHEN** 記下某次回應的 `seq`,再提交一個合法指令,然後以 `since=<那個 seq>` 讀取事件
- **THEN** 回應只含那個指令產生的事件

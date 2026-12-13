## MODIFIED Requirements

### Requirement: 建立本機房
`POST /api/rooms` SHALL 接受 `{mode: "local", decks: [<牌組>, <牌組>], seed?, first_player?}`,以兩副牌組開局,並回傳房號 `code`、雙方的玩家 token `player_tokens`(索引即玩家)、開局事件 `events` 與觀看者 `all` 的快照 `state`。每副牌組是預組的 id(字串),或自訂牌組 `{name?, cards: [{id, count}]}`。自訂牌組 MUST 由伺服器以構築規則檢查(40 張以上;魔源以外同名卡最多 4 張;卡號存在;張數是正整數),不合法時回 422 `deck.invalid`,訊息列出每一條違規;格式不對回 422 `deck.bad_request`。預組不存在、`decks` 不是兩副(線上房見 `online-room`),或 `mode` 不支援時 MUST 回 4xx 與錯誤碼,且不建立房間。同樣的 `seed` 與 `first_player` MUST 產生相同的開局。

#### Scenario: 建立本機房
- **WHEN** 以 `{mode: "local", decks: ["starter", "theme-magic"], seed: 1}` 建房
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

### Requirement: 預組與卡片資料
`GET /api/decks` SHALL 回傳預組清單 `[{id, name, count, cards: [{id, count}]}]`;`GET /api/cards` SHALL 回傳全部卡片定義(`data/cards.json` 的欄位,另加 `implemented`:該卡的效果已由引擎實作,或該卡不需要效果實作時為 true),供前端顯示數值與卡面原文。`GET /api/card-text/{lang}` SHALL 回傳 `data/cards.<lang>.json` 的內容(顯示用的卡名、效果文、魔法名、種族);沒有該語言時 MUST 回 404 `lang.not_found`。

#### Scenario: 列出預組
- **WHEN** 請求 `GET /api/decks`
- **THEN** 回應含 `starter` 與 `theme-magic`,張數各 40,`cards` 的張數合計等於 `count`

#### Scenario: 效果是否已實作
- **WHEN** 請求 `GET /api/cards`
- **THEN** 降魔殿 FD-001–163 與 FC-001–042 的 `implemented` 都是 true

#### Scenario: 卡片文字
- **WHEN** 請求 `GET /api/card-text/zh-TW`
- **THEN** 回應涵蓋全部卡號,FD-053 的 `name` 是代理版卡名;請求 `GET /api/card-text/xx` 時回應 404 `lang.not_found`

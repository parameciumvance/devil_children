# battle-api Specification

## Purpose
對戰服務的 HTTP 介面：建立房間、提交指令、取得依觀看者過濾的對局快照與事件，以及前端需要的預組與卡片資料。

## Requirements

### Requirement: 建立本機房
`POST /api/rooms` SHALL 接受 `{mode: "local", decks: [<預組 id>, <預組 id>], seed?, first_player?}`，以兩副預組開局，並回傳房號 `code`、雙方的玩家 token `player_tokens`（索引即玩家）、開局事件 `events` 與觀看者 `all` 的快照 `state`。預組不存在、`decks` 不是兩副，或 `mode` 不是 `local` 時 MUST 回 4xx 與錯誤碼，且不建立房間。同樣的 `seed` 與 `first_player` MUST 產生相同的開局。

#### Scenario: 建立本機房
- **WHEN** 以 `{mode: "local", decks: ["trial-heat", "trial-water-wind"], seed: 1}` 建房
- **THEN** 回應含 6 碼房號、兩個不同的 token、`first_player_decided` 等開局事件，`state` 的觀看者為 `all`,且雙方手牌都含卡號

#### Scenario: 不存在的預組
- **WHEN** `decks` 含不存在的預組 id
- **THEN** 回應 422,`code` 為 `deck.not_found`,房間數不變

#### Scenario: 尚未支援的模式
- **WHEN** 以 `mode: "online"` 建房
- **THEN** 回應 422,`code` 為 `room.mode_unsupported`

### Requirement: 提交指令
`POST /api/rooms/{code}/commands` SHALL 以標頭 `X-Player-Token` 識別玩家,接受 `{command: {...}}`。伺服器 MUST 以 token 對應的玩家覆寫指令中的 `player`。合法時回傳 `{actor, events, state}`;引擎拒絕時 MUST 回 400 與引擎的錯誤碼,且對局狀態不變。房號不存在 MUST 回 404 `room.not_found`;token 不屬於該房 MUST 回 403 `room.bad_token`。

#### Scenario: 合法指令
- **WHEN** 回合玩家以自己的 token 提交 `{type: "place_source", card: <手牌中的魔源 uid>}`
- **THEN** 回應 200,`events` 含 `source_placed`,`state` 中該魔源在上魔力場

#### Scenario: 非法指令
- **WHEN** 非回合玩家以自己的 token 提交 `{type: "end_turn"}`
- **THEN** 回應 400,`code` 為 `turn.not_yours`,之後讀取的快照與提交前相同

#### Scenario: 自報玩家被忽略
- **WHEN** 玩家 1 的 token 提交 `{type: "end_turn", player: 0}`,而目前是玩家 0 的回合
- **THEN** 回應 400 `turn.not_yours`

#### Scenario: 錯誤的 token
- **WHEN** 提交時沒有帶 token,或帶了其他房間的 token
- **THEN** 回應 403 `room.bad_token`

### Requirement: 對局快照
`GET /api/rooms/{code}/state` SHALL 以 `X-Player-Token` 決定觀看者(本機房一律為 `all`)並回傳快照。快照 MUST 包含:回合數、回合玩家、先攻玩家、階段、是否必須先放魔源、勝者與勝因、等待中的玩家 `awaited`,以及雙方的手牌、牌堆張數、墓地、上 / 下魔力場、交戰區與備戰區的仲魔、封魔、得點。每張卡以 `{uid, card}` 表示(`card` 為卡號)。仲魔 MUST 另附目前的攻擊力、HP、得點、傷害、狀態、疊放的卡、魔裝、屬性與結界屬性(數值含魔裝加減)。快照 MUST 附上 `legal`:等待中的玩家目前可以提交的指令清單(付費省略,由伺服器自動挑選);遊戲結束時為空。

#### Scenario: 仲魔數值含魔裝
- **WHEN** 交戰區的ミズチ(20 / 20)裝備ハイドアーマー(+10 / +30)後讀取快照
- **THEN** 該仲魔的 `attack` 為 30、`hp` 為 50,`equips` 含該魔裝

#### Scenario: 合法指令清單
- **WHEN** 先攻首回合、手牌有魔源時讀取快照
- **THEN** `legal` 只有 `place_source` 指令,每個手牌魔源一個

### Requirement: 依觀看者過濾
快照與事件 SHALL 依觀看者過濾,過濾只在伺服器的單一位置進行。觀看者為某一玩家時,對手的手牌與牌堆 MUST 只給張數、對手蓋著的封魔 MUST 只表示「有封魔」而不含卡號、對手抽到的卡 MUST 不含卡號;觀看者為 `all` 時全部公開。

#### Scenario: 玩家視角看不到對手手牌
- **WHEN** 以觀看者 0 產生快照
- **THEN** 玩家 1 的手牌只有張數,玩家 1 的封魔只有 `hidden: true`

#### Scenario: 全視角
- **WHEN** 以觀看者 `all` 產生快照
- **THEN** 雙方手牌與封魔都含卡號

#### Scenario: 抽牌事件
- **WHEN** 以觀看者 0 過濾玩家 1 的 `card_drawn` 事件
- **THEN** 事件保留 `player`,但不含 `card`

### Requirement: 事件記錄
`GET /api/rooms/{code}/events` SHALL 回傳該房自開局以來依觀看者過濾的全部事件(依發生順序),供前端重新整理後重建行動記錄。

#### Scenario: 重建記錄
- **WHEN** 開局後提交兩個合法指令,再讀取事件
- **THEN** 回應依序含開局事件與兩次指令產生的事件

### Requirement: 預組與卡片資料
`GET /api/decks` SHALL 回傳預組清單 `[{id, name, count}]`;`GET /api/cards` SHALL 回傳全部卡片定義(`data/cards.json` 的欄位,另加 `implemented`:該卡的效果已由引擎實作,或該卡不需要效果實作時為 true),供前端顯示卡名、數值與效果文。

#### Scenario: 列出預組
- **WHEN** 請求 `GET /api/decks`
- **THEN** 回應含 `trial-heat` 與 `trial-water-wind`,張數各 40

#### Scenario: 效果是否已實作
- **WHEN** 請求 `GET /api/cards`
- **THEN** アギ(FD-135)的 `implemented` 為 true,尚未實作的降魔為 false,香草仲魔與魔源為 true

### Requirement: 靜態前端
服務 SHALL 在 `/` 提供 `frontend/` 的對戰畫面,卡圖在 `/assets/cards/<卡號>.webp`。

#### Scenario: 首頁
- **WHEN** 請求 `GET /`
- **THEN** 回應 200 的 HTML

## MODIFIED Requirements

### Requirement: 金手指端點
`POST /api/rooms/{code}/debug` SHALL 接受下列其中一種操作,並回傳 `{events, state}`:

- `{op: "add_to_hand", player, card}`:建立一張新卡(卡號 `card`,所有者 `player`)加進該玩家手牌。
- `{op: "add_mana", player, card}`:建立一張新的魔源卡放到該玩家的上魔力場;`card` MUST 是魔源。
- `{op: "set_score", player, score}`:把該玩家得點設為 `score`,範圍 0–19。
- `{op: "set_damage", demon, damage}`:把場上仲魔的累積傷害設為 `damage`,範圍 0 到該仲魔 HP − 1。
- `{op: "set_dice", values}`:指定接下來幾次擲骰的點數(1–6 的整數清單,1–20 個);用完後恢復亂數。

只有 `local` 房可用,其他模式 MUST 回 403 `debug.forbidden`。卡號不存在、類型不符、玩家或仲魔不存在、數值超出範圍時 MUST 回 4xx 與錯誤碼(`debug.bad_card`、`debug.bad_target`、`debug.bad_value`;未知的 `op` 為 `debug.bad_op`),且狀態不變。遊戲結束後 MUST 回 409 `game.over`。金手指不檢查回合與付費。

#### Scenario: 加卡進手牌
- **WHEN** 對玩家 0 送出 `{op: "add_to_hand", player: 0, card: "FD-039"}`
- **THEN** 玩家 0 的手牌多一張トロール,有新的 uid

#### Scenario: 加魔源
- **WHEN** 對玩家 1 送出 `{op: "add_mana", player: 1, card: "FD-161"}`
- **THEN** 玩家 1 的上魔力場多一張マッカ

#### Scenario: 非魔源不能加到魔力場
- **WHEN** 送出 `{op: "add_mana", player: 0, card: "FD-039"}`
- **THEN** 回應 422 `debug.bad_card`,狀態不變

#### Scenario: 調整傷害
- **WHEN** 對 HP 30 的仲魔送出 `damage: 20`
- **THEN** 該仲魔累積傷害為 20,剩餘 HP 10

#### Scenario: 不能用金手指打倒或獲勝
- **WHEN** 送出等於 HP 的傷害,或得點 20
- **THEN** 回應 422 `debug.bad_value`,狀態不變

#### Scenario: 指定骰子
- **WHEN** 送出 `{op: "set_dice", values: [3, 6]}` 後連續擲骰兩次
- **THEN** 點數依序為 3、6;`values` 含 0 或 7 時回應 422 `debug.bad_value`

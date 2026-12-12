## ADDED Requirements

### Requirement: 快照的魔力池
快照中每位玩家 MUST 另附 `pool: {red, blue}`:以魔法得到、還沒用掉的魔力(見 game-engine「魔法產生的魔力」)。雙方都看得到。`legal` 列出的指令 MUST 把魔力池算進付得起的範圍。

#### Scenario: 得到魔力之後
- **WHEN** 玩家 0 的とけいウサギ使用魔法之後,玩家 1 讀取快照
- **THEN** `players[0].pool` 是 `{red: 0, blue: 1}`

## MODIFIED Requirements

### Requirement: 預組與卡片資料
`GET /api/decks` SHALL 回傳預組清單 `[{id, name, count, cards: [{id, count}]}]`;`GET /api/cards` SHALL 回傳全部卡片定義(`data/cards.json` 的欄位,另加 `implemented`:該卡的效果已由引擎實作,或該卡不需要效果實作時為 true),供前端顯示卡名、數值與效果文。

#### Scenario: 列出預組
- **WHEN** 請求 `GET /api/decks`
- **THEN** 回應含 `trial-heat` 與 `trial-water-wind`,張數各 40,`cards` 的張數合計等於 `count`

#### Scenario: 效果是否已實作
- **WHEN** 請求 `GET /api/cards`
- **THEN** 降魔殿 FD-001–163 與 FC-001–042 的 `implemented` 都是 true

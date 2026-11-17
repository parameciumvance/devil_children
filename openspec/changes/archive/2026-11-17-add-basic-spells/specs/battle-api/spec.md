## MODIFIED Requirements

### Requirement: 預組與卡片資料
`GET /api/decks` SHALL 回傳預組清單 `[{id, name, count}]`;`GET /api/cards` SHALL 回傳全部卡片定義(`data/cards.json` 的欄位,另加 `implemented`:該卡的效果已由引擎實作,或該卡不需要效果實作時為 true),供前端顯示卡名、數值與效果文。

#### Scenario: 列出預組
- **WHEN** 請求 `GET /api/decks`
- **THEN** 回應含 `trial-heat` 與 `trial-water-wind`,張數各 40

#### Scenario: 效果是否已實作
- **WHEN** 請求 `GET /api/cards`
- **THEN** アギ(FD-135)的 `implemented` 為 true,尚未實作的降魔為 false,香草仲魔與魔源為 true

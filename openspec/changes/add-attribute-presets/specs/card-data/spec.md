## MODIFIED Requirements

### Requirement: 預組
`data/decks/*.json` SHALL 各定義一副預組 `{id, name, order, cards: [{id, count}]}`。每副預組 MUST 合乎構築規則:總張數 40 張以上、魔源以外的同名卡 4 張以內,且只使用 `cards.json` 中存在的卡。`load_decks()` SHALL 依 `order`(由小到大)排列預組,`/api/decks` 與首頁、構築頁的選單都照這個順序。

預組 SHALL 有兩類:

- 入門組:`trial-heat`「入門・熱之試煉」、`trial-water-wind`「入門・水風之試煉」,只用香草仲魔、結界仲魔與簡單效果的卡,排在最前面。
- 屬性組:`attr-heat`「熱之魔道」、`attr-water`「水之魔道」、`attr-wind`「風之魔道」、`attr-holy`「聖之魔道」、`attr-dark`「闇之魔道」,依這個順序排在入門組之後。仲魔以該屬性為主,FD 與 FC 的卡混用。

#### Scenario: 預組合法
- **WHEN** 載入 `data/decks/` 下的每副預組
- **THEN** 張數 ≥ 40、魔源以外每種卡 ≤ 4 張,且每個卡號都存在於 `cards.json`

#### Scenario: 預組的順序
- **WHEN** 請求 `GET /api/decks`
- **THEN** 依序是 `trial-heat`、`trial-water-wind`、`attr-heat`、`attr-water`、`attr-wind`、`attr-holy`、`attr-dark`

#### Scenario: 屬性組以該屬性為主
- **WHEN** 檢查每副屬性組的仲魔
- **THEN** 該屬性的仲魔佔全部仲魔張數的四分之三以上

## ADDED Requirements

### Requirement: 入門組與主題組
`data/decks/*.json` SHALL 各定義一副預組 `{id, name, order, cards: [{id, count}]}`。每副預組 MUST 合乎構築規則:總張數 40 張以上、魔源以外的同名卡 4 張以內,且只使用 `cards.json` 中存在的卡。`load_decks()` SHALL 依 `order`(由小到大)排列預組,`/api/decks` 與首頁、構築頁的選單都照這個順序。

預組 SHALL 有兩類:

- 入門組:`starter`「初始之試煉」一副,排在最前面。只用香草仲魔、結界仲魔與簡單效果的卡,五種卡片都有;仲魔 MUST 混合熱、水、風,任何一種屬性都 MUST NOT 超過五分之二。
- 主題組:`theme-magic`「魔法連發」、`theme-sleep`「夢魘沉睡」、`theme-oni`「羅剎狂怒」、`theme-blade`「神兵突襲」、`theme-fusion`「降伏合體」、`theme-giant`「巨神降臨」,依這個順序排在入門組之後。每副以互相搭配的卡組成一種戰術,FD 與 FC 的卡混用;任何一種屬性的仲魔都 MUST NOT 超過全部仲魔張數的一半。

#### Scenario: 預組合法
- **WHEN** 載入 `data/decks/` 下的每副預組
- **THEN** 張數 ≥ 40、魔源以外每種卡 ≤ 4 張,且每個卡號都存在於 `cards.json`

#### Scenario: 預組的順序
- **WHEN** 請求 `GET /api/decks`
- **THEN** 依序是 `starter`、`theme-magic`、`theme-sleep`、`theme-oni`、`theme-blade`、`theme-fusion`、`theme-giant`

#### Scenario: 主題組不是單一屬性
- **WHEN** 檢查每副主題組的仲魔
- **THEN** 每種屬性的張數都不超過全部仲魔張數的一半

#### Scenario: 入門組不會被一種結界擋住
- **WHEN** 檢查 `starter` 的仲魔
- **THEN** 熱、水、風都有,每種屬性不超過全部仲魔張數的五分之二

## REMOVED Requirements

### Requirement: 預組
**Reason**: 兩副入門組與五副屬性組換成一副入門組與六副主題組。
**Migration**: 見「入門組與主題組」;舊的預組 id 不再存在。

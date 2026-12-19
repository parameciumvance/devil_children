## ADDED Requirements

### Requirement: 收錄產品
`data/cards.json` 的每張卡 SHALL 有 `sets`:收錄該卡的產品代號清單,至少一個,不重複。目前的代號只有 `goumaden`(降魔傳,包含補充包、黑之傳承與赤之傳承兩款基本包、轉卡機版);載入時遇到缺少、空的、重複或未知的代號 MUST 報錯。

#### Scenario: 降魔傳的卡
- **WHEN** 載入卡片資料
- **THEN** FD-001–163 與 FC-001–042 的 `sets` 都是 `goumaden`

#### Scenario: 未知的產品代號
- **WHEN** 某張卡的 `sets` 有不在清單中的代號
- **THEN** 載入失敗,錯誤訊息指出卡號

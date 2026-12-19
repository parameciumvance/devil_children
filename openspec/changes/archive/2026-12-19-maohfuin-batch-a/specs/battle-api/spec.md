## ADDED Requirements

### Requirement: 快照的結界清單
快照中的仲魔 SHALL 以 `barriers`(屬性的陣列,可以是空的)表示目前生效的全部結界,含魔裝給的;取代原本單一值的 `barrier`。介面 SHALL 在該仲魔上標出每一種。

#### Scenario: 魔裝給的結界
- **WHEN** 有【結界闇】的仲魔裝著天使の翼
- **THEN** `barriers` 含 `dark` 與 `water`,畫面標出兩種結界

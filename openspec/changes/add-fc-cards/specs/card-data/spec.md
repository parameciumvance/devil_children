## ADDED Requirements

### Requirement: 收錄範圍
`data/cards.json` SHALL 收錄 FD-001–163 與「魔伝復活」FC-001–042,共 205 張。不同卡號的卡 MAY 有相同的 `name_ja`(FC-001 クール、FC-005 ベール 與 FD 的同名卡數值不同);同名卡的張數上限 MUST 以 `name_ja` 跨卡號累計。

#### Scenario: 同名不同號合計超過上限
- **WHEN** 牌組有 FD-001 クール 3 張與 FC-001 クール 2 張
- **THEN** 牌組驗證回報同名卡 5 張、最多 4 張

#### Scenario: 同名不同號合計在上限內
- **WHEN** 牌組有 FD-001 クール 2 張與 FC-001 クール 2 張,其餘合法
- **THEN** 牌組驗證沒有問題

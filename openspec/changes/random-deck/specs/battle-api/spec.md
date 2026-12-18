## ADDED Requirements

### Requirement: 隨機生成牌組
`GET /api/random-deck` SHALL 回傳一副依 deck-builder「隨機生成牌組」生成的牌組 `{count, cards: [{id, count}]}`(依卡號排序)。可帶整數參數 `seed`:同一個 `seed` MUST 得到相同的牌組;不帶時每次不同。生成的牌組以自訂牌組的形式用於建房,伺服器不保存它。

#### Scenario: 同一個種子
- **WHEN** 兩次請求 `GET /api/random-deck?seed=7`
- **THEN** 兩次的 `cards` 相同,`count` 是 40

#### Scenario: 用生成的牌組開局
- **WHEN** 把 `GET /api/random-deck` 的 `cards` 當作自訂牌組建立 NPC 房
- **THEN** 建房成功

## ADDED Requirements

### Requirement: 快照的操作提示
快照 MUST 附上 `blocked`(不能做的動作與原因)與 `forecasts`(每個攻擊指令的預測),內容見 game-engine「不能做的動作的原因」「攻擊的預測」。兩者和 `legal` 一樣只給能代表等待中玩家的觀看者,其他人 MUST 得到空清單。

#### Scenario: 對手看不到
- **WHEN** 輪到玩家 0,玩家 1 讀取快照
- **THEN** `blocked` 與 `forecasts` 為空

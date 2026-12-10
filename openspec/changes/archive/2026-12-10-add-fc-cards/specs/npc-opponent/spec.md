## MODIFIED Requirements

### Requirement: 能打完整局
NPC 對 NPC、以及 NPC 對任意合法出牌的對手,對局 SHALL 都能結束(不會卡在某個選擇,也不會無限地做沒有進展的行動)。同一副牌組對隨機出牌的對手,NPC 的勝率 SHALL 明顯高於一半。

#### Scenario: NPC 互打
- **WHEN** 兩個 NPC 以全部已收錄的卡(FD 與 FC)隨機組成的牌組對戰
- **THEN** 對局在 1500 個指令內結束

## ADDED Requirements

### Requirement: 評估牌堆的剩餘張數
NPC 的盤面評估 SHALL 計入雙方牌堆的剩餘張數:牌堆越接近抽完,該方的評估越低。NPC MUST NOT 為了造成傷害把自己的牌堆捨到下次抽牌就落敗,除非這樣能當場獲勝。

#### Scenario: 不捨光自己的牌堆
- **WHEN** NPC 的ルシファーフロスト可以使用魔法,牌堆剩 5 張,對手場上有 HP 50 的仲魔,打倒牠不會獲勝
- **THEN** NPC 不選 5 張

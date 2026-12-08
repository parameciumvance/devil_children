## ADDED Requirements

### Requirement: 線上房每個時機都詢問封魔
線上房的對局 SHALL 開啟引擎的「每個時機都詢問」(`seal_ask_always`,見 game-engine「封魔的翻開」):封魔區有蓋著的卡的玩家,在對手每個可以回應的時機都被詢問,不論那張卡這時能不能翻開;對手只看得到在等他。本機房與 NPC 房 MUST NOT 開啟(只在能翻開時詢問)。計時房逾時時的代打與平常相同(不翻開)。

#### Scenario: 只有線上房開啟
- **WHEN** 分別建立線上房(雙方到齊)、本機房、NPC 房
- **THEN** 只有線上房的對局開啟每個時機都詢問

#### Scenario: 不能翻開時也詢問,對手看不出來
- **WHEN** 線上房中非回合玩家蓋著這個時機用不到的封魔,回合玩家放置魔源
- **THEN** 非回合玩家的快照有 `seal` 的詢問(`selections` 是空的,合法指令只有不翻開);回合玩家的快照只有 `{kind: "wait"}`;回答 `use: true` 回 400 `choice.invalid`,回答 `use: false` 後繼續

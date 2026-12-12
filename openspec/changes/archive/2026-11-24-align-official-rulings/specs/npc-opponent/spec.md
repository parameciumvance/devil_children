## MODIFIED Requirements

### Requirement: 基本戰術
NPC SHALL 至少做到:

- 對手場上沒有仲魔時攻擊(直接得點)。
- 一次攻擊能讓得點達到 20 時攻擊。
- 手牌有魔源且這回合還沒放時放置。
- 自己場上沒有仲魔、對手有能攻擊的仲魔時,叫得出仲魔就叫。
- 打不倒對手、反擊又會被打倒時不攻擊。
- 蓋著的ガードカプセル能讓自己的仲魔不被打倒時翻開。
- 起手沒有魔源時重抽。

#### Scenario: 直接攻擊
- **WHEN** NPC 的交戰區有正位的仲魔,對手場上沒有仲魔
- **THEN** `choose_command` 回傳 `attack`

#### Scenario: 不送死
- **WHEN** NPC 只有一隻 20 / 20 的仲魔,對手交戰區是 40 / 50 的正位仲魔
- **THEN** `choose_command` 不回傳 `attack`

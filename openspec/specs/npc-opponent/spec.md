# npc-opponent Specification

## Purpose
NPC 對手的決策:輪到 NPC 時從合法指令中挑一個。房間怎麼驅動 NPC 見 battle-api。

## Requirements

### Requirement: 選擇指令
`choose_command(game, me)` SHALL 在輪到玩家 `me` 時回傳一個指令,且它 MUST 是 `legal_commands(game)` 的其中一個。呼叫 MUST NOT 改動對局(狀態、亂數產生器、事件記錄)。等待中的選擇(封魔、選卡、數量、區域、仲魔)也由它回答。

#### Scenario: 合法且不改動對局
- **WHEN** 在 NPC 的回合呼叫 `choose_command`
- **THEN** 回傳的指令在 `legal_commands` 之內,對局狀態與亂數狀態和呼叫前相同

#### Scenario: 回答選擇
- **WHEN** 對手以マリンカリン要 NPC 捨 1 張手牌
- **THEN** 回傳一個合法的 `choose`,送出後 NPC 的手牌少 1 張

### Requirement: 只用看得到的資訊
NPC 的決策 MUST 只依據它看得到的資訊:自己的手牌、雙方的場面與墓地、對手手牌的張數。對手手牌的內容、雙方牌堆的順序、之後的骰子點數 MUST NOT 影響決策。

#### Scenario: 對手的手牌內容
- **WHEN** 只把對手的手牌換成別的卡(張數相同)、把雙方牌堆的順序倒過來
- **THEN** 盤面評估與 `choose_command` 的結果不變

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

### Requirement: 能打完整局
NPC 對 NPC、以及 NPC 對任意合法出牌的對手,對局 SHALL 都能結束(不會卡在某個選擇,也不會無限地做沒有進展的行動)。同一副牌組對隨機出牌的對手,NPC 的勝率 SHALL 明顯高於一半。

#### Scenario: NPC 互打
- **WHEN** 兩個 NPC 以全部已收錄的卡(FD 與 FC)隨機組成的牌組對戰
- **THEN** 對局在 1500 個指令內結束

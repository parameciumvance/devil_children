## ADDED Requirements

### Requirement: 快照標示不受傷害的仲魔
快照的每隻仲魔 SHALL 有布林欄位 `guard`:這回合不受傷害時為 true。雙方都看得到。

#### Scenario: ホーリーバリア
- **WHEN** 翻開ホーリーバリア指定一隻聖仲魔
- **THEN** 雙方快照中那隻仲魔的 `guard` 為 true,對手的回合結束後為 false

### Requirement: 放回牌堆的卡
仲魔放回牌堆的事件 `demon_to_deck {player, demon, cards, trashed}` SHALL 對雙方公開,因為那些卡原本就在場上;之後的牌堆內容 MUST 照樣只給張數。

#### Scenario: 對手看到事件
- **WHEN** 攻擊的仲魔因ダークゲート放回牌堆
- **THEN** 雙方都收到 `demon_to_deck`,快照只有牌堆的張數

### Requirement: 標示以封魔區為對象的降魔
`GET /api/cards` 的每張卡 SHALL 有布林欄位 `targets_seal`:這張降魔的 `target_player` 指的是那位魔力戰士的封魔區時為 true,畫面據此讓玩家點封魔區。

#### Scenario: 魔力探知機與デビゲノム
- **WHEN** 取得卡片清單
- **THEN** 只有 SD-038 與 SD-039 的 `targets_seal` 為 true

### Requirement: 封魔區的卡進墓地的事件
蓋著的卡因效果進墓地時,`card_trashed` 的 `zone` SHALL 是 `"seal"`,並對雙方公開是哪一張(墓地是公開的)。

#### Scenario: 對手的封魔
- **WHEN** 以魔力探知機指定對手的封魔區
- **THEN** 雙方都收到 `card_trashed`,`zone` 是 `"seal"`,帶有那張卡的 uid

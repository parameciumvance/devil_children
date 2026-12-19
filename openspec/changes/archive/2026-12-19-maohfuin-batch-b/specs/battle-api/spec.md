## MODIFIED Requirements

### Requirement: 依觀看者過濾
快照與事件 SHALL 依觀看者過濾,過濾只在伺服器的單一位置進行。觀看者為某一玩家時,對手的手牌與牌堆 MUST 只給張數、對手蓋著的封魔 MUST 只表示「有封魔」而不含卡號、對手抽到的卡 MUST 不含卡號;等待中的選擇只有被問的玩家看得到內容,其他玩家 MUST 只看到 `{kind: "wait", player}`;`hand_revealed` 事件的 `cards` 與 `card_ids` 只有使用者與被看的玩家看得到;`deck_peeked` 事件的 `cards` 與 `card_ids` 只有使用者看得到,牌堆的主人也 MUST NOT 看到。觀看者為 `all` 時全部公開。

#### Scenario: 玩家視角看不到對手手牌
- **WHEN** 以觀看者 0 產生快照
- **THEN** 玩家 1 的手牌只有張數,玩家 1 的封魔只有 `hidden: true`

#### Scenario: 全視角
- **WHEN** 以觀看者 `all` 產生快照
- **THEN** 雙方手牌與封魔都含卡號

#### Scenario: 抽牌事件
- **WHEN** 以觀看者 0 過濾玩家 1 的 `card_drawn` 事件
- **THEN** 事件保留 `player`,但不含 `card`

#### Scenario: 看不到對手的選項
- **WHEN** 玩家 1 被問要不要翻開封魔時,以觀看者 0 產生快照
- **THEN** `pending` 為 `{kind: "wait", player: 1}`,`legal` 為空

#### Scenario: 看牌堆的內容
- **WHEN** 玩家 0 看玩家 1 的牌堆,以觀看者 1 過濾事件與快照
- **THEN** `deck_peeked` 沒有 `cards`,`pending` 是 `{kind: "wait", player: 0}`

## ADDED Requirements

### Requirement: 看到的卡附卡號
手牌與牌堆裡的卡不在觀看者的快照中,所以 `hand_revealed`、`deck_peeked`、`deck_revealed` 事件,以及 `order` 與ゴールデン盗賊団的 `pending`,SHALL 在 `cards`(uid)之外附上依序對應的 `card_ids`(卡號)。`card_ids` 的過濾 MUST 與 `cards` 相同。

#### Scenario: 看對手的手牌
- **WHEN** 線上房的玩家 0 以效果看玩家 1 的手牌
- **THEN** 玩家 0 收到的 `hand_revealed` 有 `card_ids`,行動記錄顯示卡名

### Requirement: 快照的魔源資訊
快照的每位玩家 SHALL 附 `extra_sources`(這回合還能多放幾張マグネタイト或魔石),`pool` SHALL 含 `white`。線上房逾時代打遇到 `order` 時 SHALL 照原本的順序回答,遇到ガネーシャ的詢問時 SHALL 選擇不捨牌。

#### Scenario: 使用金蘋果派之後
- **WHEN** 使用金のリンゴパイ後讀取快照
- **THEN** 該玩家的 `extra_sources` 是 1;放魔石後變成 0

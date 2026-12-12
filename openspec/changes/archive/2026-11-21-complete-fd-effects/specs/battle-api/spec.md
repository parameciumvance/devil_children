## MODIFIED Requirements

### Requirement: 對局快照
`GET /api/rooms/{code}/state` SHALL 以 `X-Player-Token` 決定觀看者(本機房一律為 `all`)並回傳快照。快照 MUST 包含:回合數、回合玩家、先攻玩家、階段、是否必須先放魔源、勝者與勝因、等待中的玩家 `awaited`,以及雙方的手牌、牌堆張數、墓地、上 / 下魔力場、交戰區與備戰區的仲魔、封魔、得點。每張卡以 `{uid, card}` 表示(`card` 為卡號)。仲魔 MUST 另附目前的攻擊力、HP、得點、傷害、狀態、疊放的卡、魔裝、屬性與結界屬性(數值含魔裝與回合內的加減),以及 `owner`(卡的所有者)、`temp`(回合結束時會送墓地)、`finisher`(有已實作的必殺)。快照 MUST 另附 `pending`(等待中的選擇,沒有時為 null)與 `lands`(本回合生效的ランド屬性)。快照 MUST 附上 `legal`:等待中的玩家目前可以提交的指令清單(付費省略,由伺服器自動挑選);遊戲結束時為空。等待選擇時 `legal` 只有 `choose` 指令,且要以被問的玩家的 token 提交。

#### Scenario: 仲魔數值含魔裝
- **WHEN** 交戰區的ミズチ(20 / 20)裝備ハイドアーマー(+10 / +30)後讀取快照
- **THEN** 該仲魔的 `attack` 為 30、`hp` 為 50,`equips` 含該魔裝

#### Scenario: 合法指令清單
- **WHEN** 先攻首回合、手牌有魔源時讀取快照
- **THEN** `legal` 只有 `place_source` 指令,每個手牌魔源一個

#### Scenario: 等待另一位玩家選擇
- **WHEN** 玩家 0 對玩家 1 使用マリンカリン後讀取快照(觀看者 `all`)
- **THEN** `pending.kind` 為 `cards`、`pending.player` 為 1,`awaited` 為 1,`legal` 全部是 `choose`

### Requirement: 依觀看者過濾
快照與事件 SHALL 依觀看者過濾,過濾只在伺服器的單一位置進行。觀看者為某一玩家時,對手的手牌與牌堆 MUST 只給張數、對手蓋著的封魔 MUST 只表示「有封魔」而不含卡號、對手抽到的卡 MUST 不含卡號;等待中的選擇只有被問的玩家看得到內容,其他玩家 MUST 只看到 `{kind: "wait", player}`;`hand_revealed` 事件的 `cards` 只有使用者與被看的玩家看得到。觀看者為 `all` 時全部公開。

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

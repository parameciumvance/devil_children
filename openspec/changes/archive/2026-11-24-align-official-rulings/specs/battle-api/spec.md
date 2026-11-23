## MODIFIED Requirements

### Requirement: 對局快照
`GET /api/rooms/{code}/state` SHALL 以 `X-Player-Token` 決定觀看者(本機房一律為 `all`)並回傳快照。快照 MUST 包含:回合數、回合玩家、先攻玩家、階段、是否必須先放魔源、勝者與勝因、等待中的玩家 `awaited`,以及雙方的手牌、牌堆張數、墓地、上 / 下魔力場、交戰區與備戰區的仲魔、封魔、得點。每張卡以 `{uid, card}` 表示(`card` 為卡號)。仲魔 MUST 另附目前的攻擊力、HP、得點、傷害、狀態、疊放的卡、魔裝、屬性與結界屬性(數值含魔裝與回合內的加減),以及 `owner`(卡的所有者)、`temp`(回合結束時會送墓地)、`finisher`(有已實作的必殺)。快照 MUST 另附 `pending`(等待中的選擇,沒有時為 null)與 `lands`(本回合生效的ランド屬性)。快照 MUST 附上 `legal`:等待中的玩家目前可以提交的指令清單(付費省略,由伺服器自動挑選);遊戲結束時為空。等待選擇時 `legal` 只有 `choose` 指令,且要以被問的玩家的 token 提交。

快照 MUST 另附 `playing`:已經從手牌打出、還在等封魔回應的卡(`{uid, card, player, action}`,`action` 是 `summon` / `harmonize` / `equip` / `necroma` / `spell`),雙方都看得到。`pending.kind` 另有 `option`(起手重抽)、`player`、`retarget`(見 game-engine「中途的選擇」)。對局可能在第 1 回合開始之前就有等待中的選擇(起手重抽,這時 `turn` 為 0)。

#### Scenario: 仲魔數值含魔裝
- **WHEN** 交戰區的ミズチ(20 / 20)裝備ハイドアーマー(+10 / +30)後讀取快照
- **THEN** 該仲魔的 `attack` 為 30、`hp` 為 50,`equips` 含該魔裝

#### Scenario: 合法指令清單
- **WHEN** 先攻首回合、手牌有魔源時讀取快照
- **THEN** `legal` 只有 `place_source` 指令,每個手牌魔源一個

#### Scenario: 等待另一位玩家選擇
- **WHEN** 玩家 0 對玩家 1 使用マリンカリン後讀取快照(觀看者 `all`)
- **THEN** `pending.kind` 為 `cards`、`pending.player` 為 1,`awaited` 為 1,`legal` 全部是 `choose`

#### Scenario: 打出的卡
- **WHEN** 玩家 0 召喚仲魔、玩家 1 正被問要不要翻開封魔時讀取快照
- **THEN** `playing` 有那張仲魔(`action: "summon"`),牠不在玩家 0 的手牌也不在場上

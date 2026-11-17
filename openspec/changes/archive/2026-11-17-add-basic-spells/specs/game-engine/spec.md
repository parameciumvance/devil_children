## ADDED Requirements

### Requirement: 降魔的使用
回合玩家 SHALL 能在回合進行中以 `cast_spell {card, target, payment?}` 使用手牌中的降魔:支付費用、結算效果,然後把降魔送進自己的墓地。`target` 是場上仲魔的 uid(雙方皆可)。卡不在手牌 MUST 拋 `card.not_in_hand`;不是降魔 MUST 拋 `card.wrong_type`;目標不是場上仲魔 MUST 拋 `target.invalid`;尚未實作效果的降魔 MUST 拋 `effect.unsupported`;效果規定不能使用的目標 MUST 拋該效果的錯誤碼。被拒絕時狀態不變。`legal_commands` SHALL 對每張付得起、已實作的降魔列出每個合法目標各一個 `cast_spell`。

降魔效果造成的氣絕,得點給使用降魔的玩家;讓自己的仲魔氣絕時沒有人得分。

#### Scenario: 使用降魔
- **WHEN** 回合玩家付得起アギ,對場上仲魔使用
- **THEN** 依序產生 `mana_paid`、`spell_cast`、效果事件;アギ在使用者墓地,手牌少一張

#### Scenario: 付不起
- **WHEN** 上魔力場沒有藍寶石時使用アギ
- **THEN** 拋出錯誤碼 `payment.insufficient`,狀態不變

#### Scenario: 目標不在場上
- **WHEN** `target` 是手牌中的卡或不存在的 uid
- **THEN** 拋出錯誤碼 `target.invalid`,狀態不變

#### Scenario: 先攻首回合
- **WHEN** 先攻首回合尚未放置魔源時使用降魔
- **THEN** 拋出錯誤碼 `first_turn.source_first`

#### Scenario: 合法指令列舉
- **WHEN** 回合玩家手牌有付得起的アギ,場上共有 3 隻仲魔
- **THEN** `legal_commands` 含 3 個以該アギ為 `card` 的 `cast_spell`,目標各不相同

## MODIFIED Requirements

### Requirement: 結界
有【結界X】的仲魔 SHALL 使 X 屬性仲魔的攻擊對它無效(不受傷害)。反擊同樣適用:攻擊仲魔有【結界X】、反擊的仲魔是 X 屬性時,反擊無效。效果造成的 X 屬性傷害對它同樣無效。仲魔的魔法由效果系統之後處理。

#### Scenario: 結界擋下攻擊
- **WHEN** 熱屬性仲魔攻擊有【結界熱】的仲魔
- **THEN** 被攻擊仲魔不受傷害,仍依規則反擊

#### Scenario: 結界擋下降魔傷害
- **WHEN** 對有【結界熱】的仲魔使用造成熱屬性傷害的降魔
- **THEN** 該仲魔不受傷害

### Requirement: 尚未支援的卡
在效果系統完成前,使用尚未實作效果的降魔、仲魔的魔法或必殺,以及合體、交涉的指令 MUST 被拒絕,錯誤碼 `effect.unsupported`。已實作的降魔見 card-effects。

#### Scenario: 使用降魔
- **WHEN** 回合玩家對尚未實作效果的降魔送出 `cast_spell`
- **THEN** 拋出錯誤碼 `effect.unsupported`,狀態不變

#### Scenario: 使用魔法
- **WHEN** 回合玩家送出 `use_magic`
- **THEN** 拋出錯誤碼 `effect.unsupported`,狀態不變

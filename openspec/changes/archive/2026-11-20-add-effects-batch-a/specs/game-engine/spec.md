## MODIFIED Requirements

### Requirement: 降魔的使用
回合玩家 SHALL 能在回合進行中以 `cast_spell {card, target?, target_player?, attack_target?, payment?}` 使用手牌中的降魔:支付費用、結算效果,然後把降魔送進自己的墓地。目標依效果的目標範圍:仲魔、魔源或魔裝以 `target`(該卡的 uid)指定;魔力戰士以 `target_player`(0 或 1)指定;沒有目標的降魔(例如抽牌、全體效果)兩者都不帶。卡不在手牌 MUST 拋 `card.not_in_hand`;不是降魔 MUST 拋 `card.wrong_type`;目標不合法(缺少需要的欄位、帶了不需要的欄位、不是範圍內的對象)MUST 拋 `target.invalid`;尚未實作效果的降魔 MUST 拋 `effect.unsupported`;效果規定不能使用的目標 MUST 拋該效果的錯誤碼。被拒絕時狀態不變。`legal_commands` SHALL 對每張付得起、已實作的降魔列出每個合法目標各一個 `cast_spell`(沒有目標的降魔列一個)。

降魔效果造成的氣絕,得點給使用降魔的玩家;讓自己的仲魔氣絕時沒有人得分;效果文寫明不給得點時沒有人得分。發動攻擊的降魔先進墓地再進入戰鬥,戰鬥結束後回合結束。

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

#### Scenario: 沒有目標的降魔
- **WHEN** 回合玩家使用タカジョー・ゼット並帶了 `target`
- **THEN** 拋出錯誤碼 `target.invalid`,狀態不變;不帶 `target` 時正常結算

#### Scenario: 目標是魔源
- **WHEN** 以裁きの勾玉的 `target` 指定場上的仲魔
- **THEN** 拋出錯誤碼 `target.invalid`,狀態不變

#### Scenario: 發動攻擊後回合結束
- **WHEN** 回合玩家使用ローアタック且雙方仲魔都沒有氣絕
- **THEN** 戰鬥開始時ローアタック已在使用者的墓地;事件依序為 `spell_cast`、`attack_declared`、傷害、反擊,然後回合結束並開始對手的回合

### Requirement: 仲魔的魔法
回合玩家 SHALL 能在回合進行中以 `use_magic {demon, target?, target_player?, payment?}` 使用自己交戰區或備戰區一隻仲魔的【魔法】:該仲魔必須是直立狀態;支付卡上的魔法費用、將該仲魔橫置,然後結算魔法。魔法的屬性是該仲魔的屬性。目標欄位的用法與降魔相同。`demon` 不是自己場上的仲魔 MUST 拋 `target.invalid`;該仲魔沒有魔法 MUST 拋 `magic.none`;不是直立 MUST 拋 `magic.not_ready`;魔法尚未實作 MUST 拋 `effect.unsupported`;目標不合法 MUST 拋 `target.invalid`;效果規定不能使用的目標 MUST 拋該效果的錯誤碼。被拒絕時狀態不變。`legal_commands` SHALL 對每隻直立、魔法已實作且付得起的自己的仲魔,列出每個合法目標各一個 `use_magic`(沒有目標的魔法列一個)。

魔法造成的氣絕,得點給使用魔法的玩家;讓自己的仲魔氣絕時沒有人得分。

#### Scenario: 使用魔法
- **WHEN** 回合玩家以備戰區直立的クール對場上仲魔使用魔法
- **THEN** 依序產生 `mana_paid`、`magic_used`、效果事件;クール變成橫置

#### Scenario: 橫置的仲魔不能使用
- **WHEN** 對已經橫置或沉睡的仲魔送出 `use_magic`
- **THEN** 拋出錯誤碼 `magic.not_ready`,狀態不變

#### Scenario: 沒有魔法
- **WHEN** 對香草仲魔送出 `use_magic`
- **THEN** 拋出錯誤碼 `magic.none`,狀態不變

#### Scenario: 對手的仲魔
- **WHEN** `demon` 是對手場上的仲魔
- **THEN** 拋出錯誤碼 `target.invalid`,狀態不變

#### Scenario: 指定魔力戰士
- **WHEN** 以ルシファー的魔法帶 `target_player: 1`
- **THEN** 結算對玩家 1 的效果;改帶 `target`(仲魔 uid)時拋出錯誤碼 `target.invalid`,狀態不變

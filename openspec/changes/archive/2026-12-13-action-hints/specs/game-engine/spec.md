## ADDED Requirements

### Requirement: 不能做的動作的原因
`blocked_actions(game)` SHALL 列出回合玩家現在不能做的動作與原因,每筆是 `{action, card 或 demon, equip?, code, reason, params}`,代碼沿用非法指令的錯誤碼。某張手牌或某隻自己的仲魔在 `legal_commands` 中已經有同一種動作時 MUST NOT 列出該動作。手牌列出它的種類對應的動作(魔源放置、仲魔召喚、魔裝裝備、降魔使用、封魔放置;場上有同名仲魔時另列調和);場上的仲魔列出它的魔法、魔裝給的橫置效果,交戰區的仲魔另列攻擊。付不起費用時 MUST 以 `payment.insufficient` 為原因,優先於其他原因。有等待中的選擇或對局結束時為空。計算 MUST NOT 改動對局。

#### Scenario: 魔源不足
- **WHEN** 上魔力場沒有魔源,手牌有要費用的仲魔
- **THEN** 該卡有一筆 `summon`,原因是 `payment.insufficient`

#### Scenario: 場上已滿
- **WHEN** 付得起費用,但自己場上已有 3 隻仲魔
- **THEN** 該卡的 `summon` 原因是 `summon.field_full`

#### Scenario: 已放過魔源
- **WHEN** 本回合放過魔源,手牌還有魔源
- **THEN** 該卡的 `place_source` 原因是 `source.already_placed`

#### Scenario: 先攻首回合
- **WHEN** 先攻首回合還沒放置魔源
- **THEN** 魔源以外的手牌原因都是 `first_turn.source_first`

### Requirement: 攻擊的預測
`forecast_attacks(game)` SHALL 為 `legal_commands` 的每個攻擊指令回傳一筆預測:造成的傷害與反擊的傷害(最小與最大)、擋下攻擊或反擊的結界、會不會反擊、雙方仲魔會不會氣絕、雙方得到的點數(最小與最大)、會不會因此獲勝或落敗。不一定發生的事 MUST 以 `maybe` 表示,一定發生為 `yes`,不會發生為 `no`。會擲骰時 MUST 涵蓋所有點數。預測 MUST 只用公開資訊:當作雙方都不翻開封魔,且結果 MUST NOT 因對手蓋著的是哪張卡而不同;對手有蓋著的卡時以 `seal` 標示。必殺要由玩家決定次數時以不使用計算,並以 `choice` 標示。計算 MUST NOT 改動對局與亂數。

#### Scenario: 被結界擋下而且會落敗
- **WHEN** 自己的熱屬性仲魔攻擊有熱結界的仲魔,反擊會使牠氣絕,而且對手會因此達到 20 點
- **THEN** 造成的傷害是 0、結界為 `heat`,自己的仲魔氣絕為 `yes`,落敗為 `yes`

#### Scenario: 會擲骰的必殺
- **WHEN** 攻擊方的必殺是擲骰 1、3、5 時攻擊力 +20
- **THEN** 造成的傷害的最小值與最大值相差 20

#### Scenario: 直接攻擊
- **WHEN** 對手場上沒有仲魔
- **THEN** 預測得到攻擊方仲魔的得點,沒有反擊

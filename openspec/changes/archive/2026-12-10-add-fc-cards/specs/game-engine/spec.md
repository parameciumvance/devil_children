## ADDED Requirements

### Requirement: 魔法產生的魔力
以效果得到的魔力(見 card-effects)SHALL 記在該玩家的魔力池(紅、藍各自的點數),事件 `mana_gained {player, color, by, red, blue}`。付費時 MUST 先用魔力池抵:紅抵紅、藍抵藍,多出來的抵白;剩下的費用才由魔源支付(自動挑選與 `payment` 的檢查都以抵完的費用為準)。魔力池 MUST 在下列時機歸零並產生 `mana_pool_cleared {player, red, blue, reason}`(本來就是空的時候不產生):

- 支付了不是 0 的費用之後(`reason: "cost"`;用不完的作廢)。
- 蓋封魔之後(`reason: "cost"`)。魔力池 MUST NOT 用來代替蓋封魔要送進墓地的魔源。
- 回合結束時(`reason: "turn_end"`)。

沒有費用的行動(費用 0 的降魔、費用 0 的魔法、換位、攻擊)MUST NOT 讓魔力池消失。

#### Scenario: 用魔力付費
- **WHEN** 魔力池有藍 1、上魔力場沒有魔源,使用費用藍 1 的降魔
- **THEN** 可以使用,沒有 `mana_paid`,產生 `mana_pool_cleared`,魔力池歸零

#### Scenario: 顏色不對
- **WHEN** 魔力池只有紅 1,使用費用藍 1 的降魔
- **THEN** 拋出 `payment.insufficient`,魔力池不變

#### Scenario: 用不完的作廢
- **WHEN** 魔力池有藍 2,使用費用藍 1 的降魔
- **THEN** 魔力池歸零,剩下的 1 點不能留給下一次付費

#### Scenario: 沒有費用的行動
- **WHEN** 魔力池有藍 1,使用費用 0 的降魔或另一隻仲魔的費用 0 的魔法
- **THEN** 魔力池不變

#### Scenario: 不能蓋封魔
- **WHEN** 魔力池有藍 1、魔力場沒有魔源,送出 `set_seal`
- **THEN** 拋出 `seal.sacrifice`;有魔源可以送時蓋得成,之後魔力池歸零

#### Scenario: 多指定了魔源
- **WHEN** 魔力池已經夠付,`payment` 又指定了魔源
- **THEN** 拋出 `payment.excess`

### Requirement: 回合開始時的選擇
回合開始時的效果需要控制者決定時,引擎 SHALL 產生等待中的選擇(由回合玩家回答),回答並結算完之後才進行下一隻仲魔的效果與抽牌。

#### Scenario: 選擇之後才抽牌
- **WHEN** 回合開始時的效果產生等待中的選擇
- **THEN** 這時還沒有 `card_drawn`;回答之後依序產生效果的事件與 `card_drawn`

### Requirement: 魔裝給的橫置效果
`use_magic` MAY 帶 `equip`(裝在 `demon` 身上的魔裝的 uid),使用那張魔裝給的「把裝著它的仲魔橫置來使用」的效果(見 card-effects):沒有費用;`demon` 必須是自己場上直立的仲魔,使用後橫置;流程與仲魔的魔法相同(`magic_used` 多帶 `equip`,對手可以在 `magic` 的時機翻開封魔)。`equip` 不在該仲魔身上或那張魔裝沒有這種效果 MUST 拋 `magic.none`;仲魔不是直立 MUST 拋 `magic.not_ready`。魔裝在回應中離開該仲魔時,效果 MUST 不結算(`effect_fizzled`)。`legal_commands` SHALL 對每隻直立、裝著這種魔裝的自己的仲魔,列出每個合法目標各一個帶 `equip` 的 `use_magic`。

#### Scenario: 與自己的魔法擇一
- **WHEN** 有魔法的仲魔以裝著的魔裝的效果橫置之後,再對牠送出不帶 `equip` 的 `use_magic`
- **THEN** 拋出 `magic.not_ready`

#### Scenario: 裝在對手的仲魔上
- **WHEN** 這種魔裝裝在對手的仲魔上,自己送出 `use_magic`
- **THEN** 拋出 `target.invalid`;到對手的回合,對手的合法指令裡有它

### Requirement: 攻擊方在回應中不能攻擊
攻擊宣告之後的回應讓攻擊仲魔變成橫置或沉睡(仍在場上)時,攻擊 MUST 不進行:攻擊方的必殺不生效也不詢問、不造成傷害、直接攻擊不得點,產生 `attack_stopped {player, demon, status}`。被攻擊的仲魔是正位時 MUST 照樣得到反擊前的回應時機並反擊;之後戰鬥結束、回合結束。

#### Scenario: 攻擊方被弄成沉睡
- **WHEN** 攻擊宣告後,被攻擊的一方以封魔讓攻擊仲魔沉睡
- **THEN** 被攻擊的仲魔沒有受到傷害;它是正位時對攻擊仲魔反擊

#### Scenario: 直接攻擊
- **WHEN** 對手場上沒有仲魔,攻擊宣告後攻擊仲魔被弄成沉睡
- **THEN** 攻擊方沒有得點,回合結束

## MODIFIED Requirements

### Requirement: 必殺
有【必殺】的仲魔在戰鬥中要造成傷害之前(攻擊方:封魔的回應之後;反擊方:確定要反擊時),必殺的條件成立的話 SHALL 自動生效,引擎 MUST NOT 詢問控制者(沒有「不使用」的選擇)。生效時產生 `finisher_used {player, demon}`;必殺沒有費用,效果到這場戰鬥結束為止。必殺的條件與效果見 card-effects;條件不成立時不生效,也沒有 `finisher_used`。

例外:效果文讓控制者決定使用次數的必殺(見 card-effects「オニ的必殺」)SHALL 在生效前以等待中的選擇(`kind: "count"`,`reason: "finisher_counters"`,`min` 為 0)問控制者;回答 0 是不使用,沒有 `finisher_used`。必殺讓使用它的仲魔自己離場時,這場戰鬥 MUST 不再進行(沒有傷害、得點與反擊)。

#### Scenario: 自動生效
- **WHEN** 有必殺的仲魔攻擊,且必殺的條件成立
- **THEN** 不產生等待中的選擇,`attack_declared` 之後直接產生 `finisher_used` 並以必殺後的數值結算

#### Scenario: 條件不成立
- **WHEN** 必殺的條件不成立(例如對手不是指定的屬性)
- **THEN** 戰鬥以原本的攻擊力結算,沒有 `finisher_used`

#### Scenario: 反擊方的必殺
- **WHEN** 被攻擊的仲魔沒有氣絕、是正位,且有反擊時可用的必殺
- **THEN** `counterattack` 之後產生被攻擊方的 `finisher_used`,再結算反擊

#### Scenario: 要決定次數的必殺
- **WHEN** 有這種必殺的仲魔攻擊
- **THEN** 封魔的回應之後產生 `count` 的等待中的選擇,由攻擊方回答;回答之後才結算傷害

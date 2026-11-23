# game-engine Specification

## Purpose
遊戲規則的唯一執行者:開局、回合流程、魔源與付費、召喚 / 調和 / 魔裝 / 封魔 / 降魔 / 換位、戰鬥與得點勝負。API、介面與 NPC 只透過指令與事件和引擎互動。

## Requirements

### Requirement: 指令介面
引擎 SHALL 以 `submit(game, command)` 執行指令並回傳該指令產生的事件清單。指令是帶 `type` 與 `player`(0 / 1)的 dict。非法指令 MUST 拋出 `IllegalCommand`,帶有穩定的錯誤碼(`code`),且遊戲狀態 MUST 與送出前完全相同。`awaited_player(game)` SHALL 回傳目前等待輸入的玩家:有等待中的選擇時是被問的玩家,否則是回合玩家;對局結束時為 None。等待中的選擇見「中途的選擇」。

#### Scenario: 非法指令不改變狀態
- **WHEN** 非回合玩家送出任何行動指令
- **THEN** 拋出錯誤碼 `turn.not_yours`,狀態不變

### Requirement: 開局
`new_game` SHALL 洗勻雙方牌組、各抽 7 張為手牌,並以亂數(猜拳)或指定的方式決定先攻。牌組 MUST 合乎構築規則(40 張以上、魔源以外同名 ≤ 4)。

#### Scenario: 開局手牌
- **WHEN** 以兩副 40 張預組開局
- **THEN** 雙方手牌各 7 張、牌堆各 33 張,分數各 0

### Requirement: 回合開始
回合開始 SHALL 自動依序執行:回合玩家下魔力場的魔源全部回到上魔力場;回合玩家場上橫置的仲魔轉回正位;回合玩家場上沉睡的仲魔轉為橫置;結算回合玩家場上仲魔的「回合開始時」效果(見 card-effects);從牌堆抽 1 張。魔裝的持續效果可以阻止轉回正位(見 card-effects)。先攻方的第 1 回合不抽牌。要抽牌時牌堆沒有牌,該玩家 MUST 立即判負。

#### Scenario: 沉睡的回復分兩個回合
- **WHEN** 一隻沉睡的仲魔的控制者開始回合
- **THEN** 它轉為橫置(仍不能攻擊);到控制者的下一個回合開始時才轉回正位

#### Scenario: 抽不到牌判負
- **WHEN** 回合玩家在回合開始要抽牌時牌堆為空
- **THEN** 對局結束,對手勝利,原因為 `deck_out`

### Requirement: 先攻首回合
先攻方第 1 回合的第一個行動 MUST 是放置魔源;此時手牌沒有魔源,回合 MUST 自動結束並換對手。

#### Scenario: 先攻首回合沒有魔源
- **WHEN** 先攻方第 1 回合開始時手牌沒有魔源
- **THEN** 回合自動結束,換後攻方開始回合

#### Scenario: 先攻首回合先做其他行動
- **WHEN** 先攻方第 1 回合手牌有魔源,但第一個指令是召喚仲魔
- **THEN** 拋出錯誤碼 `first_turn.source_first`

### Requirement: 魔源與付費
回合玩家每回合 MAY 從手牌放置 1 張魔源到上魔力場(`place_source`)。付費時 SHALL 把魔源從上魔力場移到下魔力場:紅寶石付紅或白、藍寶石付藍或白;金幣從上魔力場直接送進墓地,付最多 3 點白。指令可附 `payment`(要動用的魔源),省略時引擎自動挑選(優先用寶石、不用金幣)。指定的魔源 MUST 足以支付,且每一張都必要(拿掉任一張就付不起);一次付費用不完的魔力作廢,不能留給下一次付費。

#### Scenario: 每回合只能放一張魔源
- **WHEN** 回合玩家這回合已放置過魔源,又送出 `place_source`
- **THEN** 拋出錯誤碼 `source.already_placed`

#### Scenario: 金幣付白色費用
- **WHEN** 召喚費用為 白 2 + 紅 1 的仲魔,`payment` 指定 1 張紅寶石與 1 張金幣
- **THEN** 紅寶石移到下魔力場、金幣送進墓地,多出的 1 點白作廢

#### Scenario: 多付的魔源
- **WHEN** 召喚費用為 白 1 + 紅 1 的仲魔,`payment` 指定 3 張紅寶石
- **THEN** 拋出錯誤碼 `payment.excess`

### Requirement: 召喚與換位
回合玩家 SHALL 能支付召喚費用,把手牌的仲魔召喚到自己的交戰區(限 1 隻)或備戰區(限 2 隻);自己場上已有 3 隻仲魔時不能召喚。回合進行中 MAY 不限次數地交換交戰區與備戰區的仲魔(交戰區或備戰區為空時則移動);特殊狀態的仲魔也能換位。剛召喚的仲魔當回合即可攻擊。

#### Scenario: 場上已有 3 隻
- **WHEN** 自己的交戰區與備戰區共有 3 隻仲魔,再召喚
- **THEN** 拋出錯誤碼 `summon.field_full`

### Requirement: 調和
回合玩家 SHALL 能把手牌的仲魔疊到自己場上同名(`name_ja` 相同)的仲魔上,費用為該仲魔的召喚費用加上白 1。一隻仲魔最多疊 3 張。調和後的攻擊力、HP、得點為疊在一起的各張合計;累積的傷害、狀態與魔裝保留。

#### Scenario: 兩張調和
- **WHEN** 場上的ミズチ(20 / 20 / 2)調和 1 張ミズチ
- **THEN** 支付白 2 + 紅 1,該仲魔成為攻擊力 40、HP 40、得點 4

#### Scenario: 超過 3 張
- **WHEN** 對已疊 3 張的仲魔再調和
- **THEN** 拋出錯誤碼 `harmonize.full`

### Requirement: 魔裝
回合玩家 SHALL 能支付費用,把手牌的魔裝裝備到場上任一隻仲魔(含對手的)。魔裝的攻擊力 / HP 加減計入該仲魔的數值(攻擊力最低為 0)。仲魔離場時,其魔裝送進魔裝所有者的墓地。

#### Scenario: 裝備加數值
- **WHEN** 對ミズチ(20 / 20)裝備ハイドアーマー(+10 / +30)
- **THEN** 該仲魔的攻擊力為 30、HP 為 50

### Requirement: 封魔的放置
回合玩家 SHALL 能把手牌的封魔蓋著放到自己的封魔區,同時從自己的上或下魔力場選 1 張魔源送進墓地。封魔區已有封魔時,舊的送進墓地。封魔的內容對對手不公開。

#### Scenario: 放置封魔
- **WHEN** 回合玩家放置封魔並指定下魔力場的 1 張魔源
- **THEN** 封魔蓋著放在封魔區,該魔源送進墓地

### Requirement: 戰鬥
回合玩家 SHALL 能以正位(非橫置、非沉睡)的交戰區仲魔攻擊,每回合一次;攻擊後戰鬥結算完畢即進入回合結束。回合玩家也 MAY 不攻擊直接結束回合。結算:

1. 對手交戰區有仲魔時,攻擊它;交戰區沒有、但備戰區有時,攻擊方選一隻備戰區仲魔攻擊;對手場上都沒有仲魔時,攻擊方得到攻擊仲魔的得點,戰鬥結束。
2. 攻擊仲魔的攻擊力造成同量的傷害;被攻擊仲魔累積的傷害大於或等於 HP 時氣絕,攻擊方得到它的得點,戰鬥結束(不反擊)。
3. 被攻擊仲魔沒有氣絕且是正位時反擊:以它的攻擊力對攻擊仲魔造成傷害;攻擊仲魔氣絕時,對手得到攻擊仲魔的得點。被攻擊仲魔是橫置或沉睡時不反擊。

傷害以傷害標示累積,跨回合保留。

攻擊宣告之後、造成傷害之前,雙方 SHALL 依序(被攻擊方先)得到翻開封魔的機會(見「封魔的翻開」)。攻擊仲魔或原本的攻擊對象在這段期間離場時,這場戰鬥 MUST 不造成傷害也不給得點(事件 `battle_cancelled`),回合照樣結束。有【必殺】的仲魔在要造成傷害之前必殺自動生效(見「必殺」)。魔裝的持續效果可以禁止攻擊(錯誤碼 `attack.forbidden`,見 card-effects)。

#### Scenario: 攻擊打倒對手
- **WHEN** 攻擊力 40 的仲魔攻擊 HP 30、無傷害的仲魔
- **THEN** 被攻擊仲魔氣絕送進墓地,攻擊方得到它的得點,不發生反擊

#### Scenario: 剛好等於 HP
- **WHEN** 攻擊力 20 的仲魔攻擊 HP 30、已有 10 點傷害的仲魔
- **THEN** 被攻擊仲魔氣絕

#### Scenario: 反擊
- **WHEN** 攻擊力 10、HP 20 的仲魔攻擊攻擊力 30、HP 30 的正位仲魔
- **THEN** 被攻擊仲魔累積 10 點傷害並反擊,攻擊仲魔氣絕,對手得到攻擊仲魔的得點

#### Scenario: 對手場上沒有仲魔
- **WHEN** 對手交戰區與備戰區都沒有仲魔時攻擊
- **THEN** 攻擊方得到攻擊仲魔的得點

#### Scenario: 交戰區空著時攻擊備戰區
- **WHEN** 對手交戰區沒有仲魔、備戰區有 2 隻,攻擊方指定其中一隻
- **THEN** 依步驟 2、3 與該仲魔結算;未指定或指定不在備戰區的目標時拋出錯誤碼 `attack.target`

#### Scenario: 橫置的仲魔不能攻擊
- **WHEN** 交戰區的仲魔是橫置或沉睡時宣告攻擊
- **THEN** 拋出錯誤碼 `attack.not_ready`

#### Scenario: 攻擊仲魔在回應中離場
- **WHEN** 攻擊宣告後,被攻擊方翻開氷の勾玉打倒攻擊仲魔
- **THEN** 產生 `battle_cancelled`,被攻擊的仲魔沒有受到傷害,回合結束

### Requirement: 結界
有【結界X】的仲魔 SHALL 使 X 屬性仲魔的攻擊對它無效(不受傷害)。反擊同樣適用:攻擊仲魔有【結界X】、反擊的仲魔是 X 屬性時,反擊無效。效果造成的 X 屬性傷害對它同樣無效。X 屬性仲魔的魔法以它為目標時,整個魔法對它無效(不論是傷害、回復或改變狀態);費用照付、使用的仲魔照樣橫置。

#### Scenario: 結界擋下攻擊
- **WHEN** 熱屬性仲魔攻擊有【結界熱】的仲魔
- **THEN** 被攻擊仲魔不受傷害,仍依規則反擊

#### Scenario: 結界擋下降魔傷害
- **WHEN** 對有【結界熱】的仲魔使用造成熱屬性傷害的降魔
- **THEN** 該仲魔不受傷害

#### Scenario: 結界擋下同屬性的魔法
- **WHEN** 水屬性仲魔以取下傷害標示的魔法指定有【結界水】且受過傷害的仲魔
- **THEN** 該仲魔的傷害不變,產生 `magic_nullified` 事件;使用魔法的仲魔變成橫置,費用已支付

### Requirement: 得點與勝負
任一玩家的得點達到 20 以上時,對局 MUST 立即結束,該玩家勝利。氣絕的仲魔(連同疊在下面的卡與其魔裝)送進各自所有者的墓地。

#### Scenario: 達到 20 分
- **WHEN** 攻擊方得點因得分達到 20 以上
- **THEN** 對局結束,攻擊方勝利,之後的任何指令拋出錯誤碼 `game.over`

### Requirement: 尚未支援的卡
使用沒有登記效果的降魔或仲魔的魔法 MUST 被拒絕,錯誤碼 `effect.unsupported`。降魔殿 FD-001–163 的效果全部已登記(見 card-effects);這個錯誤碼保留給之後收錄、效果還沒實作的卡。合體與交涉以降魔使用,沒有專用的指令。

#### Scenario: 使用降魔
- **WHEN** 回合玩家對沒有登記效果的降魔送出 `cast_spell`
- **THEN** 拋出錯誤碼 `effect.unsupported`,狀態不變

#### Scenario: 使用魔法
- **WHEN** 回合玩家對沒有登記魔法效果的仲魔送出 `use_magic`
- **THEN** 拋出錯誤碼 `effect.unsupported`,狀態不變

#### Scenario: 沒有合體指令
- **WHEN** 回合玩家送出 `type` 為 `fusion` 或 `negotiate` 的指令
- **THEN** 拋出錯誤碼 `command.unknown`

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

### Requirement: 中途的選擇
結算中需要玩家決定時,引擎 SHALL 停下來並把問題放在 `state.pending`(`{kind, player, ...}`),由被問的玩家以 `choose` 指令回答後繼續結算。`kind` 與回答的欄位:

| kind | pending 的內容 | 回答 |
|---|---|---|
| `cards` | `candidates`(uid)、`min`、`max`、`zone`(`hand` / `trash` / `field`) | `cards`:不重複的 uid 清單,張數在 min–max 之間 |
| `count` | `min`、`max` | `count`:整數 |
| `demon` | `candidates` | `target`:其中一個 uid |
| `zone` | `options` | `zone` |
| `seal` | `seal`(封魔的 uid)、`trigger`、`selections` | `use: false`(可加 `skip_turn: true`)或 `use: true` 加上 `selections` 其中一組目標欄位 |

有等待中的選擇時,被問的玩家以外的人送出指令 MUST 拋 `turn.not_yours`;被問的玩家送出 `choose` 以外的指令 MUST 拋 `pending.required`;回答不在選項內 MUST 拋 `choice.invalid`;沒有等待中的選擇時送出 `choose` MUST 拋 `pending.none`。被拒絕時狀態不變。`legal_commands` 在等待選擇時 SHALL 只列 `choose` 指令;`cards` 的組合超過 60 種時只列前 60 種。

#### Scenario: 回答數量
- **WHEN** 要 未来擲出 3、目標有 4 個傷害標示,使用者回答 `count: 2`
- **THEN** 取下 2 個傷害標示,要 未来進墓地,`pending` 清空

#### Scenario: 不是被問的玩家
- **WHEN** マリンカリン指定玩家 1 後,玩家 0 送出 `choose`
- **THEN** 拋出錯誤碼 `turn.not_yours`,狀態不變

#### Scenario: 還沒回答就做別的事
- **WHEN** 有等待中的選擇時,被問的玩家送出 `end_turn`
- **THEN** 拋出錯誤碼 `pending.required`,狀態不變

#### Scenario: 選項之外
- **WHEN** `count` 的回答超過 `max`
- **THEN** 拋出錯誤碼 `choice.invalid`,狀態不變

### Requirement: 擲骰
效果要擲骰時,引擎 SHALL 以對局的亂數產生 1–6 的點數,並產生 `dice_rolled {player, value, by}`(`by` 是造成擲骰的卡或仲魔)。擲骰失敗時,使用本身仍然成立:費用照付、降魔進墓地、使用魔法的仲魔橫置。需要目標的擲骰效果,目標 MUST 在擲骰前就合法。

#### Scenario: 失敗
- **WHEN** ザン(1、2、3 成功)擲出 4
- **THEN** 目標沒有受到傷害,ザン在使用者的墓地,費用已支付

### Requirement: 封魔的翻開
蓋著的封魔 SHALL 能在下列時機由它的控制者翻開:對手回合進行中的每個行動宣告之後、結算之前(放置魔源、召喚、調和、使用魔裝、使用降魔、使用魔法、交換位置、放置封魔、宣告結束回合),以及任何一方的攻擊宣告之後(雙方都可以,先問被攻擊方)。引擎只在該封魔於這個時機有合法用法時才詢問(`pending.kind` 為 `seal`)。回答 `use: false` 時繼續結算;加上 `skip_turn: true` 時,這個回合進行中的時機不再詢問(戰鬥仍然詢問)。翻開時產生 `seal_flipped {player, card, trigger, ...目標}`,封魔進所有者的墓地並結算效果。封魔效果造成的氣絕,得點給翻開的一方。

回應結束後,原本的行動 SHALL 繼續結算;它的效果已經不能作用時(對象離場等)MUST 不結算並產生 `effect_fizzled {source}`,費用不退。

#### Scenario: 不適用就不問
- **WHEN** 對手蓋著ディープホール,回合玩家召喚仲魔
- **THEN** 沒有等待中的選擇

#### Scenario: 本回合不再詢問
- **WHEN** 被問的玩家回答 `use: false, skip_turn: true`,之後回合玩家再做其他行動並宣告攻擊
- **THEN** 回合進行中的行動不再詢問;攻擊宣告後仍然詢問

#### Scenario: 效果失去對象
- **WHEN** 回合玩家對自己的仲魔使用タルカジャ,對手翻開氷の勾玉打倒那隻仲魔
- **THEN** タルカジャ不結算並產生 `effect_fizzled`,タルカジャ進墓地

### Requirement: 必殺
有【必殺】的仲魔在戰鬥中要造成傷害之前(攻擊方:封魔的回應之後;反擊方:確定要反擊時),必殺的條件成立的話 SHALL 自動生效,引擎 MUST NOT 詢問控制者(沒有「不使用」的選擇)。生效時產生 `finisher_used {player, demon}`;必殺沒有費用,效果到這場戰鬥結束為止。必殺的條件與效果見 card-effects;條件不成立時不生效,也沒有 `finisher_used`。

#### Scenario: 自動生效
- **WHEN** 有必殺的仲魔攻擊,且必殺的條件成立
- **THEN** 不產生等待中的選擇,`attack_declared` 之後直接產生 `finisher_used` 並以必殺後的數值結算

#### Scenario: 條件不成立
- **WHEN** 必殺的條件不成立(例如對手不是指定的屬性)
- **THEN** 戰鬥以原本的攻擊力結算,沒有 `finisher_used`

#### Scenario: 反擊方的必殺
- **WHEN** 被攻擊的仲魔沒有氣絕、是正位,且有反擊時可用的必殺
- **THEN** `counterattack` 之後產生被攻擊方的 `finisher_used`,再結算反擊

### Requirement: 回合結束時效果消失
回合結束時,本回合由降魔、魔法、封魔造成的加減值與全場效果 SHALL 消失(有東西消失時產生 `effects_expired`)。因此累積傷害大於或等於 HP 的仲魔 MUST 氣絕,且沒有人得點。

#### Scenario: HP 復原而氣絕
- **WHEN** HP 20、傷害 30 的仲魔靠ガードカプセル(HP +40)留在場上,回合結束
- **THEN** 依序產生 `turn_ended`、`effects_expired`、`demon_fainted`,沒有 `score_gained`

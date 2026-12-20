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

起手 7 張沒有魔源的玩家 SHALL 可以把手牌洗回牌堆、重抽 7 張,每人只能一次(先攻方先決定):引擎以 `pending`(`kind: option`、`options: ["redraw", "keep"]`、`reason: "mulligan"`)詢問,重抽時產生 `mulligan {player}`;全部回答完才開始先攻方的第 1 回合。起手有魔源的玩家不詢問。

#### Scenario: 開局手牌
- **WHEN** 以兩副 40 張預組開局
- **THEN** 雙方手牌各 7 張、牌堆各 33 張,分數各 0

#### Scenario: 起手沒有魔源
- **WHEN** 先攻方起手 7 張沒有魔源
- **THEN** 第 1 回合還沒開始,等待先攻方回答 `redraw` 或 `keep`;回答 `redraw` 後手牌是重抽的 7 張、牌堆 33 張,不會再被問第二次

#### Scenario: 保留
- **WHEN** 回答 `keep`
- **THEN** 手牌不變,對局照常開始

### Requirement: 回合開始
回合開始 SHALL 自動依序執行:回合玩家下魔力場的魔源全部回到上魔力場;回合玩家場上橫置的仲魔轉回正位;回合玩家場上沉睡的仲魔轉為橫置;結算回合玩家場上仲魔的「回合開始時」效果(見 card-effects);從牌堆抽 1 張;再依場上仲魔的效果多抽(見 card-effects「回合開始多抽」)。魔裝的持續效果可以阻止轉回正位(見 card-effects)。先攻方的第 1 回合不抽牌。要抽第 1 張時牌堆沒有牌,該玩家 MUST 立即判負;多抽的部分牌堆不夠時抽到空為止,不判負。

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
回合玩家每回合 MAY 從手牌放置 1 張魔源到上魔力場(`place_source`);效果 MAY 讓這回合多放マグネタイト或魔石(見 card-effects「金のリンゴパイ」),放這兩種時先用掉多出來的次數。付費時 SHALL 依魔源的種類支付並移動:

| 魔源 | 能付 | 付完 |
|---|---|---|
| 紅寶石(マグネタイト) | 紅 1 或白 1 | 下魔力場 |
| 藍寶石(魔石) | 藍 1 或白 1 | 下魔力場 |
| 金幣(マッカ) | 白 3 | 墓地 |
| 天然石 | 白 2 | 所有者的手牌 |
| 紅水晶 | 紅 1(也可以付白)與白 1 | 墓地 |
| 蒼水晶 | 藍 1(也可以付白)與白 1 | 墓地 |

指令可附 `payment`(要動用的魔源),省略時引擎自動挑選(送進墓地的張數最少;相同時回手牌的張數最少)。指定的魔源 MUST 足以支付,且每一張都必要(拿掉任一張就付不起);一次付費用不完的魔力作廢,不能留給下一次付費。自動挑選的結果 MUST 同樣符合這兩項:寶石夠付時不用金幣;寶石不夠付白色費用時,只用最少張數的金幣,寶石只補金幣付不完的部分。

#### Scenario: 每回合只能放一張魔源
- **WHEN** 回合玩家這回合已放置過魔源,又送出 `place_source`
- **THEN** 拋出錯誤碼 `source.already_placed`

#### Scenario: 金幣付白色費用
- **WHEN** 召喚費用為 白 2 + 紅 1 的仲魔,`payment` 指定 1 張紅寶石與 1 張金幣
- **THEN** 紅寶石移到下魔力場、金幣送進墓地,多出的 1 點白作廢

#### Scenario: 多付的魔源
- **WHEN** 召喚費用為 白 1 + 紅 1 的仲魔,`payment` 指定 3 張紅寶石
- **THEN** 拋出錯誤碼 `payment.excess`

#### Scenario: 自動挑選用到金幣時不多付寶石
- **WHEN** 上魔力場有紅寶石 2、藍寶石 1、金幣 1,省略 `payment` 召喚費用為 紅 2 + 白 2 的仲魔
- **THEN** 支付紅寶石 2 與金幣 1,藍寶石留在上魔力場

#### Scenario: 寶石夠付時不用金幣
- **WHEN** 上魔力場有紅寶石 2、藍寶石 2、金幣 1,省略 `payment` 支付 紅 2 + 白 2
- **THEN** 支付紅寶石 2 與藍寶石 2,金幣留在上魔力場

#### Scenario: 自動挑選的結果都通過指定時的檢查
- **WHEN** 任一種付得起的魔源配置與費用(含魔力池),省略 `payment` 付費
- **THEN** 引擎挑選的魔源以 `payment` 指定時同樣被接受(不會是 `payment.insufficient` 或 `payment.excess`)

#### Scenario: 水晶付有色費用
- **WHEN** 上魔力場只有紅水晶 1,召喚費用為 紅 1 + 白 1 的仲魔
- **THEN** 紅水晶進墓地,仲魔出場

#### Scenario: 水晶的顏色不對
- **WHEN** 上魔力場只有紅水晶 1,使用費用藍 1 的降魔
- **THEN** 拋出 `payment.insufficient`,狀態不變

#### Scenario: 用天然石付費
- **WHEN** 上魔力場有天然石 1、金幣 1,省略 `payment` 支付白 2
- **THEN** 天然石回到手牌,金幣留在上魔力場

#### Scenario: 寶石夠付時不用天然石
- **WHEN** 上魔力場有紅寶石 2、天然石 1,省略 `payment` 支付白 2
- **THEN** 支付紅寶石 2,天然石留在上魔力場

### Requirement: 召喚與換位
回合玩家 SHALL 能支付召喚費用,把手牌的仲魔召喚到自己的交戰區(限 1 隻)或備戰區(限 2 隻);自己場上已有 3 隻仲魔時不能召喚。回合進行中 MAY 不限次數地交換交戰區與備戰區的仲魔(交戰區或備戰區為空時則移動);特殊狀態的仲魔也能換位。剛召喚的仲魔當回合即可攻擊。

召喚 SHALL 依「付費 → 卡離開手牌(`card_played {player, card, action: "summon", zone}`)→ 封魔的回應時機 → 出場(`demon_summoned`)」的順序結算:回應期間那張仲魔還不在場上,不能被任何效果指定。換位不是可以回應的行動。

#### Scenario: 場上已有 3 隻
- **WHEN** 自己的交戰區與備戰區共有 3 隻仲魔,再召喚
- **THEN** 拋出錯誤碼 `summon.field_full`

#### Scenario: 回應時還沒出場
- **WHEN** 回合玩家召喚仲魔,對手蓋著氷の勾玉、場上另有一隻仲魔
- **THEN** 氷の勾玉能選的對象只有原本就在場上的那隻;對手不翻開時仲魔才出場

### Requirement: 調和
回合玩家 SHALL 能把手牌的仲魔疊到自己場上同名(`name_ja` 相同)的仲魔上,費用為手牌那張(後出的那張)的召喚費用加上白 1。一隻仲魔最多疊 3 張。同名但內容不同的卡(不同版本)也可以調和。後出的卡 MUST 疊在最上面;調和後的攻擊力、HP、得點為疊在一起的各張合計,屬性、種族、召喚費用(合體的費用計算)與特殊能力(魔法、必殺、結界、卡面的其他效果)MUST 只看最上面那張(官方 FAQ,2003)。累積的傷害、狀態與魔裝保留;屬性因調和改變時已裝備的魔裝 MUST 留在場上。

調和 SHALL 依「付費 → 卡離開手牌(`card_played`,`action: "harmonize"`)→ 封魔的回應時機 → 疊上去(`demon_harmonized`)」的順序結算:回應期間場上那隻仍是調和前的數值。場上那隻在回應中離場時,引擎 SHALL 詢問使用者(`kind: zone`、`reason: "harmonize_lost"`,`options` 是有空位的區域加上 `trash`):選區域就把手牌那張當成一般召喚放上去(不再付費),選 `trash` 就送進墓地。

#### Scenario: 兩張調和
- **WHEN** 場上的ミズチ(20 / 20 / 2)調和 1 張ミズチ
- **THEN** 支付白 2 + 紅 1,該仲魔成為攻擊力 40、HP 40、得點 4

#### Scenario: 超過 3 張
- **WHEN** 對已疊 3 張的仲魔再調和
- **THEN** 拋出錯誤碼 `harmonize.full`

#### Scenario: 場上那隻在回應中被打倒
- **WHEN** 回合玩家要調和到 HP 20 的ミズチ,對手翻開氷の勾玉打倒牠
- **THEN** 對手得到場上那隻的得點(2);使用者選擇把手牌那張召喚到空位,或送進墓地

#### Scenario: 屬性與能力看最上面那張
- **WHEN** 場上的仲魔疊了兩張同名但內容不同的卡,最上面那張有必殺(或魔法、結界、回合開始的效果)而底下那張沒有
- **THEN** 這隻仲魔有該能力,屬性是最上面那張的屬性;反過來疊(沒有能力的在最上面)時沒有該能力

#### Scenario: 數值仍然相加
- **WHEN** 水 20 / 20 / 2 的卡上疊了同名的熱 30 / 30 / 2 的卡
- **THEN** 這隻仲魔是熱屬性,攻擊力 50、HP 50、得點 4

#### Scenario: 費用看後出的那張
- **WHEN** 場上是費用紅 2 的版本,手牌是費用紅 1 白 3 的同名版本
- **THEN** 調和要付紅 1 白 4;只有紅 2 白 1 的魔力時拋出錯誤碼 `payment.insufficient`,狀態不變

#### Scenario: 合體的費用計算
- **WHEN** 以調和的仲魔作為合體的素材
- **THEN** 只算一隻,費用是最上面那張的召喚費用

### Requirement: 魔裝
回合玩家 SHALL 能支付費用,把手牌的魔裝裝備到場上任一隻仲魔(含對手的)。魔裝的攻擊力 / HP 加減計入該仲魔的數值(攻擊力最低為 0)。裝著奇數張攻擊力與 HP 互換的魔裝(死者の天秤)時,SHALL 先把疊放的卡與全部魔裝算成攻擊力與 HP,互換之後再加上回合內的加減值、必殺與ランド的加成。仲魔離場時,其魔裝送進魔裝所有者的墓地。

使用魔裝 SHALL 依「付費 → 卡離開手牌(`card_played`,`action: "equip"` 或 `"necroma"`)→ 封魔的回應時機 → 裝上(`demon_equipped`)」的順序結算:回應期間魔裝的加減值還沒生效。要裝的仲魔在回應中離場時,引擎 SHALL 詢問使用者(`kind: retarget`、`reason: "equip_lost"`):改裝到場上另一隻仲魔,或放棄(魔裝進墓地);場上沒有仲魔時魔裝直接進墓地。

#### Scenario: 裝備加數值
- **WHEN** 對ミズチ(20 / 20)裝備ハイドアーマー(+10 / +30)
- **THEN** 該仲魔的攻擊力為 30、HP 為 50

#### Scenario: 加 HP 的魔裝來不及保護
- **WHEN** 對 HP 20 的仲魔使用 HP +50 的魔裝,對手翻開氷の勾玉指定牠
- **THEN** 牠以 HP 20 受到 30 點傷害而氣絕;場上沒有其他仲魔,魔裝進墓地

#### Scenario: 攻擊力與 HP 互換
- **WHEN** フェンリル(0 / 40)裝著シュラの剣(攻擊力 +20)與死者の天秤,攻擊時必殺擲出 6
- **THEN** 平時是 40 / 20,這場戰鬥的攻擊力是 100

#### Scenario: 封魔的加成不互換
- **WHEN** 裝著死者の天秤的仲魔因アタックカプセル攻擊力 +60
- **THEN** 攻擊力增加 60,HP 不變

### Requirement: 封魔的放置
回合玩家 SHALL 能把手牌的封魔蓋著放到自己的封魔區,同時從自己的上或下魔力場選 1 張魔源送進墓地。封魔區已有封魔時,舊的送進墓地。封魔的內容對對手不公開。不是封魔的卡也 SHALL 可以用同樣的方式蓋在封魔區(不能翻開,只能虛張聲勢);`legal_commands` 只列出封魔。

#### Scenario: 放置封魔
- **WHEN** 回合玩家放置封魔並指定下魔力場的 1 張魔源
- **THEN** 封魔蓋著放在封魔區,該魔源送進墓地

#### Scenario: 蓋不是封魔的卡
- **WHEN** 回合玩家以 `set_seal` 指定手牌的仲魔
- **THEN** 牠蓋在封魔區;之後任何時機都不會被問要不要翻開

### Requirement: 戰鬥
回合玩家 SHALL 能以正位(非橫置、非沉睡)的交戰區仲魔攻擊,每回合一次;攻擊後戰鬥結算完畢即進入回合結束。回合玩家也 MAY 不攻擊直接結束回合。結算:

1. 對手交戰區有仲魔時,攻擊它;交戰區沒有、但備戰區有時,攻擊方選一隻備戰區仲魔攻擊;對手場上都沒有仲魔時,攻擊方得到攻擊仲魔的得點,戰鬥結束。
2. 攻擊仲魔的攻擊力造成同量的傷害;被攻擊仲魔累積的傷害大於或等於 HP 時氣絕,攻擊方得到它的得點,戰鬥結束(不反擊)。
3. 被攻擊仲魔沒有氣絕且是正位時反擊:以它的攻擊力對攻擊仲魔造成傷害;攻擊仲魔氣絕時,對手得到攻擊仲魔的得點。被攻擊仲魔是橫置或沉睡時不反擊。

被攻擊的仲魔可以先制反擊時,步驟 3 的反擊 SHALL 移到步驟 2 之前(見「先制反擊」)。

傷害以傷害標示累積,跨回合保留。

被攻擊的一方 SHALL 在三個時機得到翻開封魔的機會(見「封魔的翻開」):攻擊宣告之後、造成傷害之前(`attack`);被攻擊的仲魔要反擊之前(`counter`,產生 `counterattack` 之前);戰鬥結束(`battle_ended`)之後、進入回合結束之前(`end_turn`,`info.after_battle` 為 true)。攻擊方在自己的戰鬥中不能翻開封魔。攻擊仲魔或原本的攻擊對象在攻擊宣告後的回應中離場時,這場戰鬥 MUST 不造成傷害也不給得點(事件 `battle_cancelled`),回合照樣結束;反擊之前的回應讓任一方離場或讓被攻擊的仲魔不再是正位時,不反擊。有【必殺】的仲魔在要造成傷害之前必殺自動生效(見「必殺」)。魔裝的持續效果可以禁止攻擊(錯誤碼 `attack.forbidden`,見 card-effects)。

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

#### Scenario: 反擊之前翻開封魔
- **WHEN** 被攻擊的仲魔受到傷害後沒有氣絕,被攻擊方在反擊之前翻開氷の勾玉打倒攻擊的仲魔
- **THEN** 沒有反擊,被攻擊方得到那隻仲魔的得點,回合結束

#### Scenario: 攻擊方不能翻自己的封魔
- **WHEN** 回合玩家蓋著スパルタハウス並宣告攻擊
- **THEN** 沒有等待中的選擇,戰鬥直接結算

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
任一玩家的得點達到 20 以上時,對局 MUST 結束,該玩家勝利(雙方同時達到時回合玩家勝利)。戰鬥中得到的得點 SHALL 等到戰鬥之後的回應時機(見「戰鬥」)結束才判定勝負,因為スモークボム可以把這場戰鬥的得點取消;其他得點立即判定。氣絕的仲魔(連同疊在下面的卡與其魔裝)送進各自所有者的墓地。

#### Scenario: 達到 20 分
- **WHEN** 攻擊方得點因得分達到 20 以上
- **THEN** 戰鬥之後的回應時機結束時對局結束(`battle_ended` 之後才是 `game_over`),攻擊方勝利,之後的任何指令拋出錯誤碼 `game.over`

### Requirement: 尚未支援的卡
使用沒有登記效果的降魔或仲魔的魔法 MUST 被拒絕,錯誤碼 `effect.unsupported`。降魔傳 FD-001–163 的效果全部已登記(見 card-effects);這個錯誤碼保留給之後收錄、效果還沒實作的卡。合體與交涉以降魔使用,沒有專用的指令。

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
| `option` | `options`、`reason` | `option` |
| `order` | `cards`(uid,目前的順序,第一個在最上面)、`deck`(牌堆的玩家) | `order`:`cards` 的一個排列,第一個放在最上面 |
| `player` | `candidates`(玩家編號) | `target_player` |
| `retarget` | `source`、`selections`、`reason` | `use: false`(放棄)或 `use: true` 加上 `selections` 其中一組目標欄位 |
| `seal` | `seal`(封魔的 uid)、`trigger`、`selections`、`info`(時機的資訊:`card` 與 `action`、`after_battle` 等) | `use: false`,或 `use: true` 加上 `selections` 其中一組目標欄位(`selections` 是空的時只能回答 `use: false`) |

有等待中的選擇時,被問的玩家以外的人送出指令 MUST 拋 `turn.not_yours`;被問的玩家送出 `choose` 以外的指令 MUST 拋 `pending.required`;回答不在選項內 MUST 拋 `choice.invalid`;沒有等待中的選擇時送出 `choose` MUST 拋 `pending.none`。被拒絕時狀態不變。`legal_commands` 在等待選擇時 SHALL 只列 `choose` 指令;`cards` 的組合超過 60 種時只列前 60 種。`order` 列出全部的排列。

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

#### Scenario: 不是排列
- **WHEN** `order` 的回答少一張、重複或含別的卡
- **THEN** 拋出錯誤碼 `choice.invalid`,狀態不變

### Requirement: 擲骰
效果要擲骰時,引擎 SHALL 以對局的亂數產生 1–6 的點數,並產生 `dice_rolled {player, value, by}`(`by` 是造成擲骰的卡或仲魔)。擲骰失敗時,使用本身仍然成立:費用照付、降魔進墓地、使用魔法的仲魔橫置。先擲骰再作用於「好きな」對象的效果(降魔、魔法、封魔),對象 SHALL 在擲骰之後才選(官方 Q&A,2001):使用時 MUST NOT 指定對象(指定了拋 `target.invalid`),但場上要有至少一個可以選的對象(否則拋該效果的錯誤碼,通常是 `spell.no_effect`);擲骰成功後由使用者選(`pending.kind` 為 `demon` 或 `player`,`reason: "effect_target"`),只有一個可以選時不詢問,失敗時不詢問。這時已經沒有可以選的對象時產生 `effect_fizzled`。魔法選了有同屬性結界的仲魔時無效(`magic_nullified`)。

回合玩家的主要階段與戰鬥中擲骰後,引擎 SHALL 先開封魔的回應時機(`dice`,`info` 有 `value`、`player`、`by`),再使用點數。翻開マモンの要求時 SHALL 重擲一次,再產生一個 `dice_rolled`(帶 `reroll: true`),以新的點數結算。回合開始的擲骰與封魔效果的擲骰 MUST NOT 開這個時機。

#### Scenario: 失敗
- **WHEN** ザン(1、2、3 成功)擲出 4
- **THEN** 目標沒有受到傷害,ザン在使用者的墓地,費用已支付

#### Scenario: 擲骰之後選對象
- **WHEN** 對手場上有兩隻仲魔,使用ザン並擲出 2
- **THEN** `spell_cast` 沒有對象;擲骰之後等待使用者從兩隻仲魔中選一隻,選了才造成傷害

#### Scenario: 重擲
- **WHEN** 對手的ラグナロク擲出 1,翻開マモンの要求後擲出 4
- **THEN** 對手沒有得到 20 點,ラグナロク與マモンの要求都在墓地

#### Scenario: 必殺的骰子
- **WHEN** 對手的フェンリル攻擊時擲出 6,翻開マモンの要求後擲出 1
- **THEN** 這場戰鬥的加成是 10

#### Scenario: 自己仲魔反擊的骰子
- **WHEN** 對手的回合中,自己的フランケン反擊時擲出 2,自己翻開マモンの要求後擲出 3
- **THEN** フランケン的攻擊力 +20

#### Scenario: 回合開始的骰子
- **WHEN** 對手的アンクー在回合開始時擲骰,自己蓋著マモンの要求
- **THEN** 沒有詢問

#### Scenario: 不重擲
- **WHEN** 擲骰後回答不翻開
- **THEN** 以原本的點數結算,只有一個 `dice_rolled`

### Requirement: 封魔的翻開
蓋著的封魔 SHALL 只能在對手的回合由它的控制者翻開(官方 Q&A),時機是:對手從手牌使用卡片(放置魔源、召喚、調和、使用魔裝、使用降魔、放置封魔)或使用魔法時,宣告之後、結算之前;對手宣告結束回合時;戰鬥的三個時機(攻擊宣告之後、反擊之前、戰鬥之後進入回合結束之前,見「戰鬥」);以及擲骰之後(`dice`,只有マモンの要求能用,見「擲骰」)。對手使用不能以封魔回應的降魔(デビゲノム)時 MUST NOT 開時機。換位不是可以回應的行動;封魔不能回應封魔。封魔是在對手的卡出場之前結算:正在召喚、調和、裝備的卡還不在場上(見各 requirement)。詢問的 `pending.kind` 為 `seal`,`selections` 列出這個時機的合法用法。對局沒有開啟「每個時機都詢問」(`seal_ask_always`,`new_game` 的參數,預設關閉)時,引擎只在該封魔於這個時機有合法用法時才詢問;開啟時,只要被問的玩家的封魔區有蓋著的卡(包括不是封魔的卡)就在每個時機詢問,沒有合法用法時 `selections` 是空的,MUST 只接受 `use: false`(`use: true` 拋 `choice.invalid`)。封魔區沒有卡時兩種設定都不詢問。回答 `use: false` 時繼續結算;同一回合之後的每個時機 SHALL 照樣詢問(沒有「本回合不再詢問」)。翻開時產生 `seal_flipped {player, card, trigger, ...目標}`,封魔進所有者的墓地並結算效果。封魔效果造成的氣絕,得點給翻開的一方。

回應結束後,原本的行動 SHALL 繼續結算,費用不退。降魔或魔法指定的對象已經離場時,使用者 SHALL 可以改選別的對象或放棄(`pending.kind` 為 `retarget`、`reason: "target_lost"`;改選時產生 `effect_retargeted {player, source, ...目標}`,放棄時產生 `effect_fizzled {source}`);沒有別的對象可以選時直接 `effect_fizzled`。對象還在場上就 MUST NOT 改選:效果仍能作用就照原對象結算,不能作用就 `effect_fizzled`。

#### Scenario: 不適用就不問
- **WHEN** 沒有開啟每個時機都詢問,對手蓋著ディープホール,回合玩家召喚仲魔
- **THEN** 沒有等待中的選擇

#### Scenario: 本回合不再詢問
- **WHEN** 被問的玩家回答 `use: false, skip_turn: true`,之後回合玩家再做封魔可以回應的行動
- **THEN** `skip_turn` 沒有作用,照樣再次詢問(這個功能已移除)

#### Scenario: 每個時機都詢問
- **WHEN** 開啟每個時機都詢問,對手蓋著ディープホール,回合玩家召喚仲魔
- **THEN** 等待對手回答,`selections` 是空的,合法指令只有 `use: false`;回答 `use: true` 拋出錯誤碼 `choice.invalid`,狀態不變;回答 `use: false` 後仲魔出場,封魔仍然蓋著

#### Scenario: 戰鬥的三個時機都詢問
- **WHEN** 開啟每個時機都詢問,對手蓋著這場戰鬥用不到的封魔,回合玩家宣告攻擊且對手的仲魔會反擊
- **THEN** 攻擊宣告之後、反擊之前、戰鬥之後各詢問一次

#### Scenario: 蓋著的不是封魔
- **WHEN** 開啟每個時機都詢問,對手的封魔區蓋著一張仲魔卡,回合玩家放置魔源
- **THEN** 照樣詢問,只能回答 `use: false`

#### Scenario: 封魔區沒有卡
- **WHEN** 開啟每個時機都詢問,對手的封魔區是空的
- **THEN** 沒有等待中的選擇

#### Scenario: 效果失去對象
- **WHEN** 回合玩家對自己的仲魔使用タルカジャ,對手翻開氷の勾玉打倒那隻仲魔,場上還有別的仲魔
- **THEN** 等待回合玩家改選對象或放棄;改選後タルカジャ作用在新的對象上,放棄則產生 `effect_fizzled`;兩種情況タルカジャ都進墓地

#### Scenario: 對象還在不能改
- **WHEN** 對手翻開的封魔打倒的不是タルカジャ的對象
- **THEN** 沒有改選的詢問,タルカジャ照原對象結算

#### Scenario: 擲骰之後詢問
- **WHEN** 開啟每個時機都詢問,對手蓋著氷の勾玉,回合玩家使用要擲骰的降魔
- **THEN** 使用時與擲骰之後各詢問一次,擲骰之後只能回答 `use: false`

#### Scenario: 不能回應的降魔
- **WHEN** 開啟每個時機都詢問,對手蓋著封魔,回合玩家使用デビゲノム
- **THEN** 沒有詢問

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

### Requirement: 回合結束時效果消失
回合結束時,本回合由降魔、魔法、封魔造成的加減值與全場效果 SHALL 消失(有東西消失時產生 `effects_expired`)。因此累積傷害大於或等於 HP 的仲魔 MUST 氣絕,且沒有人得點。

#### Scenario: HP 復原而氣絕
- **WHEN** HP 20、傷害 30 的仲魔靠ガードカプセル(HP +40)留在場上,回合結束
- **THEN** 依序產生 `turn_ended`、`effects_expired`、`demon_fainted`,沒有 `score_gained`

### Requirement: 棄權
引擎 SHALL 提供棄權:指定的玩家棄權時對局立即結束,對手獲勝,產生 `game_over` 事件;等待中的選擇與尚未結算的效果 MUST 一併清除。結束原因預設為 `forfeit`;房間層判定該玩家沒有回應而結束對局時 SHALL 可指定原因 `absent`(見 `online-room`「對手沒有回應」)。棄權不是回合中的指令,不論輪到誰、有沒有等待中的選擇都可以。對局已結束時 MUST 以 `game.over` 拒絕。

#### Scenario: 對手的回合棄權
- **WHEN** 不是回合玩家的一方棄權
- **THEN** 對局結束,回合玩家獲勝,原因為 `forfeit`

#### Scenario: 選擇進行中棄權
- **WHEN** 有等待中的選擇時,其中一方棄權
- **THEN** 對局結束,不再有等待中的選擇,也沒有合法指令

#### Scenario: 已結束的對局
- **WHEN** 對局結束後再棄權
- **THEN** 以 `game.over` 拒絕

#### Scenario: 因沒有回應而結束
- **WHEN** 以原因 `absent` 讓玩家 0 棄權
- **THEN** 對局結束,玩家 1 獲勝,原因為 `absent`

### Requirement: 魔法產生的魔力
以效果或 `draw_mana` 得到的魔力 SHALL 記在該玩家的魔力池(紅、藍、白各自的點數),事件 `mana_gained {player, color, amount, by, red, blue, white}`(`amount` 是這次得到的點數,`red`、`blue`、`white` 是得到之後魔力池的點數)。付費時 MUST 先用魔力池抵:紅抵紅、藍抵藍,多出來的與白抵白;剩下的費用才由魔源支付(自動挑選與 `payment` 的檢查都以抵完的費用為準)。魔力池 MUST 在下列時機歸零並產生 `mana_pool_cleared {player, red, blue, white, reason}`(本來就是空的時候不產生):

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

#### Scenario: 白的魔力不能付有色
- **WHEN** 魔力池只有白 2、上魔力場沒有魔源,使用費用藍 1 的降魔
- **THEN** 拋出 `payment.insufficient`,魔力池不變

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

### Requirement: 支付方式的選項
引擎 SHALL 能列出回合玩家支付一筆費用的所有合法支付方式:每一種都是以 `payment` 指定時會被接受的魔源組合(付得起,且每一張都必要),以魔源種類的張數區分(紅寶石、藍寶石、金幣、天然石、紅水晶、蒼水晶各幾張),同種類的不同張魔源視為同一種。第一種 MUST 是自動挑選的結果,其餘依送進墓地的張數少到多、回手牌的張數少到多、紅寶石張數多到少排列。費用抵完魔法得到的魔力後是 0 時,只有一種支付方式:不用魔源。付不起時沒有支付方式。計算 MUST NOT 改動對局。

#### Scenario: 混色的兩種付法
- **WHEN** 上魔力場有紅寶石 2、藍寶石 1,支付 紅 1 + 白 1
- **THEN** 支付方式依序是「紅寶石 2」「紅寶石 1、藍寶石 1」

#### Scenario: 寶石夠付時也可以用金幣
- **WHEN** 上魔力場有紅寶石 2、藍寶石 2、金幣 1,支付 紅 2 + 白 2
- **THEN** 支付方式依序是「紅寶石 2、藍寶石 2」「紅寶石 2、金幣 1」

#### Scenario: 只有一種付法
- **WHEN** 上魔力場有紅寶石 2,支付 紅 2
- **THEN** 只有一種支付方式「紅寶石 2」

#### Scenario: 魔力池夠付
- **WHEN** 魔力池有紅 1,上魔力場有紅寶石 1,支付 紅 1
- **THEN** 只有一種支付方式:不用魔源

#### Scenario: 每一種都被接受
- **WHEN** 任一種付得起的魔源配置與費用(含魔力池),以列出的任一種支付方式指定 `payment`
- **THEN** 引擎接受,不會是 `payment.insufficient` 或 `payment.excess`

#### Scenario: 天然石的付法
- **WHEN** 上魔力場有紅寶石 2、天然石 1,支付 白 2
- **THEN** 支付方式依序是「紅寶石 2」「天然石 1」

### Requirement: 付費的金幣讓降魔可用
使用降魔時若效果目前不能用、但付費送進墓地的魔源(金幣、水晶)或回到手牌的天然石能讓效果可用(キャッシュバンク、緊急突撃等),`legal_commands` SHALL 在至少有一種這樣的支付方式時列出該降魔;自動挑選的付法做不到時,列出的指令 MUST 帶 `payment`,指定第一種做得到的支付方式。

#### Scenario: 寶石夠付時也能用キャッシュバンク
- **WHEN** 墓地沒有魔源,上魔力場有藍寶石 2、金幣 1,手牌有キャッシュバンク(藍 1 + 白 1)
- **THEN** `legal_commands` 列出キャッシュバンク,指令帶 `payment` 指定藍寶石 1 與金幣 1;送出後候選是剛付出去的金幣

#### Scenario: 付出去的水晶
- **WHEN** 墓地沒有魔源,以蒼水晶支付キャッシュバンク(藍 1 + 白 1)
- **THEN** 可以使用,候選是剛付出去的蒼水晶

### Requirement: 限定屬性的魔裝
卡面寫「Xの仲魔に魔装する」的魔裝 SHALL 只能裝在目前屬性是 X 的仲魔上(含對手的)。指定其他屬性的仲魔 MUST 拋 `equip.attribute`,狀態不變;`legal_commands` MUST NOT 列出。回應中對象離場要改裝時,候選 MUST 只有符合屬性的仲魔,沒有時魔裝直接進墓地。裝上之後屬性因調和改變時,魔裝留在場上(見「調和」)。

#### Scenario: 屬性不符
- **WHEN** 對水屬性的仲魔使用ドワーフハンマー(熱)
- **THEN** 拋出 `equip.attribute`,手牌與魔源不變

#### Scenario: 改裝的候選
- **WHEN** 要裝的熱屬性仲魔在回應中離場,場上還有一隻熱屬性與一隻水屬性的仲魔
- **THEN** 只能改裝到熱屬性的那隻或放棄

### Requirement: 多種結界
仲魔的結界 SHALL 是牠自己的【結界】加上身上魔裝給的【結界】,每一種都依「結界」的規則生效。フォレストランド等使某屬性的結界無效時,魔裝給的同屬性結界 MUST 也無效。魔裝離開該仲魔時,它給的結界立即消失。

#### Scenario: 兩種結界
- **WHEN** 自己有【結界闇】的聖屬性仲魔裝著天使の翼
- **THEN** 闇與水屬性的攻擊都對牠無效

#### Scenario: 結界被無效
- **WHEN** 對手使用アイスランド後,以水屬性仲魔攻擊裝著天使の翼的仲魔
- **THEN** 攻擊照常造成傷害

### Requirement: 升階
回合玩家 MAY 以 `rank_up {card, target}` 把手牌中有【ランクアップ X】的仲魔升階:`target` 是自己場上(含交涉得到的)日文卡名是 X 的仲魔,不論正位、橫置或沉睡。升階 MUST NOT 需要費用,一回合的次數沒有限制,剛出場的仲魔也可以。流程:

1. 手牌那張離開手牌,產生 `card_played`(`action: "rank_up"`),開封魔的回應時機(`trigger` 是 `summon`)。
2. `target` 整疊連同魔裝送進各自所有者的墓地(`demon_trashed`,`reason: "rank_up"`),沒有人得點。
3. 手牌那張以正位、沒有傷害的狀態放到場上;交戰區與備戰區都有空位時由玩家選,只有一區時不問。產生 `demon_summoned`。
4. 玩家從自己的牌堆抽 1 張;牌堆是空的時不抽,不判負。

`target` 在回應中離場時,手牌那張 MUST 直接進墓地,不抽牌。手牌那張在回應中被送進墓地時,`target` 留在場上,不抽牌。有【ランクアップ】的仲魔 MAY 以一般的費用召喚,或以其他效果出場,這時 MUST NOT 抽牌。

錯誤碼:卡沒有【ランクアップ】時 `rank_up.none`;`target` 不是自己場上的仲魔時 `target.invalid`;名字不符時 `rank_up.name`。

#### Scenario: 升階
- **WHEN** 場上有受 10 點傷害、裝著魔裝、橫置的クール,對牠使用手牌的デスケルベロス
- **THEN** クール與魔裝進墓地,デスケルベロス以正位、沒有傷害出場,抽 1 張,魔源不變,雙方得點不變

#### Scenario: 調和過的仲魔
- **WHEN** 對調和 2 張的ベール使用デスグリフォン
- **THEN** 2 張ベール都進墓地,場上是 1 張デスグリフォン,只抽 1 張

#### Scenario: 名字不符
- **WHEN** 對ベール使用デスケルベロス
- **THEN** 拋出 `rank_up.name`,狀態不變

#### Scenario: 對象在回應中氣絕
- **WHEN** 對手在升階的回應中以封魔使クール氣絕
- **THEN** デスケルベロス進墓地,不出場也不抽牌

#### Scenario: 被魔除けのお札擋下
- **WHEN** 對手在升階的回應中翻開魔除けのお札
- **THEN** デスケルベロス進墓地,クール留在場上,不抽牌

#### Scenario: 一般召喚
- **WHEN** 付紅 4 召喚デスケルベロス
- **THEN** 正常出場,不抽牌

### Requirement: 先取出魔源的魔力
回合玩家 MAY 以 `draw_mana {source}` 把上魔力場的天然石收回手牌,魔力池得到白 2(`mana_gained`,帶 `white`)。對其他魔源使用時 MUST 拋 `source.no_draw`;不在自己上魔力場時 MUST 拋 `payment.invalid`。收回的天然石 MAY 依「魔源與付費」再放到魔力場。

#### Scenario: 得到白 4
- **WHEN** 這回合還沒放魔源,對上魔力場的天然石使用 `draw_mana`,把它放回魔力場,再使用一次
- **THEN** 魔力池有白 4,天然石在手牌;可以支付費用白 4 的召喚

#### Scenario: 已經放過魔源
- **WHEN** 這回合已經放過魔源,使用 `draw_mana` 後要把天然石放回去
- **THEN** 拋出 `source.already_placed`

#### Scenario: 其他魔源
- **WHEN** 對マグネタイト使用 `draw_mana`
- **THEN** 拋出 `source.no_draw`,狀態不變

### Requirement: 離場時的效果
仲魔從場上送進墓地時有效果的(ガネーシャ),SHALL 在目前的效果做完、得點算完之後,下一個步驟開始之前詢問控制者;對局已經結束時不問。回合結束時離場的 MUST 在對手的回合開始之前問完。沒有進墓地的離場(回手牌)與還沒出場就進墓地的卡 MUST NOT 觸發。

#### Scenario: 回合結束時離場
- **WHEN** ガネーシャ在回合結束時進墓地
- **THEN** 先問完控制者,對手的回合才開始並抽牌

#### Scenario: 分出勝負
- **WHEN** ガネーシャ氣絕使對手得點達到 20
- **THEN** 對局結束,不詢問

### Requirement: 先制反擊
被攻擊的仲魔有先制反擊(必殺,或這回合被クイックバスター指定)且是正位時,引擎 SHALL 在攻擊宣告後的回應結束之後先結算牠的反擊,再結算攻擊:`counterattack`(帶 `first: true`)與反擊方的必殺、傷害 → 封魔的回應時機(`counter`)→ 攻擊方的必殺、傷害。每場戰鬥 MUST 只反擊一次。攻擊方在先制反擊中氣絕時,攻擊 MUST NOT 進行,攻擊方的必殺也不生效。攻擊方有「不會被反擊」的必殺時 MUST NOT 先制反擊。`forecast_attacks` MUST 依這個順序預測。

#### Scenario: 攻擊方撐過反擊
- **WHEN** 攻擊力 20、HP 40 的仲魔攻擊ガルム(10 / 10)
- **THEN** 攻擊方先受到 10 點傷害,接著ガルム氣絕,沒有第二次反擊

#### Scenario: 不會被反擊的攻擊方
- **WHEN** アバドン攻擊ガルム
- **THEN** 沒有先制反擊,ガルム氣絕

#### Scenario: 橫置的仲魔
- **WHEN** 攻擊橫置的ガルム
- **THEN** 沒有反擊

#### Scenario: クイックバスター
- **WHEN** ガルム攻擊ミズチ,對手翻開クイックバスター指定ミズチ
- **THEN** ミズチ先反擊

#### Scenario: 先制反擊之後讓攻擊方沉睡
- **WHEN** 先制反擊後,對手在 `counter` 時機翻開コールドスリープ使攻擊方沉睡
- **THEN** 攻擊不進行,沒有第二次反擊

#### Scenario: 預測
- **WHEN** 攻擊ガルム會先被打倒
- **THEN** 預測造成的傷害是 0,自己的仲魔氣絕為 `yes`

### Requirement: 不受傷害
這回合不受傷害的仲魔(ホーリーバリア),對牠的戰鬥傷害、效果傷害與「以傷害使氣絕」MUST 無效,產生 `damage_nullified {demon, by, reason: "guard"}`;封魔傷害被仲魔的能力擋下時 `reason` 是 `"seal_proof"`。沒有寫「ダメージ」的效果(送進墓地、沉睡、ジバク 的氣絕)與移動傷害標示 SHALL 照常作用。效果到回合結束為止。仲魔得到「不受傷害」或「先制反擊」時 SHALL 產生 `demon_granted {player, demon, what, by}`(`what` 是 `guard` 或 `first_strike`)。

#### Scenario: 戰鬥
- **WHEN** 攻擊不受傷害的仲魔
- **THEN** 牠沒有受到傷害,是正位時照常反擊

#### Scenario: 不是傷害的效果
- **WHEN** 對不受傷害的仲魔使用ジバク的氣絕
- **THEN** 牠氣絕

#### Scenario: 回應捨牌堆的魔法
- **WHEN** 對手的ルシファーフロスト使用魔法指定聖仲魔,翻開ホーリーバリア指定牠
- **THEN** 對手仍可選擇捨牌堆的張數,傷害是 0

#### Scenario: 回合結束
- **WHEN** 翻開ホーリーバリア的那個回合結束
- **THEN** 那隻仲魔之後照常受到傷害

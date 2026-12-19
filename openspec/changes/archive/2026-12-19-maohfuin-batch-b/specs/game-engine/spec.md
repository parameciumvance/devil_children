## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: 回合開始
回合開始 SHALL 自動依序執行:回合玩家下魔力場的魔源全部回到上魔力場;回合玩家場上橫置的仲魔轉回正位;回合玩家場上沉睡的仲魔轉為橫置;結算回合玩家場上仲魔的「回合開始時」效果(見 card-effects);從牌堆抽 1 張;再依場上仲魔的效果多抽(見 card-effects「回合開始多抽」)。魔裝的持續效果可以阻止轉回正位(見 card-effects)。先攻方的第 1 回合不抽牌。要抽第 1 張時牌堆沒有牌,該玩家 MUST 立即判負;多抽的部分牌堆不夠時抽到空為止,不判負。

#### Scenario: 沉睡的回復分兩個回合
- **WHEN** 一隻沉睡的仲魔的控制者開始回合
- **THEN** 它轉為橫置(仍不能攻擊);到控制者的下一個回合開始時才轉回正位

#### Scenario: 抽不到牌判負
- **WHEN** 回合玩家在回合開始要抽牌時牌堆為空
- **THEN** 對局結束,對手勝利,原因為 `deck_out`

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

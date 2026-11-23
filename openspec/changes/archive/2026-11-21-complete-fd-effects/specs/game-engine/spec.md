## MODIFIED Requirements

### Requirement: 指令介面
引擎 SHALL 以 `submit(game, command)` 執行指令並回傳該指令產生的事件清單。指令是帶 `type` 與 `player`(0 / 1)的 dict。非法指令 MUST 拋出 `IllegalCommand`,帶有穩定的錯誤碼(`code`),且遊戲狀態 MUST 與送出前完全相同。`awaited_player(game)` SHALL 回傳目前等待輸入的玩家:有等待中的選擇時是被問的玩家,否則是回合玩家;對局結束時為 None。等待中的選擇見「中途的選擇」。

#### Scenario: 非法指令不改變狀態
- **WHEN** 非回合玩家送出任何行動指令
- **THEN** 拋出錯誤碼 `turn.not_yours`,狀態不變

### Requirement: 回合開始
回合開始 SHALL 自動依序執行:回合玩家下魔力場的魔源全部回到上魔力場;回合玩家場上橫置的仲魔轉回正位;回合玩家場上沉睡的仲魔轉為橫置;結算回合玩家場上仲魔的「回合開始時」效果(見 card-effects);從牌堆抽 1 張。魔裝的持續效果可以阻止轉回正位(見 card-effects)。先攻方的第 1 回合不抽牌。要抽牌時牌堆沒有牌,該玩家 MUST 立即判負。

#### Scenario: 沉睡的回復分兩個回合
- **WHEN** 一隻沉睡的仲魔的控制者開始回合
- **THEN** 它轉為橫置(仍不能攻擊);到控制者的下一個回合開始時才轉回正位

#### Scenario: 抽不到牌判負
- **WHEN** 回合玩家在回合開始要抽牌時牌堆為空
- **THEN** 對局結束,對手勝利,原因為 `deck_out`

### Requirement: 戰鬥
回合玩家 SHALL 能以正位(非橫置、非沉睡)的交戰區仲魔攻擊,每回合一次;攻擊後戰鬥結算完畢即進入回合結束。回合玩家也 MAY 不攻擊直接結束回合。結算:

1. 對手交戰區有仲魔時,攻擊它;交戰區沒有、但備戰區有時,攻擊方選一隻備戰區仲魔攻擊;對手場上都沒有仲魔時,攻擊方得到攻擊仲魔的得點,戰鬥結束。
2. 攻擊仲魔的攻擊力造成同量的傷害;被攻擊仲魔累積的傷害大於或等於 HP 時氣絕,攻擊方得到它的得點,戰鬥結束(不反擊)。
3. 被攻擊仲魔沒有氣絕且是正位時反擊:以它的攻擊力對攻擊仲魔造成傷害;攻擊仲魔氣絕時,對手得到攻擊仲魔的得點。被攻擊仲魔是橫置或沉睡時不反擊。

傷害以傷害標示累積,跨回合保留。

攻擊宣告之後、造成傷害之前,雙方 SHALL 依序(被攻擊方先)得到翻開封魔的機會(見「封魔的翻開」)。攻擊仲魔或原本的攻擊對象在這段期間離場時,這場戰鬥 MUST 不造成傷害也不給得點(事件 `battle_cancelled`),回合照樣結束。有【必殺】的仲魔在要造成傷害之前可以使用必殺(見「必殺」)。魔裝的持續效果可以禁止攻擊(錯誤碼 `attack.forbidden`,見 card-effects)。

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

## ADDED Requirements

### Requirement: 中途的選擇
結算中需要玩家決定時,引擎 SHALL 停下來並把問題放在 `state.pending`(`{kind, player, ...}`),由被問的玩家以 `choose` 指令回答後繼續結算。`kind` 與回答的欄位:

| kind | pending 的內容 | 回答 |
|---|---|---|
| `cards` | `candidates`(uid)、`min`、`max`、`zone`(`hand` / `trash` / `field`) | `cards`:不重複的 uid 清單,張數在 min–max 之間 |
| `count` | `min`、`max` | `count`:整數 |
| `demon` | `candidates` | `target`:其中一個 uid |
| `zone` | `options` | `zone` |
| `option` | `options` | `option` |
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
有【必殺】的仲魔在戰鬥中要造成傷害之前(攻擊方:封魔的回應之後;反擊方:確定要反擊時),必殺可以使用的話,引擎 SHALL 詢問它的控制者(`pending.kind` 為 `option`,選項 `use` / `pass`,`reason` 為 `finisher`)。使用時產生 `finisher_used {player, demon}`;必殺沒有費用,效果到這場戰鬥結束為止。必殺的使用條件與效果見 card-effects;條件不成立時不詢問。

#### Scenario: 不使用
- **WHEN** 被問的玩家回答 `option: "pass"`
- **THEN** 戰鬥以原本的攻擊力結算,沒有 `finisher_used`

#### Scenario: 反擊方的必殺
- **WHEN** 被攻擊的仲魔沒有氣絕、是正位,且有反擊時可用的必殺
- **THEN** `counterattack` 之後詢問被攻擊方的玩家

### Requirement: 回合結束時效果消失
回合結束時,本回合由降魔、魔法、封魔造成的加減值與全場效果 SHALL 消失(有東西消失時產生 `effects_expired`)。因此累積傷害大於或等於 HP 的仲魔 MUST 氣絕,且沒有人得點。

#### Scenario: HP 復原而氣絕
- **WHEN** HP 20、傷害 30 的仲魔靠ガードカプセル(HP +40)留在場上,回合結束
- **THEN** 依序產生 `turn_ended`、`effects_expired`、`demon_fainted`,沒有 `score_gained`

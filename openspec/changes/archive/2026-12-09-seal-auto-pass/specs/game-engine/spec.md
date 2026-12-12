## MODIFIED Requirements

### Requirement: 中途的選擇
結算中需要玩家決定時,引擎 SHALL 停下來並把問題放在 `state.pending`(`{kind, player, ...}`),由被問的玩家以 `choose` 指令回答後繼續結算。`kind` 與回答的欄位:

| kind | pending 的內容 | 回答 |
|---|---|---|
| `cards` | `candidates`(uid)、`min`、`max`、`zone`(`hand` / `trash` / `field`) | `cards`:不重複的 uid 清單,張數在 min–max 之間 |
| `count` | `min`、`max` | `count`:整數 |
| `demon` | `candidates` | `target`:其中一個 uid |
| `zone` | `options` | `zone` |
| `option` | `options`、`reason` | `option` |
| `player` | `candidates`(玩家編號) | `target_player` |
| `retarget` | `source`、`selections`、`reason` | `use: false`(放棄)或 `use: true` 加上 `selections` 其中一組目標欄位 |
| `seal` | `seal`(封魔的 uid)、`trigger`、`selections`、`info`(時機的資訊:`card` 與 `action`、`after_battle` 等) | `use: false`,或 `use: true` 加上 `selections` 其中一組目標欄位(`selections` 是空的時只能回答 `use: false`) |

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

### Requirement: 封魔的翻開
蓋著的封魔 SHALL 只能在對手的回合由它的控制者翻開(官方 Q&A),時機是:對手從手牌使用卡片(放置魔源、召喚、調和、使用魔裝、使用降魔、放置封魔)或使用魔法時,宣告之後、結算之前;對手宣告結束回合時;以及戰鬥的三個時機(攻擊宣告之後、反擊之前、戰鬥之後進入回合結束之前,見「戰鬥」)。換位不是可以回應的行動;封魔不能回應封魔。封魔是在對手的卡出場之前結算:正在召喚、調和、裝備的卡還不在場上(見各 requirement)。詢問的 `pending.kind` 為 `seal`,`selections` 列出這個時機的合法用法。對局沒有開啟「每個時機都詢問」(`seal_ask_always`,`new_game` 的參數,預設關閉)時,引擎只在該封魔於這個時機有合法用法時才詢問;開啟時,只要被問的玩家的封魔區有蓋著的卡(包括不是封魔的卡)就在每個時機詢問,沒有合法用法時 `selections` 是空的,MUST 只接受 `use: false`(`use: true` 拋 `choice.invalid`)。封魔區沒有卡時兩種設定都不詢問。回答 `use: false` 時繼續結算;同一回合之後的每個時機 SHALL 照樣詢問(沒有「本回合不再詢問」)。翻開時產生 `seal_flipped {player, card, trigger, ...目標}`,封魔進所有者的墓地並結算效果。封魔效果造成的氣絕,得點給翻開的一方。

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

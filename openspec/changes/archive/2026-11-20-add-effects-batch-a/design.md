## Context

效果系統見 `openspec/specs/card-effects/design.md`:降魔(`SPELLS`)與魔法(`MAGIC`)共用 `Effect(target, steps)`,目標範圍只有 `ANY_DEMON` / `SELF` / `NONE`,`target` 一律是場上仲魔的 uid。檢查一律在付費之前,節點的 `check` 拋 `IllegalCommand`。攻擊流程 `_attack` 固定以交戰區仲魔為攻擊者,結算後呼叫 `_end_turn`。前端的兩步選擇對象只會讓 `.demon[data-uid]` 發光。

## Goals / Non-Goals

**Goals:**
- 目標範圍由「種類 + 條件」描述,新卡只要組合既有的範圍與節點。
- 以降魔發動的攻擊與一般攻擊走同一段戰鬥結算。

**Non-Goals:**
- 擲骰、持續效果、結算中途詢問玩家。
- 封魔對降魔的反應(マカフージ 等)。

## Decisions

### 目標範圍

```
TargetSpec(kind, pred)
  kind: demon | player | source | equip | none
  pred(game, ctx, x) -> bool        額外條件(自己的、備戰區、マグネタイト…)

既有:ANY_DEMON、SELF、NONE
新增:
  ANY_PLAYER                         kind=player,雙方
  ANY_SOURCE / ANY_MAGNETITE / ANY_MAGIC_STONE
                                     kind=source,雙方上 / 下魔力場;卡名「マグネタイト」/「魔石」完全相符
  ANY_EQUIP                          kind=equip,雙方任一仲魔身上的魔裝
  OWN_DEMON                          自己交戰區 / 備戰區的仲魔
  SWAPPABLE_BENCH                    任一方備戰區的仲魔,且該方交戰區有仲魔
  OPP_BENCH                          對手備戰區的仲魔
  OWN_READY_BENCH                    自己備戰區直立的仲魔
```

- 指令欄位:`target`(仲魔、魔源、魔裝的 uid)與 `target_player`(0 / 1)。uid 是整數,玩家索引也是整數,所以分成兩個欄位,避免混淆。依範圍的 `kind` 只接受對應的欄位,多帶或少帶都是 `target.invalid`。
- 「作用於全體」的效果用 `NONE`;沒有東西可作用時由節點的 `check` 拋 `spell.no_effect`(Project Decision,使用者 2026-11-19)。
- `ctx` 新增 `target_player`。

### 新節點

| 節點 | 行為 | 事件 |
|---|---|---|
| `DamageAll(attribute, amount, score=False)` | 先對雙方所有仲魔累加傷害(使用者的交戰區、備戰區,然後對手的),結界照常擋;全部結算後再依同樣順序檢查氣絕,`score=False` 時氣絕不給得點 | 每隻 `damage_dealt` / `damage_nullified`,然後 `demon_fainted` |
| `TrashSources(pred)` | 雙方上 / 下魔力場符合條件的魔源全部送進所有者的墓地 | 每張 `card_trashed {card, owner, zone}` |
| `TrashTarget()` | 目標魔源或魔裝送進所有者的墓地 | `card_trashed`(魔裝帶 `demon`) |
| `TrashAllEquips()` | 所有魔裝送進所有者的墓地 | 每張 `card_trashed` |
| `ReturnEquip()` | 目標魔裝回所有者手牌 | `equip_returned {card, demon, owner}` |
| `ReturnDemon()` | 目標仲魔疊放的每張卡回各自所有者手牌,魔裝送墓地,傷害清除;不給得點 | `demon_returned {player, demon, cards, trashed}` |
| `DiscardHand()` | `target_player` 的手牌全部送進墓地 | `hand_discarded {player, cards}` |
| `FaintTarget(attribute)` | 目標有同屬性結界時無效;否則氣絕,得點依效果氣絕的既有規則 | `effect_faint {demon, by, attribute}` → `demon_fainted` → `score_gained` |
| `SwapZone()` | 目標備戰區仲魔與其控制者的交戰區仲魔交換,狀態與傷害保留 | `demon_moved {player, demon, zone: battle, swapped}`(與換位指令相同) |
| `Attack(attacker)` | 見下節 | 既有的戰鬥事件 |

- 魔裝離開仲魔(`TrashTarget`、`TrashAllEquips`、`ReturnEquip`)會改變數值:之後對受影響的仲魔跑 `_check_faint`,得點給使用者(沿用「效果使仲魔在戰鬥以外氣絕時,由使用的玩家得到得點」;使自己的仲魔氣絕時無人得分)。
- 卡名比對用完全相符(AGENTS.md)。

### 以降魔發動攻擊

```
_attack(cmd)        一般攻擊:attacker = 交戰區仲魔
       \
        +--> _battle(game, batch, player, attacker, defender_or_None)
       /       宣告 -> 傷害 -> 氣絕 / 反擊(既有邏輯,不含回合結束)
Attack 節點
```

- 把 `_attack` 的戰鬥結算抽成 `_battle`,不含 `battle_ended` 與 `_end_turn`。一般攻擊在 `_battle` 後照舊結束回合。
- 攻擊對象的決定抽成 `_choose_defender`,一般攻擊與カオスブレイク共用。對手場上沒有仲魔卻帶了攻擊對象時改為 `attack.target`(原本忽略該欄位)。
- ローアタック(`OPP_BENCH`):攻擊者是自己交戰區的仲魔,`check` 要求它存在且直立,否則 `spell.no_effect`;被攻擊的是目標。
- カオスブレイク(`OWN_READY_BENCH`):攻擊者是目標。攻擊對象依一般攻擊規則決定:對手交戰區有仲魔就是它(`attack_target` 只能省略或等於它);交戰區空著、備戰區有仲魔時,`attack_target` 必須是其中一隻;對手場上沒有仲魔就直接攻擊。不合法的 `attack_target` 拋 `attack.target`。
- 結算順序:付費 → 從手牌移除 → `spell_cast` → 降魔進墓地 → `_battle` → `battle_ended` → 回合結束。其他降魔仍在效果結算後才進墓地。攻擊方在戰鬥中達到 20 分時遊戲結束,不再進回合結束。
- 使用降魔的引擎在節點跑完後看 `ctx["attacked"]` 決定是否結束回合,所以 Attack 節點只設旗標,不直接呼叫 `_end_turn`。效果含 Attack 節點時,引擎在執行節點之前就把降魔放進墓地。
- `legal_commands`:カオスブレイク對每隻可攻擊的備戰區仲魔 × 每個合法 `attack_target`(沒有選擇時不帶)列一個指令。

### 前端

- 選擇對象的發光從 `.demon[data-uid]` 擴大到所有帶 `data-uid` 的元素(魔源、魔裝小卡圖);魔力戰士以墊上的得點區(`data-player`)為點選對象。
- カオスブレイク:選了「使用」後先選攻擊者;同一個攻擊者有多個 `attack_target` 時再進入第二次選擇。選擇狀態記成「剩下的候選指令 + 下一個要比對的欄位」,每點一次就縮小候選,只剩一個時送出。
- 沒有目標的降魔(全體效果)仍是選單一項直接送出。
- 行動記錄:連續的 `card_trashed`(全體送墓)每位魔力戰士合成一行,列出張數與卡名統計;動畫也把它們同時演出。
- 以降魔發動的攻擊:目標發光後,降魔先從中央飛進墓地,再演出攻擊衝撞與戰鬥(使用者要求)。引擎的結算順序與演出一致(先進墓地再戰鬥)。
- 記錄:`card_trashed`「〈卡〉 被送進墓地」、`hand_discarded`「玩家 N 捨掉全部手牌(M 張)」、`demon_returned`「〈仲魔〉 回到手牌」、`equip_returned`「〈魔裝〉 回到 〈所有者〉 的手牌」、`effect_faint`「〈仲魔〉 因 〈來源〉 氣絕」。
- 動畫:`card_trashed` 與 `hand_discarded` 在舊盤面上把卡飛進墓地(同氣絕);`demon_returned` 與 `equip_returned` 靠重繪後的 FLIP 從場上移到手牌;`effect_faint` 目標發光後接既有的氣絕演出;全體傷害依事件逐隻演出。

### 資料轉錄

照既有流程:agent 看卡圖轉錄,讀不準寫 `review_notes`、`verified: false`,使用者以 `build/card_review.html` 抽查。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 「破壊する」(裁きの勾玉)視為送進所有者的墓地 | Project Decision(使用者 2026-11-19) | 說明書沒有定義「破壊」;同批的勾玉都寫「トラッシュに送る」 |
| 指定魔源時上、下魔力場都可以選,雙方皆可 | Project Decision(使用者 2026-11-19) | 效果文「好きな魔源」沒有限定 |
| 仲魔回手牌時,疊放的每張卡回各自所有者的手牌,魔裝送墓地,傷害清除,不給得點 | Project Decision(使用者 2026-11-19) | 效果文只寫「カード所有者の手札に戻す」;魔裝不是那隻仲魔的卡 |
| ムドラ「闇のダメージで気絶させる」:有【結界闇】的仲魔不受影響;氣絕時得點給使用者 | Project Decision(使用者 2026-11-19) | 效果以闇屬性傷害表現;卡上沒有「得点にはならない」 |
| 沒有東西可以作用時不能使用(`spell.no_effect`):手牌為 0 的玩家、沒有魔裝、沒有符合的魔源、場上沒有仲魔 | Project Decision(使用者 2026-11-19) | 比照ディア「沒有作用的目標不能選」 |
| サークルストーン 只能用在交戰區與備戰區都有仲魔的一方;備戰區有兩隻時由使用者選 | Project Decision(使用者 2026-11-19) | 使用者決定 |
| ローアタック / カオスブレイク 要有能攻擊的仲魔與攻擊對象才能使用,使用後直接進入戰鬥,結算後回合結束 | Project Decision(使用者 2026-11-19) | 使用者決定 |
| 發動攻擊的降魔先進墓地再戰鬥(其他降魔仍在效果結算後進墓地) | Project Decision(使用者 2026-11-20) | 使用者決定;演出與規則一致 |
| ローアタック 的攻擊者是自己交戰區直立的仲魔,被攻擊的仲魔照常反擊 | Inferred | 效果文只放寬攻擊對象;攻擊者與反擊沿用一般戰鬥 |
| カオスブレイク 的攻擊對象依一般攻擊規則決定(對手交戰區優先,空著時選備戰區,都沒有時直接攻擊) | Inferred | 效果文只改變攻擊者 |
| 全體傷害先全部造成傷害,再一起判定氣絕 | Inferred | 「全部の仲魔に…与える」是同一個效果;逐隻判定會讓順序影響結果 |
| 魔裝離開使仲魔氣絕時,得點給使用者 | Inferred | 沿用「效果使仲魔在戰鬥以外氣絕時,由使用的玩家得到得點」 |
| ゼブル的魔法也會把剛付費移到下魔力場的魔源送墓地 | Inferred | 「自分を含め全部の魔源」;付費在結算之前 |

## Risks / Trade-offs

- [20 張轉錄可能讀錯] → `verified: false` + 使用者抽查,抽查修正後同步測試。
- [拆出 `_battle` 可能改變一般攻擊的事件順序] → 既有戰鬥測試全部保留,並比對一般攻擊的事件序列不變。
- [`legal_commands` 指令數增加(魔源目標可能多達十幾張)] → 自我對戰測試以時間上限把關。

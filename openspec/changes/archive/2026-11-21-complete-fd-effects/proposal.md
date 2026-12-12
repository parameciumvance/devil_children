## Why

降魔殿 FD-001–163 還有 61 張沒有收錄,缺的是擲骰、結算中途詢問玩家、回合內的加減值、戰鬥中的必殺與封魔的翻開時機。這些機制彼此相關(封魔與必殺都要在結算中途停下來問人),一起做才能定出一致的結算模型。使用者 2026-11-21 指示把 163 張卡做完,需要決議的地方先由 agent 判斷並集中記錄。

## What Changes

- 轉錄剩下的 61 張卡到 `data/cards.json`(102 → 163 張,`verified: false`)。
- 引擎改成「結算堆疊」:行動把框架推上堆疊,需要玩家回答時停在 `pending`,由被問的玩家以新的 `choose` 指令回答後繼續。
- 擲骰(伺服器擲、`dice_rolled` 事件、金手指可指定點數)。
- 回合內的加減值(攻擊力 / HP、ランド的全場效果),回合結束時消失;因此氣絕不給得點。
- 中途的選擇:選手牌 / 墓地的卡、選數量、選仲魔、選區域。
- 交涉(搶對手的仲魔)與合體改以降魔使用;**BREAKING**:移除原本一律拒絕的 `negotiate` / `fusion` 指令。
- 魔裝的持續效果(ネクロマ、パララマ、ジバブー)。
- 【必殺】:戰鬥中問控制者要不要用(攻擊方與反擊方)。
- 封魔的翻開:對手回合進行中的每個行動宣告之後、以及攻擊宣告之後,問有封魔可用的一方。
- 對戰畫面:選擇面板、骰子與新事件的記錄與演出、金手指指定骰子。
- 需要使用者確認的解讀集中在 `docs/pending-decisions.md`。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`:結算堆疊、`pending` 與 `choose`、封魔的回應時機、戰鬥中的必殺、回合開始的效果與回合結束的效果消失、擲骰。
- `card-effects`:61 張卡的效果。
- `battle-api`:快照的 `pending`、`lands` 與仲魔的新欄位;`pending` 與 `hand_revealed` 的視角過濾。
- `battle-ui`:等待中的選擇、新事件的記錄與演出。
- `local-test-mode`:金手指 `set_dice`。

## Impact

- 資料:`data/cards.json` 163 張;卡圖由 `tools/sync_card_images.py` 同步。
- 引擎:`engine.py` 改寫成框架式結算;`state.py` 新增 `stack`、`pending`、`lands`、`dice_queue`、仲魔的 `mods` / `temp`;`effects/` 新增節點、`SEALS`、`FINISHERS`、`TURN_START`、`EQUIP_FLAGS`。
- API:新指令 `choose`;新事件 `dice_rolled`、`demon_trashed`、`demon_taken`、`stat_modified`、`attack_set`、`land_set`、`effects_expired`、`hand_revealed`、`cards_retrieved`、`counters_moved`、`effect_fizzled`、`seal_flipped`、`spell_nullified`、`battle_nullified`、`battle_cancelled`、`finisher_used`。
- 前端:`app.js` 的選擇面板與記錄、`anim.js` 的事件對應表、`style.css`。

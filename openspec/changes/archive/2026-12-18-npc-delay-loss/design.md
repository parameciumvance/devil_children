## Context

- `choose_command`:對每個合法指令在複本上試跑(`_value`),收尾(攻擊 / 結束回合)後由 `_after_reply` 推演對手最不利於 NPC 的一次收尾,再加 NPC 下一次最好的攻擊;以 `evaluate` 比較。
- `evaluate`:對局結束時是 ±WIN(1,000,000),否則是得點、手牌、魔源、場面的加權和(數百到數千)。
- 同分時取清單的第一個(`max` 的行為);`legal_commands` 中攻擊排在 `end_turn` 前面。
- 必輸的判斷:`base <= -WIN`(最好的收尾也是輸)時進 `_keep_playing`。

動機見 proposal.md。

## Goals / Non-Goals

**Goals:** 必輸時不提早送出勝利;能當場贏時就贏;其他決策不變。

**Non-Goals:** 更深的推演、難度分級、調整盤面評估的其他權重。

## Decisions

### D1. 推演中的勝負依遠近打折

`LATER = 0.9`。`_after_reply` 中:

- 對手的收尾讓對局結束:`evaluate(s) × LATER`。
- 之後 NPC 的攻擊讓對局結束:`evaluate(s2) × LATER²`。
- 沒有結束時的評估值不變(遠小於 0.81 × WIN,所以勝負仍然壓過盤面)。

NPC 自己這回合內(`_project` 中收尾當下)決定的勝負仍是 ±WIN。理由:輸得越晚,真人對手越可能失誤;贏得越早越確定。只在 `_after_reply` 打折,改動最小,評估函式本身不變(`test_evaluate_*` 不受影響)。

### D2. 必輸的判斷

`base <= -WIN` 改成 `base <= -WIN * LATER ** 2`:最好的收尾推演成輸(不論遠近)都算必輸,`_keep_playing` 的行為不變。

## Risks / Trade-offs

- 打折讓原本同分的走法有了先後,NPC 在必輸 / 必勝局面的選擇會改變;自我對戰的勝率測試與「能打完整局」要照常通過。

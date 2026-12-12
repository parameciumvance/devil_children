# local-test-mode Design

## 實作

- `src/devil/api/debug.py` 的 `apply(game, op)` 直接修改 `Game`,成功時在 `game.log` 附加一筆 `debug_edit`(含操作內容);不經引擎的 `submit`。
- 驗證全部在修改之前,失敗時拋 `RoomError`,狀態不變。錯誤碼:`debug.forbidden`(非本機房,403)、`debug.bad_op` / `debug.bad_card` / `debug.bad_target` / `debug.bad_value`(422)、`game.over`(409)。
- 新卡的 uid 取目前最大 uid + 1,所有者為指定玩家,登記到 `game.cards`;不放進牌組。
- `set_dice` 把點數清單放進 `state.dice_queue`;引擎擲骰時先取這裡的值,用完後恢復亂數。
- 介面:對戰畫面的「金手指」面板,選玩家後以卡號或卡名搜尋加進手牌、加紅 / 藍 / 金魔源、設定得點、指定接下來的骰子點數;點選場上仲魔後可設定傷害。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 金手指只做加卡進手牌、加魔源、調得點與傷害,不能直接把仲魔擺上場 | Project Decision(使用者 2026-11-17) | 足以湊出大部分測試場面,實作與狀態一致性都單純 |
| 得點限 0–19、傷害限 0 到 HP − 1 | Project Decision(使用者 2026-11-17 採納) | 金手指不經引擎的結算路徑;氣絕與勝利必須由正常指令觸發,避免出現引擎不會產生的狀態 |
| 可以指定接下來的骰子點數(1–20 個) | Pending Confirmation(agent 2026-11-21) | 擲骰卡的成功 / 失敗分支要能在畫面上重現;見 `docs/pending-decisions.md` C3 |
| 金手指不經 `submit`,也不檢查回合與付費 | Project Decision(使用者 2026-11-17 採納) | 它刻意繞過規則;混進指令路徑會讓「非法指令狀態不變」的保證變複雜 |

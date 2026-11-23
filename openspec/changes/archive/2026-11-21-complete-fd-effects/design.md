## Context

到 add-effects-batch-a 為止,一個指令在 `submit` 內一口氣結算完。剩下的卡需要在結算中途停下來:擲骰後選數量、被捨牌的一方選牌、戰鬥中問要不要用必殺、對手行動後問要不要翻開封魔。效果節點的 `ctx` 一開始就設計成可序列化的 dict,為的就是這一步。

## Goals / Non-Goals

**Goals**
- FD 163 張全部可用(`implemented`)。
- 一套機制同時處理「效果中途的選擇」「封魔的回應」「必殺」。
- 既有指令與事件的行為不變(既有測試不改斷言)。

**Non-Goals**
- 線上房、NPC、牌組構築(之後的 change)。
- FC 與後續系列的卡。

## Decisions

### 結算堆疊與 pending

- `GameState.stack` 是框架(dict)的清單,`_run` 反覆處理最上面的框架,直到堆疊清空、對局結束或 `GameState.pending` 被設定。
- 框架種類:`spell`、`magic`、`seal`(效果,帶 `index` 與 `ctx`)、`window`(封魔的回應時機)、`battle`、`attack_end`、`end_turn`、`faint_check`。
- `pending` 是要問的問題:`{kind, player, ...}`。`kind`:`cards`(candidates、min、max、zone)、`count`(min、max)、`demon`(candidates)、`zone`(options)、`option`(options;必殺)、`seal`(selections)。回答寫進最上面框架的 `ctx[key]`(效果節點問的)或 `answer`(框架自己問的)。
- 效果節點的 `run` 回傳 `None`(結算完)、dict(要問的問題;答案寫進 `ctx` 後重跑同一步)或 `PUSHED`(已推上戰鬥框架)。
- 替代方案:把所有選擇都放進發動指令的欄位。捨手牌的組合是指數成長、擲骰後才知道上限、要問的是另一位玩家,這三種都做不到,所以不採用。既有的 `target` / `target_player` / `attack_target` 仍然在發動時指定。

### 封魔的回應時機

- 每個行動在「宣告之後、結算之前」開一個 `window` 框架;戰鬥在攻擊宣告之後開,依序問被攻擊方、攻擊方。
- 封魔在 `SEALS` 登記 `Effect(target, steps, triggers)`;只有該封魔在這個時機有合法用法時才問(`_seal_selections`)。
- 翻開:封魔進墓地、推上 `seal` 框架結算;它的節點可以改動底下的框架(`spell.nullified`、`battle.smoke`、`battle.defender`)。
- 回應結束後,原本的效果在結算前再 `check` 一次,不能作用時發 `effect_fizzled`。

### 戰鬥

`battle` 框架的階段:宣告 → 回應時機 → 攻擊方的必殺 → 傷害 → 反擊方的必殺 → 反擊。必殺在 `FINISHERS` 登記,提供 `usable(game, me, other, role)` 與 `apply(...)`;戰鬥結束時清掉 `until: battle` 的加減值。

### 加減值

`Demon.mods` 是 `{attack?, hp?, attack_set?, until}` 的清單;`GameState.lands` 是本回合生效的ランド屬性。`attack_of` / `hp_of` / `barrier_of` 計入它們。回合結束時清除,再檢查氣絕(不給得點)。

### 行為決定

全部的解讀與理由集中在 `docs/pending-decisions.md`(C–J 節),狀態都是 `Pending Confirmation`;歸檔時摘要寫進各 capability 的 design.md。

## Risks / Trade-offs

- [每個行動都可能停下來問對手] → 只在封魔有合法用法時才問,並提供「本回合不再詢問」。
- [回應時機會洩漏封魔的種類] → 記在 pending-decisions I2 / J3,等使用者決定。
- [`legal_commands` 不再能窮舉「選卡」] → 上限 60 種,完整選法由 `pending` 提供;NPC 與自我對戰用列出的前幾種即可。
- [引擎改寫範圍大] → 既有 190 個測試不改斷言全數通過;新增 163 張混用的隨機自我對戰 300 局。

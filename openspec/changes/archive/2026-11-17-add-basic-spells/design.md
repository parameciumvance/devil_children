## Context

引擎(見 `openspec/specs/game-engine/design.md`)目前沒有效果系統,`cast_spell` 一律回 `effect.unsupported`。gash_card_battle 最後發展成「效果樹」(該專案的 `effect-tree/design.md`):效果是以卡號登記的 frozen dataclass 節點,停下時只存續體(`effect_id`、`path`、`ctx`),不存閉包。本批不需要停點,但資料形狀一開始就與這個方向相容。

## Goals / Non-Goals

**Goals:**
- 建立效果登記表與節點的形狀;之後加同類降魔只需要登記資料。
- 降魔的目標在出牌時選好(指令參數),結算中沒有中途決策。

**Non-Goals:**
- 結算中途詢問玩家(`pending`)、續體、擲骰,以及戰鬥中的必殺 / 封魔時機:本批沒有需要它們的卡,等第一批需要的卡一起做。
- 「回合結束時消失」的持續效果(本批沒有持續效果)。

## Decisions

### 模組

```
src/devil/engine/effects/
  nodes.py      效果節點(frozen dataclass):Damage(attribute, amount)、RemoveCounters(count)
                每個節點實作 check(game, ctx)(不能用時拋 IllegalCommand)與 run(game, batch, ctx)
  registry.py   SPELLS: dict[卡號, SpellEffect(target, steps)]
  cards.py      本批的登記(依卡號排序)
```

- `SpellEffect.target` 描述目標範圍。本批只有 `ANY_DEMON`(雙方交戰區、備戰區的任一仲魔);之後「自己的仲魔」「對手備戰區」等再新增範圍。
- `ctx` 是一般 dict(`player`、`source` = 降魔 uid、`target` = 仲魔 uid),可以 JSON 序列化,之後可直接存成續體。
- 節點不含卡號;卡片專屬的資料(屬性、點數)放在節點欄位。

### `cast_spell` 的結算順序

```
檢查:卡在手牌 -> 是降魔 -> 已登記(否則 effect.unsupported)
    -> 目標是場上仲魔(target.invalid)-> 各節點的 check(例如 spell.no_effect)
付費 -> 從手牌移除 -> 發出 spell_cast -> 依序執行節點 -> 降魔送進所有者的墓地
```

- 所有檢查都在付費之前。失敗時 `submit` 的快照本來就會還原狀態,但先檢查可以讓錯誤碼的優先順序固定:付不起且目標不合法時,回 `target.invalid`。
- 降魔在效果結算後才進墓地,與「用完進墓地」的時序一致。
- `legal_commands`:手牌中已登記、`auto_payment` 付得起的降魔,對每個通過 `check` 的場上仲魔列出一個指令。

### 傷害與氣絕

- `Damage` 先看目標的結界:`barrier_of(target) == attribute` 時發出 `damage_nullified {demon, by: 降魔 uid, barrier}`,不造成傷害。
- 否則加上傷害並發出 `damage_dealt`(新增 `attribute`;`by` 是降魔 uid)。接著沿用既有的 `_check_faint(game, batch, target, cause=player)`:得點給使用者,讓自己的仲魔氣絕時沒有人得分(既有的 game-engine Project Decision)。
- 戰鬥的 `damage_dealt` 也加上 `attribute`(攻擊仲魔的屬性),前端可以一致處理。
- `RemoveCounters(1)`:傷害 −10,最低 0;`check` 在傷害為 0 時拋 `spell.no_effect`。發出 `damage_removed {player, demon, amount, total}`。

### 前端

- 手牌的降魔沿用同一套流程:從 `legal` 篩出 `card == uid` 的 `cast_spell`,每個目標一個選單項目「對 ○○ 使用(玩家 N,交戰區 / 備戰區)」。
- 行動記錄加入三種新事件的說明;`damage_dealt` 顯示屬性(例如「受到 10 點熱傷害」)。
- 卡片詳細的「此卡效果尚未支援」改為依 `/api/cards` 的 `implemented` 欄位判斷,前端不自己維護清單。`implemented` 由引擎的 `effects.is_implemented(card)` 決定:
  - 魔源:true。
  - 仲魔:沒有特殊能力或能力是結界時 true;魔法 / 必殺 false。
  - 魔裝:true(目前收錄的魔裝效果文都只有數值加減;之後收錄帶其他效果的魔裝時,必須登記效果或列入未實作)。
  - 降魔:有登記時 true。
  - 封魔:false(只能放置,發動尚未實作)。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 一個傷害標示 = 10 點傷害 | Project Decision(使用者 2026-11-17) | 說明書沒有定義;卡面攻擊力、HP 與降魔傷害都是 10 的倍數 |
| 對沒有傷害的仲魔使用ディア是非法指令(`spell.no_effect`) | Project Decision(使用者 2026-11-17) | 使用者選擇禁止對沒有效果的目標使用 |
| 「好きな仲魔」可以選雙方的交戰區或備戰區仲魔 | Inferred | 效果文沒有限定 |
| 可以對有同屬性結界的仲魔使用傷害降魔:照付費用、進墓地,傷害被無效 | Inferred | 結界效果文「熱の攻撃、魔法、ダメージを無効にする」把無效寫成結果;攻擊有結界的仲魔也可以宣告。這和ディア「沒有東西可取下」不同,是由目標的能力決定的 |
| 降魔傷害的屬性看效果文寫的屬性 | Inferred | 效果文明寫「熱のダメージ」;左下圖示是卡片本身的屬性,本批兩者一致 |
| 降魔在效果結算後才進墓地 | Inferred | 說明書「用完進墓地」;本批的結果看不出順序,但之後與墓地有關的效果會受影響 |

## Risks / Trade-offs

- [節點介面(`check` / `run`)加入停點時可能不夠] → 本批讓 `ctx` 可序列化、不存閉包,之後只需要加 `path` / 續體的執行迴圈,節點本身不用改。
- [`implemented` 欄位讓卡片 API 依賴引擎登記表] → 正是目的:「效果有沒有實作」只有一個來源。

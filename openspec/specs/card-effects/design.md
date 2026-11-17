# card-effects Design

## 結構

```
src/devil/engine/effects/
  nodes.py      效果節點(frozen dataclass,不含卡號):Damage(attribute, amount)、RemoveCounters(count)
  registry.py   SPELLS: dict[卡號, SpellEffect(target, steps)]、目標範圍常數、is_implemented(card)
  cards.py      逐卡登記(依卡號排序,每條附日文效果文)
```

- 每個節點實作 `check(game, ctx)`(不能用時拋 `IllegalCommand`,在付費之前呼叫)與 `run(game, batch, ctx)`(結算並發出事件)。
- `ctx` 是可 JSON 序列化的 dict:`player`(使用者)、`source`(效果來源的卡 uid)、`target`(目標仲魔 uid)。不存閉包,之後加入結算中途的停點時,可以直接存成續體(方向同 gash_card_battle 的效果樹)。
- `SpellEffect.target` 描述目標範圍。目前只有 `ANY_DEMON`(雙方交戰區、備戰區的任一仲魔);新的範圍(自己的仲魔、對手備戰區等)隨需要的卡加入。
- 新增同類效果的卡只需要在 `cards.py` 登記資料。

## 效果是否已實作

`is_implemented(card)` 是唯一的判斷來源,`/api/cards` 的 `implemented` 欄位與前端的「此卡效果尚未支援」都由它決定:

| 類型 | 判斷 |
|---|---|
| 魔源 | true |
| 仲魔 | 沒有特殊能力或能力是結界時 true;魔法 / 必殺 false |
| 魔裝 | true(目前收錄的魔裝效果都只有數值加減;收錄帶其他效果的魔裝時,必須登記效果或在這裡列為未實作) |
| 降魔 | 有登記時 true |
| 封魔 | false(只能放置,發動尚未實作) |

## 節點行為

- `Damage`:目標的結界與 `attribute` 相同時發出 `damage_nullified {demon, by, barrier}`,不造成傷害;否則累加傷害並發出 `damage_dealt {player, demon, amount, total, by, attribute}`,再以引擎的 `_check_faint` 處理氣絕與得點(得點給 `ctx.player`,自己的仲魔氣絕時沒有人得分)。
- `RemoveCounters`:累積傷害減少 `count × 10`,最低 0,發出 `damage_removed {player, demon, amount, total}`;`check` 在累積傷害為 0 時拋 `spell.no_effect`。

## 尚未支援

結算中途詢問玩家(`GameState.pending`)、擲骰、戰鬥中的必殺 / 封魔時機、持續效果(例如「回合結束時消失」)都還沒有。等第一批需要它們的卡一起加入。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 一個傷害標示 = 10 點傷害 | Project Decision(使用者 2026-11-17) | 說明書沒有定義;卡面攻擊力、HP 與降魔傷害都是 10 的倍數 |
| 對沒有傷害的仲魔使用ディア是非法指令(`spell.no_effect`) | Project Decision(使用者 2026-11-17) | 使用者選擇禁止對沒有效果的目標使用 |
| 「好きな仲魔」可以選雙方的交戰區或備戰區仲魔 | Inferred | 效果文沒有限定 |
| 可以對有同屬性結界的仲魔使用傷害降魔:照付費用、進墓地,傷害被無效 | Inferred | 結界效果文「熱の攻撃、魔法、ダメージを無効にする」把無效寫成結果;攻擊有結界的仲魔也可以宣告。這和ディア「沒有東西可取下」不同,是由目標的能力決定的 |
| 降魔傷害的屬性看效果文寫的屬性 | Inferred | 效果文明寫「熱のダメージ」;左下圖示是卡片本身的屬性,目前實作的卡兩者一致 |
| 降魔在效果結算後才進墓地 | Inferred | 說明書「用完進墓地」;目前的卡看不出順序,但之後與墓地有關的效果會受影響 |

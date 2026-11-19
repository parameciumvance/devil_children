## Context

效果系統見 `openspec/specs/card-effects/design.md`:效果是以卡號登記的 frozen dataclass 節點(`check` / `run`),`ctx` 可序列化;目前只有降魔(`SPELLS`)與 `ANY_DEMON` 目標範圍。仲魔的【魔法】目前一律 `effect.unsupported`。規則整理稿:魔法在自己的回合進行中使用,橫置仲魔並支付卡上費用,交戰區與備戰區都能用;特殊狀態(橫置、沉睡)的仲魔不能使用;「闇屬性仲魔用的魔法就是闇屬性魔法」。

## Goals / Non-Goals

**Goals:**
- 魔法與降魔共用同一套節點與目標範圍;差別只在「來源」(手牌的卡 / 場上的仲魔)與使用代價。
- 新增的卡全部只需要登記資料。

**Non-Goals:**
- 擲骰、持續到回合結束的效果、結算中途詢問玩家(含「取る数は1つでも良い」這類選擇數量)。

## Decisions

### 登記與節點

```
effects/registry.py
  SPELLS: 卡號 -> Effect(target, steps)          (原 SpellEffect 改名 Effect,降魔與魔法共用)
  MAGIC:  仲魔卡號 -> Effect(target, steps)
  目標範圍:ANY_DEMON(雙方任一仲魔)、SELF(使用魔法的仲魔自己)、NONE(沒有目標)
effects/nodes.py
  Damage(attribute, amount)      既有
  RemoveCounters(count | None)   None = 全部
  Draw(count)                    從 ctx.player 的牌堆抽,不足時抽到空為止
  SetStatus(status)              asleep / tapped / ready;目標已經是該狀態時 check 拋 spell.no_effect
```

- `ctx` 新增 `source_kind`(`spell` / `magic`)與 `attribute`(魔法 = 仲魔屬性;降魔 = 卡片屬性)。`ctx.target` 在 SELF 時是使用魔法的仲魔,NONE 時為 null。
- `Draw` 發出既有的 `card_drawn`(每張一個,視角過濾沿用);牌堆空時不發事件。
- `SetStatus` 發出既有的 `demon_status`;前端的轉向動畫與記錄沿用。記錄文字需要區分「效果造成」與「回合開始恢復」,所以事件加 `by`(效果來源 uid;回合開始的沒有 `by`)。

### `use_magic` 的檢查與結算順序

```
demon 是自己場上的仲魔(target.invalid)-> 有魔法(magic.none)-> 已登記(effect.unsupported)
  -> 直立(magic.not_ready)-> 目標合乎範圍(target.invalid)
  -> 目標沒有同屬性結界時,各節點 check(例如 spell.no_effect)
付費(ability.cost)-> magic_used {player, demon, magic, target} -> 仲魔橫置(demon_status, by = 自己)
  -> 目標有【結界(仲魔屬性)】:magic_nullified {demon: 目標, by: 使用者, barrier},不執行節點
  -> 否則依序執行節點
```

- 檢查一律在付費之前(與 `cast_spell` 相同),錯誤碼優先順序固定。
- 先發 `magic_used` 再發橫置的 `demon_status`:動畫先讓使用者發光、浮出魔法名稱,轉向留到重繪後的 FLIP。
- SELF 的魔法可以省略 `target`(視為自己);帶了別的仲魔就是 `target.invalid`。
- 被結界擋下時不跑節點的 `check`:例如水屬性フェアリー對【結界水】且沒有傷害的仲魔用ディア,結果是「被結界擋下」而不是 `spell.no_effect`。理由:結界是目標的能力,先於效果判斷;與「可以對同屬性結界的仲魔使用傷害降魔」的既有決定一致(使用是合法的,結果被無效)。
- 魔法沒有屬性時(仲魔屬性為 null 的情形目前不存在)不受結界影響。
- 先攻首回合的 `first_turn.source_first` 與 `turn.not_yours` 由既有的指令前置檢查處理。

### 結界與降魔的非傷害效果

結界效果文「X の攻撃、魔法、ダメージを無効にする」:降魔不是「魔法」(魔法是仲魔的能力),所以 X 屬性降魔只有「傷害」會被結界擋下;使沉睡、使橫置、取下傷害標示的降魔不受結界影響。本批的ドルミナー、オルゴールルーム、ディアラハン 依卡面屬性實作,轉錄時確認圖示。

### `cast_spell` 的目標

- 沒有目標的降魔(NONE):`target` 必須省略,帶了就 `target.invalid`。
- `legal_commands`:NONE 列一個不帶 `target` 的指令。

### `legal_commands` 的魔法

- 對自己每隻直立、魔法已登記、`auto_payment(ability.cost)` 付得起的仲魔:ANY_DEMON 每個通過檢查的目標一個;SELF 一個(`target` = 自己,通過檢查才列);NONE 一個。目標有同屬性結界時照列(使用合法)。

### `implemented`

`is_implemented`:仲魔有魔法時,魔法已登記才是 true;必殺仍為 false。

### 前端

- 有對象的魔法與降魔採兩步操作(使用者要求):選單只列一項「使用魔法 〈名稱〉」/「使用」,選了之後進入選擇對象狀態——`legal` 中該來源的每個目標加 `.targetable` 發光、上方提示列說明;點發光的仲魔送出對應指令,點其他地方或 Esc 取消。狀態在任何快照更新時清除。沒有對象的魔法與降魔仍是選單一項直接送出。攻擊、魔裝、調和的目標維持原本的選單列舉。
- 記錄:`magic_used`「玩家 N 的 〈仲魔〉 使用魔法 〈名稱〉」、`magic_nullified`「〈目標〉 的結界(X)使 〈仲魔〉 的魔法無效」、`demon_status` 有 `by` 時「〈目標〉 因 〈來源〉 變成沉睡 / 橫置 / 直立」。
- 動畫(`anim.js` 的 `STEPS`):`magic_used` 使用者發光 + 浮出魔法名稱 → 目標發光;`magic_nullified` 沿用結界盾;使用後的橫置由既有的轉向動畫處理。魔法不是出牌,不做中央聚焦。

### 資料轉錄

26 張依既有流程:agent 看卡圖逐欄轉錄(數值、費用、屬性、種族、魔法名與費用、日文效果文),讀不準的寫 `review_notes`,`verified: false`;使用者以 `build/card_review.html` 抽查。效果文與 OCR 不同時以卡圖為準,spec 的效果文表格同步修正。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 魔法的屬性是使用魔法的仲魔的屬性 | Confirmed | 規則整理稿「闇屬性仲魔用的魔法就是闇屬性魔法」 |
| X 屬性仲魔的魔法以【結界X】的仲魔為目標時整個無效(傷害、回復、改變狀態皆是) | Project Decision(使用者 2026-11-18) | 使用者選擇照字面:結界效果文「X の攻撃、魔法、ダメージを無効にする」 |
| 效果抽牌時牌堆不足:抽到空為止,不判負;牌堆空時仍可使用 | Project Decision(使用者 2026-11-18) | 說明書只在回合開始的抽牌規定抽不到就輸 |
| 使直立(縦にする)可以用在剛用過魔法而橫置的仲魔(包括使用者自己以外的任何仲魔) | Project Decision(使用者 2026-11-18) | 使用者確認 |
| 魔法被結界擋下時:費用照付、仲魔照樣橫置,產生 `magic_nullified` | Inferred | 與「對同屬性結界的仲魔使用傷害降魔:照付費用、傷害無效」一致 |
| 降魔的非傷害效果不受結界影響 | Inferred | 結界擋的是「攻撃、魔法、ダメージ」,降魔不是魔法 |
| 改變狀態的效果對已經是該狀態的目標是非法指令(`spell.no_effect`) | Inferred | 沿用ディア「沒有作用的目標不能選」(使用者 2026-11-17 的 Project Decision) |
| 使直立(縦にする)對沉睡的仲魔:可以,直接恢復直立 | Project Decision(使用者 2026-11-18) | 沉睡是「逆位」,效果文「縦にする」沒有說明;使用者決定視為恢復正位 |
| 使橫置(横にする)對沉睡的仲魔:可以,變成橫置(下一個控制者回合開始即恢復直立) | Project Decision(使用者 2026-11-18) | 效果文沒有限制;使用者確認 |
| 使沉睡對橫置的仲魔:可以,變成沉睡 | Inferred | 沉睡比橫置更久,效果文沒有限制 |
| 剛召喚的仲魔當回合可以使用魔法 | Inferred | 沿用「剛召喚的仲魔當回合可以攻擊」(說明書沒有召喚當回合的限制) |

## Risks / Trade-offs

- [26 張轉錄可能讀錯] → 照舊 `verified: false` + 使用者抽查;實作測試以轉錄值為準,抽查修正後同步測試。

## Why

官方網站(megatencard.com)2001 年的 Q&A 存檔有 17 項裁定與目前的做法不同(`docs/pending-decisions.md` M 節)。使用者 2026-11-24 決定:全部照 2001 年官方,必殺維持自動生效。

## What Changes

- 封魔只能在對手的回合翻開;時機改為:對手從手牌使用卡片、使用魔法、宣告結束回合,以及戰鬥的攻擊宣告之後、反擊之前、戰鬥之後進入回合結束之前。換位不再能回應。**BREAKING**(攻擊方不再被詢問)
- 召喚、調和、魔裝改成「先回應、後出場」:回應期間那張卡還不在場上。調和或魔裝的對象在回應中離場時,可以改成召喚 / 改裝別隻,或放棄。**BREAKING**(事件順序改變,新增 `card_played`)
- 降魔與魔法的對象在回應中離場時,可以改選對象或放棄(新增 `retarget` 選擇與 `effect_retargeted`)。
- 先擲骰的效果在擲骰之後才選對象:使用時不指定對象。**BREAKING**(`cast_spell` / `use_magic` / 封魔的 `choose` 對這些卡不再帶 `target`)
- スモークボム可以在反擊之前或戰鬥之後翻開,把盤面還原到戰鬥結算之前;戰鬥的得點因此等到戰鬥後的回應時機結束才判定勝負。
- フェンリル、ドッペルゲンガー的必殺改為加算(魔裝照算);ミイラ / ナイトメア的必殺在攻擊被結界擋下時無效;全體魔法不影響有同屬性結界的仲魔;攻擊力逐步加減、每步最低 0。
- 起手沒有魔源可以重抽一次;キャッシュバンク可以拿回付費用的マッカ;合體可以放棄;不是封魔的卡可以蓋在封魔區。
- 不改:必殺維持自動生效(使用者決定);「效果抽牌抽不到就輸」只是推論,維持現狀。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`: 開局(起手重抽)、召喚與換位、調和、魔裝、封魔的放置、戰鬥、得點與勝負、中途的選擇、擲骰、封魔的翻開
- `card-effects`: 擲骰的降魔與魔法、交涉、合體、從墓地取回、回合內的加減值、必殺的效果、封魔的效果
- `battle-api`: 對局快照(`playing`、新的 pending 種類)
- `battle-ui`: 等待中的選擇、依合法指令操作
- `npc-opponent`: 基本戰術(起手重抽)

## Impact

- `src/devil/engine/engine.py`、`state.py`、`effects/nodes.py`、`effects/registry.py`、`effects/cards.py`
- `src/devil/api/views.py`、`src/devil/npc/__init__.py`、`frontend/app.js`
- 測試:新增 `tests/test_official_rulings.py`,改寫擲骰類與封魔類的既有測試

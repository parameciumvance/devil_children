## Why

調和的仲魔的能力原本以最底下那張為準(pending-decisions H8)。官方 2003 年的 FAQ 明講同名不同版本可以調和、屬性、種族、召喚費用、特殊能力只看最上面那張。FD 內同名卡內容相同所以現在沒有差別,但收 FC 之後(同名卡有不同版本)就會算錯。使用者 2026-12-09 決定照裁定。

## What Changes

- 場上仲魔的屬性、特殊能力(魔法、必殺、結界、回合開始的效果)、合體時的召喚費用,改以疊放的最上面(最後疊上)那張為準;攻擊力、HP、得點維持相加。
- 畫面:調和的仲魔顯示最上面那張的卡圖;右側資料與魔法名稱以最上面那張為準。
- 不改:仲魔的識別(`uid` 仍是最先召喚的那張)、調和的費用(本來就是後出那張的費用加白 1)。
- `docs/pending-decisions.md` H8 改為已決定。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`: 「調和」加入最上面那張為準的規則。
- `battle-ui`: 「盤面呈現」調和仲魔的卡圖與資料。

## Impact

- `src/devil/engine/state.py`(`Game.face`)、`engine.py`、`effects/nodes.py`、`src/devil/api/views.py`、`frontend/app.js`。
- 測試:`tests/test_harmonize_top_card.py`(以測試專用的同名異版卡)。
- 現有 163 張卡的對局結果不變。

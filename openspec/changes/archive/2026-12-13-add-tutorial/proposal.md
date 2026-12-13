## Why

玩家回饋(使用者 2026-12-13 轉達)建議優先改善新手引導:規則頁看得到規則,但沒有地方可以邊做邊學。另外使用者指出(2026-12-13)自己的封魔是蓋著的,畫面卻正面顯示,應該顯示牌背加小圖提示。

## What Changes

- 首頁新增「教學」:一場固定局面的短局,玩家先攻,從 11 比 18 開始,23 步學會放魔源、召喚、攻擊與直接得點、反擊、備戰區與換位、看預測、結界、魔裝、封魔、降魔,最後得到 20 點獲勝。
- 每一步只接受指定的操作,要點的卡會發光;做別的操作不會送出,只提示該做什麼。隨時可以離開。
- 看得到內容的封魔改成顯示卡背,角落加小圓圖(卡圖上半的圖案)提示是哪一張(所有模式)。

## Capabilities

### New Capabilities

- `tutorial`: 教學對局的局面、步驟、鎖定與對手的劇本,以及教學的畫面。

### Modified Capabilities

- `battle-api`: 教學房(建立、快照的 `tutorial`、下一步)。
- `battle-ui`: 封魔以卡背加小圓圖顯示。

## Impact

- `src/devil/tutorial.py`(新)、`src/devil/api/app.py`、`src/devil/api/rooms.py`、`frontend/tutorial.js`(新)、`frontend/app.js`、`frontend/index.html`、`frontend/style.css`、`frontend/i18n/*.json`、`tests/`。規則引擎與其他模式的指令不變。

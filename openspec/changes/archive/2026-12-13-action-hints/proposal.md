## Why

玩家回饋(使用者 2026-12-13 轉達):點了不能出的卡沒有任何反應,新手不知道是魔源不足還是場上滿了;攻擊前也看不出結果,曾經攻擊後被結界擋下、又被反擊到氣絕,讓對手得點獲勝。

## What Changes

- 點手牌或自己的仲魔時,現在不能做的動作也列在選單裡,灰色、不可按,附上原因。費用不夠只寫「魔源不足」,不寫缺幾點(使用者 2026-12-13 決定)。
- 攻擊的選單項目下面顯示這次戰鬥的預測:造成的傷害、反擊的傷害、誰會氣絕、雙方得點、會不會分出勝負。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`: 提供不能做的動作的原因、攻擊的預測。
- `battle-api`: 快照附上 `blocked` 與 `forecasts`。
- `battle-ui`: 顯示不能做的原因與攻擊的預測。

## Impact

- `src/devil/engine/hints.py`(新)、`src/devil/api/views.py`、`frontend/app.js`、`frontend/style.css`、`frontend/i18n/*.json`、`tests/`。既有指令的行為不變。

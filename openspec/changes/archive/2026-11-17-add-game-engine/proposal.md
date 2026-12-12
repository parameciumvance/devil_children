## Why

本機雙方操作、線上對戰與 NPC 都需要一個能完整裁決一局的規則引擎。卡片資料(`add-card-data`)已經有了,先做不含卡片效果的引擎,讓香草仲魔、結界仲魔與魔裝的預組能打完一局,效果系統之後再接上。

## What Changes

- 新增純 Python 規則引擎 `src/devil/engine/`:`new_game()` 建立對局、`submit(game, command)` 執行指令並回傳事件、非法指令拋 `IllegalCommand(code)`、`awaited_player()` 查詢等待誰。
- 規則涵蓋:開局(洗牌、各抽 7 張、決定先攻)、回合四階段(回合開始 / 回合進行 / 戰鬥 / 回合結束)、先攻首回合限制、魔源的放置與付費(紅 / 藍 / 白、金幣)、召喚、調和、交戰區與備戰區換位、魔裝(數值加減)、封魔的放置、戰鬥(攻擊、反擊、攻擊備戰區、直接得分)、結界對攻擊的無效、傷害累積與氣絕、得點與勝負(20 分、牌堆抽完)、沉睡 / 橫置的回復。
- 不含:降魔、仲魔的魔法與必殺、封魔的發動、合體、交涉(都需要效果系統,下一個 change)。這些卡在本 change 中不能使用,指令會被拒絕並回傳明確的錯誤碼。

## Capabilities

### New Capabilities

- `game-engine`:規則引擎的指令、狀態與規則裁決。

### Modified Capabilities

(無)

## Impact

- 新增 `src/devil/engine/`、`tests/test_engine_*.py`。
- 使用 `devil.cards` 的 `CardDef` 與 `Deck`。

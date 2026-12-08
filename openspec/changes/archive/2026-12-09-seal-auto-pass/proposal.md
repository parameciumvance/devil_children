## Why

封魔的詢問原本只在「蓋著的封魔這個時機能翻開」時出現(pending-decisions I2),對手因此能從「你被問了」推知蓋的是什麼;另有「本回合不再詢問」(I3)。使用者 2026-12-09 決定改成參考 gash_card_battle 的自動 pass:每個時機都問,不能用的時機由畫面倒數 3 秒自動 pass,開關預設開;「本回合不再詢問」拿掉。

## What Changes

- 引擎新增對局設定 `seal_ask_always`:開啟時,封魔區有蓋著的卡(含不是封魔的卡)的玩家在每個回應時機都被詢問;沒有合法用法時 `selections` 是空的,只能回答不翻開。
- 線上房開啟這個設定;本機房與 NPC 房不開(agent 的判斷,見 design.md)。
- **BREAKING** 移除「本回合不再詢問」:`choose` 的 `skip_turn` 不再有作用,`PlayerState.seal_skip_turn` 移除,畫面拿掉按鈕。
- 線上房的頂列加「封魔不能用時自動 pass」開關(預設開,記在瀏覽器);不能翻開的詢問倒數 3 秒自動回答不翻開,查看卡片時暫停。
- 修正:線上房收到沒有事件、但等待的人已改變的推送時,畫面沒有更新(不翻開封魔之後沒有東西要結算時會卡在詢問畫面;原本就有,這次因為詢問變多而必須修)。
- `docs/pending-decisions.md`:I2、I3 改為新做法;H7、I4、I6(攻擊對象離場)、M17、調和對象被打倒、「好きなマスター1人」擲骰後選,標為使用者 2026-12-09 確認維持;修正 H8 在 M 節被列為「與官方一致」的錯誤(H8 另開 change `harmonize-top-card`)。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `game-engine`: 「封魔的翻開」加入每個時機都詢問的設定、移除本回合不再詢問;「中途的選擇」的 `seal` 回答。
- `battle-ui`: 新增「封魔的自動 pass」;「等待中的選擇」的封魔面板;「線上對戰」沒有事件的狀態更新。
- `online-room`: 線上房開啟每個時機都詢問。

## Impact

- `src/devil/engine/engine.py`、`state.py`、`src/devil/npc/simulate.py`、`src/devil/api/app.py`。
- `frontend/app.js`、`index.html`、`style.css`。
- 測試:`tests/test_engine_seals_finishers.py`、`tests/test_api_online.py`。

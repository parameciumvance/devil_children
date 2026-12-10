## Why

卡表只有 FD 163 張。使用者 2026-12-09 要求加入「魔伝復活」的 42 張(FC-001–042):卡片資料與效果一起做,避免構築器裡出現放得進牌組卻沒有效果的卡。

## What Changes

- `data/cards.json` 加入 FC-001–042(由卡圖轉錄,與官方卡表比對),卡表變成 205 張。
- 42 張全部登記效果。28 張沿用既有的效果節點;其餘帶進五個新機制:
  - **魔法產生的魔力**(とけいウサギ、バハン):留在魔力池,先抵下一次付費,做了需要費用的行動或回合結束就消失。
  - **由控制者決定次數的必殺**(オニ):攻擊時問要放幾個傷害標示(0 = 不使用)。必殺「一律自動生效」的規定加上這個例外。
  - **回合開始時要選數量的效果**(セイレーン):回合開始的效果可以產生等待中的選擇,結算完才抽牌。
  - **魔裝給的橫置效果**(マジックの御香):`use_magic` 多一個 `equip` 欄位。
  - **送自己的仲魔進墓地當代價**(ジバク)。
- **攻擊方在回應中變成橫置或沉睡**(コールドスリープ使這個狀況第一次會發生):攻擊不進行,被攻擊的仲魔照樣反擊(官方 Q&A)。原本引擎不檢查,攻擊會照打。
- 快照多 `pool`;畫面顯示魔力池、魔裝效果的選單項目、オニ的次數提示。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 收錄範圍加入 FC;同名卡跨卡號累計。
- `card-effects`: FC 各卡的效果;新的效果種類。
- `game-engine`: 付費(魔力池)、回合開始(可以有選擇)、必殺(オニ的例外)、魔法(魔裝給的效果)、戰鬥(攻擊方不能攻擊時)。
- `battle-api`: 快照的 `pool`;`implemented` 的範圍含 FC。
- `npc-opponent`: 互打的卡池含 FC(敘述更新,行為不變)。
- `battle-ui`: 魔力池、魔裝效果、必殺次數的呈現。

## Impact

- `data/cards.json`;`src/devil/engine/`(`state.py`、`payment.py`、`engine.py`、`effects/`);`src/devil/api/views.py`;`src/devil/npc/simulate.py`;`frontend/app.js`、`frontend/anim.js`。
- 測試:`tests/test_fc_cards.py`;`tests/test_api.py`、`tests/test_engine_turns.py` 的卡表範圍。
- 25 張 FC 卡還要使用者以 `tools/card_review_server.py` 對照卡圖核對(7 張逐張、18 張屬性圖示);核對前它們是 `verified: false`,但可以放進牌組。(使用者已於 2026-12-10 核對完。)
- FD 的對局只有一處會不同:攻擊方在回應中變成橫置或沉睡。FD 內沒有能在回應時機造成這個狀況的卡。

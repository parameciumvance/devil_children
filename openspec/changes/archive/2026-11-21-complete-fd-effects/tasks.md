## 1. 卡片資料

- [x] 1.1 看卡圖轉錄 61 張到 `data/cards.json`(163 張),讀不準的寫 `review_notes`;`tools/sync_card_images.py` 同步卡圖

## 2. 引擎

- [x] 2.1 `state.py`:`stack`、`pending`、`lands`、`dice_queue`、`Demon.mods` / `temp`、`Game.roll`;數值計算計入加減值與ランド
- [x] 2.2 `engine.py`:框架式結算(`_run`、`FRAMES`)、`choose` 指令與 `_pending_commands`、封魔的回應時機、戰鬥框架與必殺、回合開始的效果、回合結束的效果消失
- [x] 2.3 `effects/nodes.py`:擲骰、加減值、手牌 / 墓地 / 傷害標示的選擇、交涉、合體、封魔專用節點、必殺
- [x] 2.4 `effects/registry.py` / `cards.py`:`SEALS`、`FINISHERS`、`TURN_START`、`EQUIP_FLAGS`,登記 61 張卡;`is_implemented` 涵蓋全部卡種
- [x] 2.5 ネクロマ的 `equip`(目標在墓地、指定區域);パララマ、ジバブー

## 3. 測試

- [x] 3.1 `tests/test_card_effects_choices.py`:擲骰、交涉、合體、加減值、手牌、墓地、傷害標示、魔裝的持續效果(成功 / 失敗、使用 / 不使用、由正確的玩家選、錯誤碼)
- [x] 3.2 `tests/test_engine_seals_finishers.py`:必殺與封魔的每張卡與每種時機
- [x] 3.3 `tests/test_engine_turns.py`:163 張混用的隨機自我對戰 300 局(`slow`)
- [x] 3.4 既有測試:改掉依賴「尚未實作」的三處;修正把測試卡寫進快取卡表的測試

## 4. API 與前端

- [x] 4.1 `views.py`:快照的 `pending`(非當事人只看到在等誰)、`lands`、仲魔的 `owner` / `temp` / `finisher`;`hand_revealed` 的過濾
- [x] 4.2 `debug.py`:`set_dice`
- [x] 4.3 `app.js`:選擇面板、封魔 / 選仲魔沿用盤面點選、ネクロマ的墓地選單、新事件的記錄、金手指的骰子欄
- [x] 4.4 `anim.js`:骰子、翻開封魔、加減值、必殺、交涉等的演出
- [x] 4.5 Playwright:封魔詢問與「本回合不再詢問」、擲骰降魔、ダークパレス選牌、マリンカリン由對手選、交涉、戰鬥中翻開封魔選對象、必殺、ネクロマ;DOM 與快照一致、無 JS 錯誤

## 5. Reconciliation

- [x] 5.1 `docs/pending-decisions.md`:集中記錄需要使用者確認的決定
- [x] 5.2 同步 delta spec;更新 `game-engine`、`card-effects`、`battle-api`、`battle-ui`、`local-test-mode`、`card-data` 的 design.md 與 capability map,然後歸檔

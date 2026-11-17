## 1. 引擎

- [x] 1.1 `src/devil/engine/state.py`:`CardInst`、`Demon`、`PlayerState`、`Game` 與數值計算(攻擊力、HP、得點)
- [x] 1.2 `src/devil/engine/payment.py`:付費檢查與自動挑選
- [x] 1.3 `src/devil/engine/engine.py`:`new_game`、`submit`、`IllegalCommand`、`awaited_player`;回合開始 / 先攻首回合 / 回合結束
- [x] 1.4 行動:放置魔源、召喚、調和、魔裝、放置封魔、換位、`effect.unsupported`
- [x] 1.5 戰鬥:目標、傷害、氣絕、反擊、結界、得點與勝負

## 2. 測試

- [x] 2.1 `tests/test_engine_turns.py`:開局、回合開始、沉睡 / 橫置回復、牌堆抽完、先攻首回合
- [x] 2.2 `tests/test_engine_payment.py`:付費檢查、金幣、自動挑選
- [x] 2.3 `tests/test_engine_actions.py`:召喚、調和、魔裝、封魔、換位、非法指令不改變狀態
- [x] 2.4 `tests/test_engine_battle.py`:spec 的戰鬥、結界、得點與勝負情境
- [x] 2.5 兩副預組的隨機自我對戰能打完(有人勝利或牌堆抽完)

## 3. Reconciliation

- [ ] 3.1 同步 delta spec 到 `openspec/specs/game-engine/spec.md`,寫 `openspec/specs/game-engine/design.md`(行為決定與理由)
- [ ] 3.2 更新 `openspec/capability-map.md`,然後歸檔

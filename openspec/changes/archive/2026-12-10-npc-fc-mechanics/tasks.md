## 1. 實作

- [x] 1.1 先寫失敗測試(`tests/test_npc_fc.py`):用バハン的魔力召喚;推演中對手的オニ不自殺
- [x] 1.2 `_value` 在魔力池變多時加上 `_follow_up`(只算用到魔力的行動)
- [x] 1.3 `_default_answer` 的オニ次數改成 `_best_for_chooser`

## 2. 驗證

- [x] 2.1 `pytest` 全部通過(含慢測)
- [x] 2.2 互打量測:20 局全部結束;魔法得到魔力 2 → 50 次,其中 48 次用掉;一次決策最長約 0.32 秒

## 3. 歸檔

- [x] 3.1 `todo.md` 移除這一項
- [x] 3.2 同步規格;更新 npc-opponent 的 design.md

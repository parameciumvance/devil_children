## 1. 效果系統

- [x] 1.1 `src/devil/engine/effects/`(nodes、registry、cards):`Damage`、`RemoveCounters`、`ANY_DEMON`,登記 5 張降魔;以單元測試確認登記內容
- [x] 1.2 `engine.py`:`cast_spell` 的檢查與結算順序、降魔進墓地、以 `_check_faint` 處理氣絕得點;`damage_dealt` 加上 `attribute`;更新 `_check_faint` 過時的註解(不再是 Pending Confirmation)
- [x] 1.3 `legal_commands` 列舉 `cast_spell`(付得起、已登記、通過 `check`)

## 2. 測試

- [x] 2.1 `tests/test_card_effects.py`:card-effects 的全部情境(傷害、備戰區與自己的仲魔、氣絕得點、自己的仲魔不得分、同屬性結界無效、不同屬性結界不擋、ディア −10 / 對對手 / 傷害 0 時被拒且狀態不變)
- [x] 2.2 `tests/test_engine_spells.py`:game-engine「降魔的使用」的情境(事件順序、付不起、目標不合法、先攻首回合、合法指令列舉、未實作的降魔回 `effect.unsupported`),錯誤碼精確比對
- [x] 2.3 調整既有的 `test_effect_cards_unsupported`(アギ 已可使用)與隨機自我對戰(會用到降魔,仍能打完)

## 3. API 與前端

- [x] 3.1 `/api/cards` 加上 `implemented`;在 `tests/test_api.py` 驗證
- [x] 3.2 `app.js`:降魔的動作選單、三種新事件與屬性的記錄文字、卡片詳細依 `implemented` 顯示未支援;以 Playwright 腳本確認對マカラ / ミズチ 使用アギ 後盤面與記錄正確

## 4. Reconciliation

- [ ] 4.1 同步 delta spec 到 `openspec/specs/card-effects/`、`game-engine/`、`battle-ui/`;寫 `card-effects/design.md`(效果系統結構與行為決定);更新 `game-engine/design.md` 的「尚未支援」與事件說明、`battle-ui/design.md` 的選單與記錄說明、`battle-api/design.md` 關於事件與 `implemented` 的說明
- [ ] 4.2 更新 `openspec/capability-map.md` 中 card-effects、game-engine、battle-api 的狀態,然後歸檔

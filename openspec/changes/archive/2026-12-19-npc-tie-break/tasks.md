## 1. NPC

- [x] 1.1 `tests/test_npc.py`:spec 的三個情境(放手牌缺的顏色、金幣最後放、攻擊沒有效果時結束回合);確認現行實作失敗(2026-12-19 確認:放藍寶石、放金幣、攻擊)
- [x] 1.2 `npc/__init__.py`:比較鍵(design D1)與放置魔源的偏好(design D2),1.1 通過
- [x] 1.3 全部測試通過(含 NPC 自我對戰與勝率、教學)
- [x] 1.4 以暫存區的量測腳本重跑 10 局,比較修正前後「推演同分、由清單順序決定」的次數,結果記在 design

## 2. Reconciliation

- [x] 2.1 歸檔後更新 `npc-opponent` 的 design.md(決策流程、行為決定與理由)
- [x] 2.2 `openspec/capability-map.md` 的狀態;`openspec validate --all --strict` 通過

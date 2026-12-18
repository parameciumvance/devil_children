## 1. NPC

- [x] 1.1 `tests/test_npc.py`:spec 的「必輸時不當場送出勝利」;確認現行實作失敗(2026-12-18 確認:回傳 attack)
- [x] 1.2 `npc/__init__.py`:`_after_reply` 依遠近打折、必輸的判斷(design D1、D2),1.1 通過
- [x] 1.3 全部測試通過(含 NPC 自我對戰與勝率、教學)

## 2. Reconciliation

- [ ] 2.1 歸檔後更新 `npc-opponent` 的 design.md,行為決定與理由加列
- [ ] 2.2 `openspec/capability-map.md` 的狀態;`openspec validate --all --strict` 通過

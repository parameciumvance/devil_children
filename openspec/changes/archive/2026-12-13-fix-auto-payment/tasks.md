## 1. 測試

- [x] 1.1 `tests/test_engine_payment.py` 加報告的案例(紅寶石 2、藍寶石 1、金幣 1,付紅 2 白 2 → 藍寶石留下),確認現行實作失敗(2026-12-13 確認失敗)
- [x] 1.2 加「寶石夠付時不用金幣」(紅寶石 2、藍寶石 2、金幣 1,付紅 2 白 2)
- [x] 1.3 加窮舉測試:小範圍的魔源配置、費用與魔力池,自動挑選的結果以 `payment` 指定時被接受(design D2),確認現行實作失敗(2026-12-13 確認失敗)

## 2. 實作

- [x] 2.1 `auto_payment` 改成先決定金幣張數(design D1),1.1、1.3 通過
- [x] 2.2 全部測試通過(`.venv/bin/python -m pytest tests -q`),教學劇本與挑戰的測試不變

## 3. 規則頁

- [x] 3.1 `frontend/i18n/rules.zh-TW.json`、`rules.ja.json`、`rules.en.json` 的付費說明補「不會多付」,`tools/build_zh_cn.py` 重新產生簡中

## 4. Reconciliation

- [x] 4.1 歸檔後 `openspec/specs/game-engine/design.md`:自動挑選的說明改成 D1 的順序,行為決定與理由加一列
- [x] 4.2 `openspec validate --all --strict` 通過

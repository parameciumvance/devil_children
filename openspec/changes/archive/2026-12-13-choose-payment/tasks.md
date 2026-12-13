## 1. 引擎

- [x] 1.1 `tests/test_engine_payment.py`:spec 的四個例子(混色、寶石夠付也能用金幣、只有一種、魔力池)與窮舉測試(每一種都通過 `check_payment`、第一種是自動挑選、與暴力列舉的結果一致)
- [x] 1.2 `payment.py` 加 `payment_options`(design D1),1.1 通過
- [x] 1.3 キャッシュバンク的測試:寶石夠付、墓地沒有魔源時 `legal_commands` 列出並帶 `payment`,送出後候選是金幣;確認現行實作失敗(2026-12-13 確認失敗)
- [x] 1.4 `_castable` 與 `legal_commands` 改成看所有支付方式(design D3),1.3 通過

## 2. API

- [x] 2.1 `tests/test_api_views.py`:`payments` 與 `legal` 一一對應、不付費的是 `null`、對手是空清單、指令帶 `payment` 時第一種與它相同(實作後才補,沒有先看到失敗)
- [x] 2.2 `views.py` 的快照加 `payments`(design D2),費用與引擎付費用同一個函式

## 3. 前端

- [x] 3.1 選單的支付預覽、換支付方式、送出時帶 `payment`、要點對象的動作也帶(design D4)
- [x] 3.2 i18n:`zh-TW`、`ja`、`en` 加字串,`tools/build_zh_cn.py`;規則頁補一句(四種語言)
- [x] 3.3 全部測試通過(含教學劇本與挑戰);`tests/test_tutorial.py` 加「一律帶 payment 也走得完」
- [x] 3.4 瀏覽器確認(繁中寬畫面、日文 390、英文 768):spec 的情境、金幣的標示、點對象的降魔、教學照常走完、沒有錯誤(2026-12-13:三種組合都通過;教學挑戰以選單操作走到獲勝;「由魔法的魔力支付」那一行沒有在瀏覽器看過)

## 4. Reconciliation

- [x] 4.1 歸檔後更新 `game-engine`、`battle-api`、`battle-ui` 的 design.md(支付方式、快照欄位、選單),行為決定與理由加列
- [x] 4.2 `openspec/capability-map.md` 的狀態;`openspec validate --all --strict` 通過

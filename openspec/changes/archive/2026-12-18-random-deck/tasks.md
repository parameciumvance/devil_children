## 1. 生成

- [x] 1.1 `tests/test_deckgen.py`:200 個種子都通過 `validate_deck`、張數 40、類型 16 / 6 / 3 / 1 / 14、金幣 1、仲魔的費用段 7 / 6 / 3、同名只有一種卡號且 ≤ 2 張、寶石依紅藍費用比例(含 3–10 的限制)、同一種子結果相同;先確認失敗(2026-12-18 確認:模組不存在)
- [x] 1.2 `src/devil/deckgen.py`(design D1、D2),1.1 通過

## 2. API

- [x] 2.1 `tests/test_api.py`:`GET /api/random-deck?seed=7` 兩次相同、`count` 40、依卡號排序;不帶 `seed` 也合法;`seed` 不是整數回 422;生成的卡表建 NPC 房成功;先確認失敗(2026-12-18 確認:404)
- [x] 2.2 `api/app.py` 加端點(design D3),2.1 通過

## 3. 前端

- [x] 3.1 首頁選單的「隨機生成」、`deckSpec` 改非同步(開局、線上建房、加入)(design D4)
- [x] 3.2 構築頁選單的「隨機生成」(design D5)
- [x] 3.3 i18n:`zh-TW`、`ja`、`en` 加字串,`tools/build_zh_cn.py`;全部測試通過
- [x] 3.4 瀏覽器確認(繁中寬畫面、日文 390、英文 768):首頁兩個選單用「隨機生成」對 NPC 開局並查看牌組、本機雙方、構築頁生成兩次得到不同牌組並儲存、沒有錯誤(2026-12-18:三種組合都通過;發現「隨機生成」排在預組前會變成自己牌組的預設,改成不當預設)

## 4. Reconciliation

- [x] 4.1 歸檔後更新 `deck-builder`、`battle-api`、`battle-ui` 的 design.md,行為決定與理由加列(比例 Inferred)
- [x] 4.2 `openspec/capability-map.md` 的狀態;`openspec validate --all --strict` 通過

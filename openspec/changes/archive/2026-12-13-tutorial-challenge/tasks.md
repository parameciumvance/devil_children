## 1. 失敗測試

- [x] 1.1 `tests/test_tutorial.py`:`solve()` 在挑戰開始時有解、直接攻擊後無解;走完教學改成在挑戰解題(步數 21);確認在現行實作失敗
- [x] 1.2 API 測試:挑戰先攻擊 → 兩段 `steps`、`tutorial_retry`(`score` 19)、局面回到開始、步驟不變;`tutorial/retry` 回到開始;`tutorial/hint` 三層與 `hint_expect`(第三層是放藍寶石;放了金幣之後為空);非挑戰步驟 `tutorial.not_challenge`、非教學房 `tutorial.not_tutorial`、挑戰中 `tutorial/next` 為 `tutorial.locked`;重新整理(讀快照)保留提示層數

## 2. 伺服器

- [x] 2.1 `tutorial.py`:`Step.free`、步驟表合併、`after_command`、`solve`、`view` 加 `free` / `hint` / `hint_expect`(design D1、D4),1.1 通過
- [x] 2.2 `rooms.py` / `app.py`:`challenge_start`、`tutorial_hint`、失敗的兩段 `steps`、`tutorial/retry`、`tutorial/hint`(design D2、D3),1.2 通過

## 3. 前端與文字

- [x] 3.1 `tutorial.js`:自由操作放行、提示與重來按鈕、`tutorial_retry` 的提示訊息與行動記錄、第三層發光(design D5)
- [x] 3.2 字典(zh-TW、ja、en,`tools/build_zh_cn.py` 產生簡中):`ui.tutorial.step.challenge`、提示三層、按鈕、重來訊息、行動記錄;刪除 `place_last`、`spell`、`finish`;`tests/test_i18n.py` 通過
- [x] 3.3 瀏覽器(臨時腳本):寬螢幕與 390 寬走完教學,挑戰中先失敗一次、打開三層提示、重來、解開;四種語言的面板文字;無 console 錯誤(2026-12-13:zh-TW 1400、ja 390、en 768、zh-CN 390 都走完;390 打開三層提示時面板變高,目標被蓋住,改成捲到面板下方的空間;390 重跑整個教學,前 19 步的目標也沒被蓋住)

## 4. 驗證

- [x] 4.1 全部測試通過(`.venv/bin/python -m pytest tests -q`)

## 5. Reconciliation

- [x] 5.1 歸檔後 `openspec/specs/tutorial/design.md`(步驟表、挑戰、提示與求解、行為決定:21 步、選 A、提示三層、重來不清提示)與 `battle-api/design.md`(教學房的端點)
- [x] 5.2 `openspec/capability-map.md` 的 tutorial 狀態;`openspec validate --all --strict` 通過

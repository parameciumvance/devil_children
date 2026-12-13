## 1. 實作

- [x] 1.1 `index.html` 加 `#pick-banner`;`app.js`:`renderHint` 在選對象時顯示提示條(design D1、D2),頂列不重複;「取消」呼叫 `endPicking`,等待中的選擇不顯示
- [x] 1.2 `markTargets` 時 `#board` 加 `.picking`;`style.css` 的呼吸動畫與變暗(design D3),`prefers-reduced-motion` 時不加動畫
- [x] 1.3 i18n:`zh-TW`、`ja`、`en` 加字串、刪掉不用的,`tools/build_zh_cn.py`;`tests/test_i18n.py` 通過

## 2. 驗證

- [x] 2.1 全部測試通過(`.venv/bin/python -m pytest tests -q`)
- [x] 2.2 瀏覽器確認(繁中 1400、日文 390、英文 768):冰隕石選仲魔、取消、選魔力戰士、カオスブレイク 的兩步、封魔翻開後選對象(等待中的選擇)、教學的降魔步驟;截圖確認提示條沒有蓋住對象、沒有錯誤(2026-12-13:另加 360×640;手機原本把提示條擠成三行、蓋到得點區,改成寬度隨內容、窄畫面不顯示「點其他地方…」;寬畫面原本誤避開右側欄的教學面板,改成只避開橫跨中央的面板;カオスブレイク 只驗了第一步)

## 3. Reconciliation

- [ ] 3.1 歸檔後 `openspec/specs/battle-ui/design.md`:操作模型的選擇對象加上提示條與凸顯,行為決定與理由加列
- [ ] 3.2 `openspec/capability-map.md` 的 battle-ui 狀態;`openspec validate --all --strict` 通過

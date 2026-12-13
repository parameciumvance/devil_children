## 1. 快照

- [x] 1.1 先寫 `battle-api` 的測試(開局的合計、抽牌與上場後的 `left`、對手為 null、`all` 雙方都有、金手指加卡後 `total` 增加),確認失敗
- [x] 1.2 `views.py` 加 `deck_list`,上面的測試通過

## 2. 畫面

- [x] 2.1 牌堆格可點(有 `deck_list` 才可點、游標提示),牌組視窗(標題、分組、剩餘 / 帶入、淡化、點卡放大);CSS
- [x] 2.2 介面字串:繁中、日文、英文,跑 `tools/build_zh_cn.py`;`tests/test_i18n.py` 通過
- [x] 2.3 規則頁「本站的操作」補一句點牌堆可以查看牌組(繁中、日文、英文,簡中產生)
- [x] 2.4 瀏覽器驗:對 NPC(自己的可點、NPC 的不可點)、本機雙方(兩邊都可點)、教學中可點且不影響步驟、390px 寬的版面;數字與抽牌後的變化正確

## 3. 收尾

- [x] 3.1 `pytest` 全部通過;`openspec validate --strict` 通過
- [x] 3.2 Reconciliation:同步 delta spec 回 `battle-api`、`battle-ui` 主 spec;兩者的 `design.md` 記下 D1–D4(D2 標 Inferred);更新 `capability-map.md` 的狀態欄;然後歸檔

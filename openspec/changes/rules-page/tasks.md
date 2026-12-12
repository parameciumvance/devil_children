## 1. 規則內容

- [x] 1.1 先寫失敗測試 `tests/test_rules_page.py`:段落齊全、各語言結構相同、簡中與工具輸出一致、數字與程式常數一致
- [x] 1.2 `rules.zh-TW.json`:依 design.md「段落與要點」撰寫,逐條對照 `game-engine`、`card-effects`、`online-room` 的規格
- [x] 1.3 `rules.ja.json`、`rules.en.json`;`tools/build_zh_cn.py` 加入規則檔,產生 `rules.zh-CN.json`

## 2. 規則頁

- [x] 2.1 `#rules` 遮罩、首頁與頂列的按鈕、目錄、四種區塊的呈現、三種關閉方式、載入失敗的說明;`ui.rules`、`ui.rules.load_failed` 三種語言手寫、簡中產生
- [x] 2.2 樣式:標題列固定、目錄與內容捲動、窄螢幕的排列
- [x] 2.3 以瀏覽器驗:首頁與對局中開關、目錄跳轉、四種語言、手機寬度、線上對局中開著時對手的行動照常更新、計時與自動 pass 不暫停

## 3. 收尾

- [x] 3.1 `AGENTS.md`「多語」:改規則時同步規則頁;`todo.md`:日文與英文規則沒有母語者校對
- [x] 3.2 `pytest` 全部通過
- [ ] 3.3 reconciliation:同步規格,更新 battle-ui 的 design.md 與 capability map,歸檔

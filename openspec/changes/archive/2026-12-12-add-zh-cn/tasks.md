## 1. 轉換工具

- [x] 1.1 先寫失敗測試:`zh-CN` 在語言清單;簡中檔等於轉換結果;沒有殘留繁體字;遊戲術語只轉字形
- [x] 1.2 `tools/build_zh_cn.py`(`tw2sp` + `TERMS`;卡名只用 `t2s`);`pyproject.toml` 的 dev 依賴
- [x] 1.3 產生 `frontend/i18n/zh-CN.json`、`data/cards.zh-CN.json`;`languages.json` 加「简体中文」

## 2. 用語檢查

- [x] 2.1 把簡中字典全部看一輪,誤轉的詞加進 `TERMS` 並註明理由;抽看卡片文字
- [x] 2.2 `style.css` 的簡中字型

## 3. 驗證與文件

- [x] 3.1 `pytest` 全部通過(含慢測)
- [x] 3.2 瀏覽器:偏好 `zh-CN` 時預設簡中;語言選單切換與持續;首頁、本機對戰、NPC 房、構築頁、錯誤提示的簡中畫面;繁中畫面不變;沒有頁面錯誤
- [x] 3.3 `todo.md`;`translate_effects.py` 的說明提醒改完要重跑 `build_zh_cn.py`

## 4. 歸檔

- [x] 4.1 同步規格;更新 card-data、battle-ui 的 design.md 與 capability map

## 1. 資料與規則

- [x] 1.1 `src/devil/card_review.py`:`needs`、`flagged_fields`、`record`、`status`、`apply`、`summary`
- [x] 1.2 `cards.py`:`verified_basis` 欄位與一致性驗證
- [x] 1.3 `data/cards.json` 加上 `verified_basis`(54 張 `official`);新增 `data/card_review.json`

## 2. 核對工具

- [x] 2.1 `tools/card_review_server.py`(本機 API,寫回資料)
- [x] 2.2 `tools/card_review.html`:屬性圖示、逐張核對(鍵盤)、待修清單
- [x] 2.3 移除 `tools/build_card_review.py`

## 3. 驗證

- [x] 3.1 `tests/test_card_review.py`;`pytest` 通過
- [x] 3.2 瀏覽器:以暫存的資料副本操作三個畫面(整組標成正確、標成有問題、Enter 確認並跳下一張、方向鍵、取消)

## 4. 文件

- [x] 4.1 AGENTS.md 的 `verified` 說明、`docs/pending-decisions.md`
- [x] 4.3 `.vscode/launch.json` 加上啟動核對工具的設定(使用者要求)
- [x] 4.2 歸檔時同步規格;card-data 的 design.md 與 capability map

## 5. 使用者的工作

- [x] 5.1 使用者以工具核對 109 張(2026-12-08 完成:逐張 69、屬性圖示 77,待修清單是空的,沒有資料需要修正)

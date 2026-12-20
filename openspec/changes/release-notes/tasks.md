## 1. 內容與發布檢查(先寫失敗測試)

- [x] 1.1 測試:四種語言的格式、順序、結構一致、圖片存在、英文沒有殘留中日文;`release_notes.py` 的通過、缺少、舊版號、空內容;`deploy.yml` 的檢查在建置之前
- [x] 1.2 `releases.zh-TW.json`、`ja`、`en` 補寫 v0.1.0–v0.2.8;`build_zh_cn.py` 產生簡中
- [x] 1.3 `tools/release_notes.py`、`deploy.yml`、README 與 AGENTS.md 的發布步驟

## 2. 介面

- [x] 2.1 首頁入口、面板、圖片、四種語言的介面字串
- [x] 2.2 跳出沒看過的版本、新訪客與舊玩家的判斷、加入連結不跳
- [x] 2.3 瀏覽器檢查 spec 的每個情境(寬 1400 與 390;四種語言);全部測試通過
- [x] 2.4 v1.2.0 的公告(只有標題與產品圖)
- [x] 2.5 窄畫面時首頁的牌組選單不撐出畫面(原有問題,英文 390 寬)

## 3. Reconciliation

- [ ] 3.1 歸檔後更新 `battle-ui`、`docker-deployment` 的 design.md(含行為決定與理由)
- [ ] 3.2 `openspec/capability-map.md`;`openspec validate --all --strict` 通過

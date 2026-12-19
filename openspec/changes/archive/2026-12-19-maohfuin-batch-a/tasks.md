## 1. 卡片資料

- [x] 1.1 由卡圖轉錄 62 張(放大逐張看),讀不準的寫 `review_notes`;`SETS` 加 `maohfuin`;資料測試
- [x] 1.2 `names_zh.json`(SD 代理版已有,SC 翻譯)、`names_en.json`、效果文規則;重跑 `tools/build_ja_card_text.py`、`translate_effects.py`、`translate_effects_en.py`、`build_zh_cn.py`
- [x] 1.3 卡圖同步、產品圖與 `PRODUCTS`、i18n 產品名

## 2. 引擎(先寫失敗測試)

- [x] 2.1 `barriers_of`、魔裝給的結界、快照 `barriers` 與介面標籤
- [x] 2.2 限定屬性的魔裝(`equip.attribute`、合法指令、改裝候選)與 9 張加減數值
- [x] 2.3 捨牌堆 10 張(含ルシファーフロスト)、橫置來使用的魔裝 3 張
- [x] 2.4 其他降魔 13 張(ラグナロク、ハルマゲドン、合体事故等)
- [x] 2.5 結界、必殺的 13 隻登記;全部卡 `implemented`

## 3. NPC 與介面

- [x] 3.1 牌堆評估與數量的選擇;自我對戰量測,結果寫進 design
- [x] 3.2 行動記錄、動畫、錯誤訊息四種語言;規則頁補魔裝限定屬性與捨牌堆
- [x] 3.3 瀏覽器檢查;全部測試通過

## 4. 核對

- [x] 4.1 使用者以 `tools/card_review_server.py` 核對 62 張

## 5. Reconciliation

- [x] 5.1 歸檔後更新受影響 capability 的 design.md(含行為決定與理由)與 `docs/pending-decisions.md`
- [x] 5.2 `openspec/capability-map.md`;`openspec validate --all --strict` 通過

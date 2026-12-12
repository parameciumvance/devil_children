## 1. 卡片資料

- [x] 1.1 由轉錄結果產生 `data/cards.json`(統一圖示佔位字、加入 `name_zh`、`verified`、`review_notes`)
- [x] 1.2 `src/devil/cards.py`:`CardDef`、`load_cards()` 與驗證
- [x] 1.3 `data/decks/`:兩副 40 張預組與 `load_decks()`

## 2. 工具

- [x] 2.1 `tools/sync_card_images.py`:卡圖同步到 `frontend/assets/cards/`
- [x] 2.2 `tools/build_card_review.py`:核對頁

## 3. 測試

- [x] 3.1 `tests/test_cards.py`:載入、驗證失敗、預組合法性
- [x] 3.2 跑 `.venv/bin/python -m pytest tests -q`

## 4. Reconciliation

- [x] 4.1 同步 delta spec 到 `openspec/specs/card-data/spec.md`,寫 `openspec/specs/card-data/design.md`(含六芒星=無屬性的 Inferred 決定)
- [x] 4.2 更新 `openspec/capability-map.md` 的 card-data 覆蓋程度,然後歸檔

## 1. 卡片資料

- [x] 1.1 轉錄 26 張卡(ジャックフロスト FD-010、スサノオ FD-007 的攻擊力 / HP 與オーディン FD-004 的種族由使用者提供)(香草 3、結界 4、魔裝 4、魔法仲魔 13、降魔 2)到 `data/cards.json`,讀不準的寫 `review_notes`;同步卡圖;重建 `build/card_review.html` 給使用者抽查
- [x] 1.2 效果文與 spec 表格不同時,以卡圖為準修正 spec;確認ドルミナー、オルゴールルーム、ディアラハン 的屬性圖示

## 2. 效果系統

- [x] 2.1 `effects/`:`Effect` 共用登記、`MAGIC` 登記表、`SELF` / `NONE` 目標範圍;`RemoveCounters(None)`、`Draw`、`SetStatus` 節點;`demon_status` 加 `by`;登記 13 個魔法與 4 張降魔
- [x] 2.2 `engine.py`:`_use_magic`(檢查順序、付費、橫置、結界擋下魔法)、`cast_spell` 的 NONE 目標;`legal_commands` 列舉魔法與沒有目標的降魔;`UNSUPPORTED` 移除 `use_magic`;`is_implemented` 依魔法登記

## 3. 測試

- [x] 3.1 `tests/test_card_effects.py`:每張新卡的情境(傷害魔法與得點、取下 1 個 / 全部、只能對自己、抽牌與牌堆不足、三種狀態與「已經是該狀態」、使直立後可再行動、使直立 / 使橫置對沉睡的仲魔)
- [x] 3.2 `tests/test_engine_magic.py`:`use_magic` 的錯誤碼(`target.invalid` / `magic.none` / `magic.not_ready` / `effect.unsupported` / 付不起 / 先攻首回合)、事件順序、橫置、結界擋下魔法(費用照付、`magic_nullified`、不跑 check)、`legal_commands`(ANY / SELF / NONE)
- [x] 3.3 既有測試:「尚未支援的卡」改用未實作的魔法;降魔 NONE 目標;隨機自我對戰會用到魔法且能打完

## 4. API 與前端

- [x] 4.1 `/api/cards` 的 `implemented` 測試加上魔法仲魔(已實作 true、未實作 false)
- [x] 4.2 `app.js`:魔法與沒有目標的降魔的選單、三種記錄文字;`anim.js`:`magic_used` / `magic_nullified` 的演出
- [x] 4.3 Playwright:以クール的魔法打倒仲魔、ニケー使橫置的仲魔直立、フェアリー被結界擋下;動畫播完與快照一致、無 JS 錯誤;「快」模式隨機完整局

## 5. Reconciliation

- [x] 5.1 同步 delta spec;更新 `card-effects/design.md`(節點、目標範圍、魔法登記、`implemented`、行為決定)、`game-engine/design.md`(指令表、魔法、結界)、`battle-ui/design.md`(選單、記錄、動畫對應表)、`card-data/design.md`(收錄範圍 82 張)
- [x] 5.2 更新 `openspec/capability-map.md`,然後歸檔

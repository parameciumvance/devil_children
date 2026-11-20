## 1. 卡片資料

- [x] 1.1 看卡圖轉錄 20 張到 `data/cards.json`(ルシファー、ゼブル的數值、費用、屬性、種族、魔法名與費用;18 張降魔的費用、屬性與日文效果文),讀不準的寫 `review_notes`、`verified: false`;`tests/test_cards.py` 載入與驗證通過
- [x] 1.2 `tools/sync_card_images.py` 同步新卡圖,`frontend/assets/cards/` 有 20 張新圖;重建 `build/card_review.html` 供使用者抽查

## 2. 引擎

- [x] 2.1 `effects/registry.py`:目標範圍改為 `TargetSpec(kind, pred)`,加入 design 列的新範圍;既有的 `ANY_DEMON` / `SELF` / `NONE` 行為不變(既有測試通過)
- [x] 2.2 `engine.py`:依 `kind` 驗證 `target` / `target_player`(缺少、多帶、不在範圍都是 `target.invalid`),`ctx.target_player`;`legal_commands` 依範圍列舉魔源、魔裝、玩家目標
- [x] 2.3 把 `_attack` 的戰鬥結算抽成 `_battle`;一般攻擊的事件序列與既有測試結果不變
- [x] 2.4 新節點 `DamageAll`、`TrashSources`、`TrashTarget`、`TrashAllEquips`、`ReturnEquip`、`ReturnDemon`、`DiscardHand`、`FaintTarget`、`SwapZone`、`Attack`(含 `spell.no_effect` 的 check、魔裝離場後的氣絕判定);降魔使用後依 `ctx.attacked` 結束回合;`attack_target` 的驗證與列舉
- [x] 2.5 `effects/cards.py` 登記 20 張卡的效果(附日文效果文)

## 3. 測試

- [x] 3.1 `tests/test_card_effects_batch_a.py`:每張新卡的 spec 情境(全體傷害不給得點與結界、魔源全送 / 只送マグネタイト / 指定一張、魔裝送墓 / 回手牌 / 失去加成氣絕、仲魔回手牌含調和與魔裝、捨手牌、ムドラ與結界闇、サークルストーン、ローアタック、カオスブレイク 含 `attack.target`),以及每種「沒有東西可作用」的 `spell.no_effect`
- [x] 3.2 `tests/test_card_effects_batch_a.py`、`test_engine_battle.py`:`target` 與 `target_player` 的錯誤碼、`legal_commands` 的新目標種類、發動攻擊後的事件順序與回合結束、攻擊中達到 20 分時遊戲結束
- [x] 3.3 `tests/test_engine_turns.py`:隨機自我對戰納入新卡仍能打完局

## 4. API 與前端

- [x] 4.1 `/api/cards` 的 `implemented`:新卡為 true(`tests/test_api.py`)
- [x] 4.2 `app.js`:選擇對象擴大到魔源、魔裝、魔力戰士的得點區;カオスブレイク 的兩段選擇;5 種新事件的記錄文字
- [x] 4.3 `anim.js`:`card_trashed`、`hand_discarded`(飛進墓地)、`demon_returned`、`equip_returned`(FLIP 到手牌)、`effect_faint` 的演出
- [x] 4.4 Playwright:裁きの勾玉選魔源、ルシファー選玩家、デカジャ選魔裝、カオスブレイク 兩段選擇、マハラギ全體傷害、マカイゲート回手牌;動畫播完與快照一致、無 JS 錯誤;「快」模式隨機完整局

## 5. Reconciliation

- [x] 5.1 同步 delta spec;更新 `card-effects/design.md`(目標範圍、新節點、行為決定)、`game-engine/design.md`(指令欄位、`_battle`、以降魔發動攻擊)、`battle-ui/design.md`(選擇對象、事件對應表)、`card-data/design.md`(收錄 102 張)
- [x] 5.2 更新 `openspec/capability-map.md`,然後歸檔

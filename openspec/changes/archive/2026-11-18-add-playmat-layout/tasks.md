## 1. 版面

- [x] 1.1 `app.js`:`renderSide` 改輸出場地墊結構(魔力場、交戰區、備戰區、封魔、牌堆、墓地、得點),手牌移到墊外;保留所有 `data-uid` / `data-anchor`
- [x] 1.2 `style.css`:場地墊風格(淺藍底、光暈卡位、交戰圈)、玩家 1 / 玩家 2(180°)兩組 `grid-template-areas`、縮小後的卡片尺寸變數;回合玩家的墊加亮
- [x] 1.3 牌堆格(卡背疊與張數)、墓地格(最上面一張與張數,點擊開清單)、封魔橫放卡位
- [x] 1.4 `anim.js` 的出牌聚焦尺寸固定(不隨盤面卡片縮小)
- [x] 1.5 玩家 2 那一側的卡圖倒置(轉 `.card img`,數值與文字正向;詳細、放大與出牌聚焦正向)
- [x] 1.6 卡背:`tools/sync_card_images.py` 轉存 `DCCG_Card_Back_Card.png`(`frontend/assets/cards/` 或卡圖資料夾)為 `frontend/assets/cards/back.webp`;`.card.back` 使用它,缺檔時用花紋

## 2. 驗收

- [x] 2.1 Playwright:1400×1000 不捲動;玩家 2 的卡圖倒置、詳細正向;對坐配置的位置關係(玩家 1 魔力場在左下、牌堆在右下,玩家 2 相反;雙方交戰區上下相對、封魔在交戰圈內);截圖給使用者確認
- [x] 2.2 重跑既有動畫情境與「快」模式隨機完整局,確認播完後盤面與快照一致、沒有 JS 錯誤

## 3. Reconciliation

- [x] 3.1 同步 delta spec;更新 `battle-ui/design.md`(盤面配置、尺寸、場地墊風格)
- [x] 3.2 更新 `openspec/capability-map.md` 的 battle-ui 狀態,然後歸檔

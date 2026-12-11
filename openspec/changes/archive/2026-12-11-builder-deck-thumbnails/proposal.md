## Why

構築頁右側的牌組清單只有卡名與張數,看不出加進去的是哪張卡(使用者 2026-12-11:「構築器已加入的牌也要有圖」)。

## What Changes

- 牌組清單每一列的最前面加卡圖縮圖(40×58),點縮圖開放大檢視(與點卡名相同)。
- 卡名、張數、− / + 維持原樣;窄螢幕(800px 以下)同一套。
- **不做**:把清單改成卡圖格狀排列。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `deck-builder`: 牌組清單顯示卡圖縮圖。

## Impact

- `frontend/decks.js`(`Builder.render` 的清單列)、`frontend/style.css`。不動伺服器。

## Why

規則頁(v0.2.0)只有文字和表格。卡面的圖示、場地的位置、橫置與沉睡的擺法用圖一看就懂,只靠文字不好理解。使用者 2026-12-12 要求規則放圖例。

## What Changes

- 規則頁加六張圖例:五種卡片的範例、仲魔卡面的讀法(編號對照)、場地配置、三種魔源、直立 / 橫置 / 沉睡的擺法、調和前後的數值。
- 圖例使用網站既有的卡圖(`/assets/cards/`),不新增圖檔;場地配置以 CSS 畫,位置和對戰畫面自己那一側相同。
- 圖中的說明文字在各語言的規則內容檔。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `battle-ui`: 規則頁的內容多了圖例。

## Impact

- `frontend/app.js`、`frontend/style.css`、`frontend/i18n/rules.*.json`、`tests/test_rules_page.py`。

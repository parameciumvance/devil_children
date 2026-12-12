## Why

網站已經上線(v0.1.0),但沒有任何給玩家看的規則:沒玩過這款卡牌的人不知道怎麼出牌、怎麼贏。玩過的人也需要知道本站採用哪些裁定,因為引擎照 2001 年官方 Q&A,有幾處和說明書的寫法不同(調和看最上面那張、起手重抽、封魔的時機等)。

## What Changes

- 新增規則頁:首頁與對戰畫面的頂列各有「規則」按鈕,開啟後蓋在畫面上,有目錄可以跳到各段落。對局照常進行,關閉後回到原本的畫面。
- 規則內容放在 `frontend/i18n/rules.<lang>.json`,繁中、日文、英文手寫,簡中由 `tools/build_zh_cn.py` 從繁中產生。
- 內容以 `game-engine` 的規格(本站實際的裁決)為準,不是照抄說明書;和說明書不同、或說明書沒寫的地方在該處標明。
- 介面字串只加「規則」按鈕(三種語言手寫,簡中產生)。

不做:互動教學、卡面圖示的裁圖對照、從提示或錯誤訊息連到規則頁的段落、官方說明書的照片。之後有需要再開 change。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `battle-ui`: 新增規則頁(內容範圍、開啟方式、各語言的內容檔)。

## Impact

- 新增:`frontend/i18n/rules.{zh-TW,zh-CN,ja,en}.json`、`tests/test_rules_page.py`。
- 修改:`frontend/index.html`、`frontend/app.js`、`frontend/style.css`、`frontend/i18n/*.json`、`tools/build_zh_cn.py`、`AGENTS.md`(改規則時要同步規則頁)。
- 伺服器與引擎不變。
- 上線需要發布新版本(例如 v0.2.0),由使用者決定時間。

## Why

多語四個 change 的最後一個(使用者 2026-12-09 決定支援繁中、簡中、日文、英文,2026-12-11 決定在部署之前做)。這套卡牌沒有英文版,英文玩家目前看不懂介面,也讀不了卡片。英文完成後,瀏覽器語言對不上任何語言時,預設改用英文,不再是繁中。

## What Changes

- 新增 `frontend/i18n/en.json`:500 條介面字串的英文。遊戲用語表在 design.md 訂定;這套卡牌沒有官方英文用語,用語由 agent 翻譯。
- 新增英文卡名對照 `data/names_en.json`(卡號 → 英文名,手寫),以及產生英文效果文的工具 `tools/translate_effects_en.py`:照繁中工具的做法,用規則式整句對照從 `effect_ja` 產生英文,還有假名或漢字沒譯到時報錯。輸出 `data/cards.en.json`。
- 卡名方針:女神轉生系列有通用英文名的仲魔與技能沿用該名稱(Pixie、Jack Frost、Agi、Bufula…);本作原創的仲魔、道具與人物,依意思翻譯或用羅馬拼音。譯文只供閱讀。
- 魔法名改成顯示目前語言的名稱(卡片文字的 `magic`,沒有時用日文),所有語言都適用:英文會顯示 Agilao 等名稱。繁中與降魔卡同名的魔法名會改顯示代理版卡名(例:アギラオ → 灼熱之炎),和繁中效果文的寫法一致。
- `languages.json` 加「English」;瀏覽器語言對不上任何語言時改用英文(`FALLBACK_LANG = "en"`)。
- 英文時改用拉丁字型。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 各語言的卡片文字多了 `en`:手寫的卡名對照,加上規則式翻譯的效果文。
- `battle-ui`: 介面語言多了 English,語言對不上時預設英文;魔法名依目前語言顯示。

## Impact

- 新增:`frontend/i18n/en.json`、`data/names_en.json`、`tools/translate_effects_en.py`、`data/cards.en.json`。
- 修改:`frontend/i18n/languages.json`、`frontend/i18n.js`(`FALLBACK_LANG`)、`frontend/app.js`(魔法名的顯示)、`frontend/style.css`(英文字型)、`tests/test_i18n.py`。
- 瀏覽器語言不是中文或日文的使用者(例如 `en-US`、`ko`),預設語言由繁中變成英文。
- 伺服器程式不變;錯誤的退路 `message` 仍是繁中(只在字典漏翻時出現)。
- 之後新增介面字串時,繁中、日文、英文都要加;新增卡片時要補 `names_en.json`,並補英文效果文的規則。

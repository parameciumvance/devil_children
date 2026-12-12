## MODIFIED Requirements

### Requirement: 各語言的卡片文字
每個介面語言 SHALL 有一份 `data/cards.<lang>.json`(目前有 `zh-TW`、`zh-CN`、`ja`),內容是卡號 → `{name, effect, magic, race}`,只供顯示,MUST NOT 作為實作依據:

- `name`:卡名。`zh-TW` 是台灣代理版的卡名,MUST 與 `data/names_zh.json` 的對照相同。
- `effect`:效果文的譯文;沒有效果文時為空字串。`zh-TW` 由 `tools/translate_effects.py` 從 `effect_ja` 產生(用語依本專案的對照表;文中的卡名、與降魔卡同名的魔法名用代理版卡名,其餘魔法名與種族維持日文)。
- `magic`:仲魔的魔法名(沒有魔法時為 null);`zh-TW` 只有與降魔卡同名的換成代理版卡名,其餘維持日文。
- `race`:仲魔的種族(其他類型為 null);`zh-TW` 維持日文。

`zh-CN` SHALL 由 `zh-TW` 自動轉換產生,不手動編輯:卡名只轉字形(沿用代理版譯名),效果文轉成簡體字並沿用本專案的遊戲術語,日文部分(種族、未換成代理版卡名的魔法名)不變。

`ja` SHALL 由 `data/cards.json` 產生,不手動編輯:`name`、`effect`、`magic`、`race` 分別等於卡面的 `name_ja`、`effect_ja`、魔法名、種族。

每份 MUST 涵蓋 `cards.json` 的全部卡號,有 `effect_ja` 的卡 `effect` MUST 不是空字串。

#### Scenario: 繁中卡名
- **WHEN** 讀取 `data/cards.zh-TW.json` 的 FD-053
- **THEN** `name` 等於 `data/names_zh.json` 中 FD-053 的卡名

#### Scenario: 涵蓋全部卡號
- **WHEN** 比對 `data/cards.zh-TW.json`、`data/cards.zh-CN.json`、`data/cards.ja.json` 與 `data/cards.json` 的卡號
- **THEN** 四者的卡號集合相同

#### Scenario: 簡中由繁中轉換
- **WHEN** 以轉換工具重新產生簡中卡片文字
- **THEN** 結果與 `data/cards.zh-CN.json` 相同;FD-053 的 `name` 是代理版卡名的簡體字形,種族維持日文

#### Scenario: 日文是卡面原文
- **WHEN** 讀取 `data/cards.ja.json` 的 FD-001
- **THEN** `name` 是「クール」,`effect` 等於 `cards.json` 的 `effect_ja`,`magic` 是「アギラオ」

## MODIFIED Requirements

### Requirement: 卡片資料檔
`data/cards.json` SHALL 是以卡號排序的卡片清單,每張卡 MUST 包含下列欄位:

- `id`(卡號,如 `FD-053`)、`name_ja`(卡面日文名)。同名卡的判定用 `name_ja`。顯示用的各語言文字不在這個檔,見「各語言的卡片文字」。
- `type`:`demon`(仲魔)、`spell`(降魔)、`equip`(魔裝)、`seal`(封魔)、`source`(魔源)。
- `attribute`:`holy` / `dark` / `heat` / `wind` / `water`,沒有屬性時為 null。
- `race`:仲魔的種族(卡面片假名),其他類型為 null。
- `cost`:`{red, blue, white}`,卡面左上的費用圖示數;封魔與魔源 MUST 全為 0。
- `attack` / `hp` / `score`:仲魔的數值,其他類型為 null。
- `attack_mod` / `hp_mod`:魔裝的加減值(卡面空白為 null,印「+0」為 0),其他類型為 null。
- `ability`:仲魔的特殊能力 `{kind: magic|finisher|barrier, name, barrier_attribute, cost}`,沒有時為 null。
- `source_gain`:魔源取得的魔力 `{red, blue, white}`,其他類型為 null。
- `effect_ja`:卡面日文效果文;費用圖示在文中以〔赤〕〔青〕〔白〕表示。
- `verified`、`verified_basis`、`review_notes`:見「核對狀態」。

#### Scenario: 仲魔卡
- **WHEN** 讀取 FD-053 ミズチ
- **THEN** `type` 為 `demon`、`attribute` 為 `water`、`cost` 為 `{red: 1, blue: 0, white: 1}`、`attack` 20、`hp` 20、`score` 2

#### Scenario: 魔源卡
- **WHEN** 讀取 FD-161 マッカ
- **THEN** `type` 為 `source`、`cost` 全為 0、`source_gain` 為 `{red: 0, blue: 0, white: 3}`

## ADDED Requirements

### Requirement: 各語言的卡片文字
每個介面語言 SHALL 有一份 `data/cards.<lang>.json`(目前只有 `zh-TW`),內容是卡號 → `{name, effect, magic, race}`,只供顯示,MUST NOT 作為實作依據:

- `name`:卡名。`zh-TW` 是台灣代理版的卡名,MUST 與 `data/names_zh.json` 的對照相同。
- `effect`:效果文的譯文;沒有效果文時為空字串。`zh-TW` 由 `tools/translate_effects.py` 從 `effect_ja` 產生(用語依本專案的對照表;文中的卡名、與降魔卡同名的魔法名用代理版卡名,其餘魔法名與種族維持日文)。
- `magic`:仲魔的魔法名(沒有魔法時為 null);`zh-TW` 只有與降魔卡同名的換成代理版卡名,其餘維持日文。
- `race`:仲魔的種族(其他類型為 null);`zh-TW` 維持日文。

每份 MUST 涵蓋 `cards.json` 的全部卡號,有 `effect_ja` 的卡 `effect` MUST 不是空字串。

#### Scenario: 繁中卡名
- **WHEN** 讀取 `data/cards.zh-TW.json` 的 FD-053
- **THEN** `name` 等於 `data/names_zh.json` 中 FD-053 的卡名

#### Scenario: 涵蓋全部卡號
- **WHEN** 比對 `data/cards.zh-TW.json` 與 `data/cards.json` 的卡號
- **THEN** 兩者的卡號集合相同

### Requirement: 牌組檢查的結果
`validate_deck()` SHALL 以結構化的問題清單回報不合法之處,每一項是 `{key, params}`:`deck.unknown_card {card}`、`deck.bad_count {card}`、`deck.too_many_copies {name_ja, count, max}`、`deck.too_few {total, min}`。中文說明由前端依 key 查表,MUST NOT 在 Python 端組成。

#### Scenario: 同名卡過多
- **WHEN** 檢查含 5 張ミズチ的牌組
- **THEN** 問題清單含 `{key: "deck.too_many_copies", params: {name_ja: "ミズチ", count: 5, max: 4}}`

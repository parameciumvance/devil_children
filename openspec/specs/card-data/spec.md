# card-data Specification

## Purpose
卡片的權威資料(由卡圖轉錄的 `data/cards.json`)、預組與卡圖資產。引擎、介面與 NPC 都只從這裡讀卡片定義。

## Requirements

### Requirement: 卡片資料檔
`data/cards.json` SHALL 是以卡號排序的卡片清單,每張卡 MUST 包含下列欄位:

- `id`(卡號,如 `FD-053`)、`name_ja`(卡面日文名)、`name_zh`(台灣代理版的中文卡名,MUST 與 `data/names_zh.json` 的對照相同;介面顯示卡名時用它,同名卡的判定仍用 `name_ja`)。
- `type`:`demon`(仲魔)、`spell`(降魔)、`equip`(魔裝)、`seal`(封魔)、`source`(魔源)。
- `attribute`:`holy` / `dark` / `heat` / `wind` / `water`,沒有屬性時為 null。
- `race`:仲魔的種族(卡面片假名),其他類型為 null。
- `cost`:`{red, blue, white}`,卡面左上的費用圖示數;封魔與魔源 MUST 全為 0。
- `attack` / `hp` / `score`:仲魔的數值,其他類型為 null。
- `attack_mod` / `hp_mod`:魔裝的加減值(卡面空白為 null,印「+0」為 0),其他類型為 null。
- `ability`:仲魔的特殊能力 `{kind: magic|finisher|barrier, name, barrier_attribute, cost}`,沒有時為 null。
- `source_gain`:魔源取得的魔力 `{red, blue, white}`,其他類型為 null。
- `effect_ja`:卡面日文效果文;費用圖示在文中以〔赤〕〔青〕〔白〕表示。
- `effect_zh`:效果文的中譯(用語依本專案的對照表;文中提到的卡名、與降魔卡同名的魔法名用代理版卡名,其餘魔法名與種族維持日文),只供閱讀,MUST NOT 作為實作依據;沒有效果文時為空字串。有 `effect_ja` 的卡 MUST 都有 `effect_zh`。
- `verified`:是否已由人對照卡圖確認全部欄位;`review_notes`:轉錄時讀不準的地方。

#### Scenario: 仲魔卡
- **WHEN** 讀取 FD-053 ミズチ
- **THEN** `type` 為 `demon`、`attribute` 為 `water`、`cost` 為 `{red: 1, blue: 0, white: 1}`、`attack` 20、`hp` 20、`score` 2

#### Scenario: 魔源卡
- **WHEN** 讀取 FD-161 マッカ
- **THEN** `type` 為 `source`、`cost` 全為 0、`source_gain` 為 `{red: 0, blue: 0, white: 3}`

### Requirement: 載入時驗證
`devil.cards.load_cards()` SHALL 在欄位缺漏、列舉值不合法、卡號重複,或欄位與類型不符(例如非仲魔卡有 `attack`)時拋出例外,而不是帶著錯誤資料開局。

#### Scenario: 類型與欄位不符
- **WHEN** `cards.json` 中一張 `spell` 卡的 `hp` 不是 null
- **THEN** `load_cards()` 拋出例外,訊息包含該卡號

### Requirement: 預組
`data/decks/*.json` SHALL 各定義一副預組 `{id, name, cards: [{id, count}]}`。每副預組 MUST 合乎構築規則:總張數 40 張以上、魔源以外的同名卡 4 張以內,且只使用 `cards.json` 中存在的卡。

#### Scenario: 預組合法
- **WHEN** 載入 `data/decks/` 下的每副預組
- **THEN** 張數 ≥ 40、魔源以外每種卡 ≤ 4 張,且每個卡號都存在於 `cards.json`

### Requirement: 卡圖資產
卡圖 SHALL 由 `tools/sync_card_images.py` 從卡圖資料夾複製到 `frontend/assets/cards/<卡號>.webp`;同卡號有多張異圖時取第一張非異圖版本。卡圖不進 git。

#### Scenario: 同步卡圖
- **WHEN** 對 `cards.json` 的全部卡號執行同步
- **THEN** 每個卡號都有 `frontend/assets/cards/<卡號>.webp`

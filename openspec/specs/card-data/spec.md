# card-data Specification

## Purpose
卡片的權威資料(由卡圖轉錄的 `data/cards.json`)、預組與卡圖資產。引擎、介面與 NPC 都只從這裡讀卡片定義。

## Requirements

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

### Requirement: 載入時驗證
`devil.cards.load_cards()` SHALL 在欄位缺漏、列舉值不合法、卡號重複,或欄位與類型不符(例如非仲魔卡有 `attack`)時拋出例外,而不是帶著錯誤資料開局。

#### Scenario: 類型與欄位不符
- **WHEN** `cards.json` 中一張 `spell` 卡的 `hp` 不是 null
- **THEN** `load_cards()` 拋出例外,訊息包含該卡號

### Requirement: 卡圖資產
卡圖 SHALL 由 `tools/sync_card_images.py` 從卡圖資料夾複製到 `frontend/assets/cards/<卡號>.webp`;同卡號有多張異圖時取第一張非異圖版本。卡圖不進 git。

#### Scenario: 同步卡圖
- **WHEN** 對 `cards.json` 的全部卡號執行同步
- **THEN** 每個卡號都有 `frontend/assets/cards/<卡號>.webp`

### Requirement: 核對狀態
每張卡 MUST 有 `verified`(布林)與 `verified_basis`:`verified` 為 true 表示這張卡的資料可以信任,此時 `verified_basis` MUST 是 `image`(讀不準的欄位與官方卡表沒有的欄位已由人對照卡圖確認,其餘欄位與官方卡表一致)或 `official`(沒有需要人看的欄位;依據是轉錄與官方卡表一致,沒有人看過卡圖);`verified` 為 false 時 `verified_basis` MUST 是 null。兩者不一致或 `verified_basis` 是其他值時,`load_cards()` MUST 拋出例外。`review_notes` 記錄轉錄時讀不準的地方。

一張卡需要人做的核對 SHALL 依下列規則決定:有實質的 `review_notes`(只記錄轉錄格式的註記不算)需要「逐張核對」;類型是降魔、魔裝或封魔的需要「屬性圖示」核對。核對的結果 SHALL 記在 `data/card_review.json`:`detail` 與 `icon` 是已確認正確的卡號清單,`issues` 是待修清單 `{id, stage, note}`;同一張卡同一個階段只留最後一次的結果。`data/cards.json` 的 `verified` / `verified_basis` MUST 等於依這份記錄推導的結果:有待修問題的卡為未核對;不需要人看的卡為 `official`;需要的核對全部確認的卡為 `image`;其餘為未核對。

#### Scenario: 不需要人看的仲魔
- **WHEN** 一隻仲魔沒有實質的 `review_notes`,也沒有待修問題
- **THEN** 它是 `verified: true`、`verified_basis: "official"`

#### Scenario: 兩個階段都要
- **WHEN** 一張有 `review_notes` 的降魔只確認了逐張核對
- **THEN** 它仍是未核對;屬性圖示也確認後才是 `verified_basis: "image"`

#### Scenario: 標成有問題
- **WHEN** 已確認的卡在同一個階段改標成有問題並寫了說明
- **THEN** 它從已確認清單移除、進待修清單,變回未核對;卡片的其他欄位不變

#### Scenario: 欄位不一致
- **WHEN** `cards.json` 中一張卡 `verified` 為 true 而 `verified_basis` 是 null
- **THEN** `load_cards()` 拋出例外,訊息包含該卡號

### Requirement: 核對工具
`tools/card_review_server.py` SHALL 提供只在本機(127.0.0.1)使用的核對網頁,MUST NOT 是對戰服務的一部分。它 SHALL 有三個畫面:「屬性圖示」把需要看圖示的卡依記錄的屬性分組,顯示每張卡左下角的局部,可以把一組裡還沒看的全部標成正確、或把個別的卡標成有問題;「逐張核對」一次顯示一張卡的卡圖與欄位,`review_notes` 提到的欄位 SHALL 以底色標出,可以用鍵盤標成正確並跳到下一張還沒看的卡,或寫下說明標成有問題;「待修清單」列出所有標成有問題的卡,可以取消。每次操作 SHALL 立即更新 `data/card_review.json` 並依「核對狀態」重寫 `data/cards.json`;寫回的資料 MUST 通過載入驗證。工具 MUST NOT 修改卡片的其他欄位。不存在的卡號 MUST 回 404、該卡不需要的核對階段 MUST 回 422,資料不變。

#### Scenario: 標成正確
- **WHEN** 在逐張核對把一隻只需要逐張核對的仲魔標成正確
- **THEN** `cards.json` 中它變成 `verified: true`、`verified_basis: "image"`,進度顯示已看的張數加一

#### Scenario: 整組標成正確
- **WHEN** 屬性圖示的一組裡有一張已標成有問題,按下把其餘標成正確
- **THEN** 其餘的卡記為已確認,有問題的那張不變

#### Scenario: 不需要的階段
- **WHEN** 對不需要逐張核對的卡送出逐張核對的結果
- **THEN** 回應 422,`cards.json` 與進度檔不變

### Requirement: 收錄範圍
`data/cards.json` SHALL 收錄:降魔傳的 FD-001–163 與其轉卡機版 FC-001–042(205 張);真王封印與其轉卡機版的第一批 62 張(SD-000–002、005、006、012、015–017、019–029、032–034、036、037、040、042–050;SC-002、003、006–010、012、013、016–021、023–025、027–032、034–036)。共 267 張。不同卡號的卡 MAY 有相同的 `name_ja`(FC-001 クール、FC-005 ベール 與 FD 的同名卡數值不同);同名卡的張數上限 MUST 以 `name_ja` 跨卡號累計。

#### Scenario: 同名不同號合計超過上限
- **WHEN** 牌組有 FD-001 クール 3 張與 FC-001 クール 2 張
- **THEN** 牌組驗證回報同名卡 5 張、最多 4 張

#### Scenario: 同名不同號合計在上限內
- **WHEN** 牌組有 FD-001 クール 2 張與 FC-001 クール 2 張,其餘合法
- **THEN** 牌組驗證沒有問題

#### Scenario: 收錄的卡都有效果
- **WHEN** 載入全部卡片
- **THEN** 共 267 張,每一張都已實作

### Requirement: 各語言的卡片文字
每個介面語言 SHALL 有一份 `data/cards.<lang>.json`(目前有 `zh-TW`、`zh-CN`、`ja`、`en`),內容是卡號 → `{name, effect, magic, race}`,只供顯示,MUST NOT 作為實作依據:

- `name`:卡名。`zh-TW` 是台灣代理版的卡名,MUST 與 `data/names_zh.json` 的對照相同。
- `effect`:效果文的譯文;沒有效果文時為空字串。`zh-TW` 由 `tools/translate_effects.py` 從 `effect_ja` 產生(用語依本專案的對照表;文中的卡名、與降魔卡同名的魔法名用代理版卡名,其餘魔法名與種族維持日文)。
- `magic`:仲魔的魔法名(沒有魔法時為 null);`zh-TW` 只有與降魔卡同名的換成代理版卡名,其餘維持日文。
- `race`:仲魔的種族(其他類型為 null);`zh-TW` 維持日文。

`zh-CN` SHALL 由 `zh-TW` 自動轉換產生,不手動編輯:卡名只轉字形(沿用代理版譯名),效果文轉成簡體字並沿用本專案的遊戲術語,日文部分(種族、未換成代理版卡名的魔法名)不變。

`ja` SHALL 由 `data/cards.json` 產生,不手動編輯:`name`、`effect`、`magic`、`race` 分別等於卡面的 `name_ja`、`effect_ja`、魔法名、種族。

`en` SHALL 由 `tools/translate_effects_en.py` 產生,不手動編輯:`name` MUST 與 `data/names_en.json` 的對照相同;`effect` 以規則式翻譯從 `effect_ja` 產生,文中的卡名與魔法名用英文名;`magic` 與 `race` 是英文的魔法名與種族名。`en` 的內容 MUST NOT 含有假名或漢字;工具遇到沒譯到的文字 MUST 報錯,不得輸出。

每份 MUST 涵蓋 `cards.json` 的全部卡號,有 `effect_ja` 的卡 `effect` MUST 不是空字串。

#### Scenario: 繁中卡名
- **WHEN** 讀取 `data/cards.zh-TW.json` 的 FD-053
- **THEN** `name` 等於 `data/names_zh.json` 中 FD-053 的卡名

#### Scenario: 涵蓋全部卡號
- **WHEN** 比對 `data/cards.zh-TW.json`、`data/cards.zh-CN.json`、`data/cards.ja.json`、`data/cards.en.json` 與 `data/cards.json` 的卡號
- **THEN** 五者的卡號集合相同

#### Scenario: 簡中由繁中轉換
- **WHEN** 以轉換工具重新產生簡中卡片文字
- **THEN** 結果與 `data/cards.zh-CN.json` 相同;FD-053 的 `name` 是代理版卡名的簡體字形,種族維持日文

#### Scenario: 日文是卡面原文
- **WHEN** 讀取 `data/cards.ja.json` 的 FD-001
- **THEN** `name` 是「クール」,`effect` 等於 `cards.json` 的 `effect_ja`,`magic` 是「アギラオ」

#### Scenario: 英文卡片文字
- **WHEN** 讀取 `data/cards.en.json` 的 FD-001
- **THEN** `name` 是「Cool」,`magic` 是「Agilao」,`effect` 是英文且提到 Fire 的傷害,全部欄位沒有假名或漢字

#### Scenario: 英文沒譯到時報錯
- **WHEN** `cards.json` 新增一張效果文句型沒有規則可以對應的卡,執行英文工具
- **THEN** 工具報錯並指出該卡號,不寫出 `data/cards.en.json`

### Requirement: 牌組檢查的結果
`validate_deck()` SHALL 以結構化的問題清單回報不合法之處,每一項是 `{key, params}`:`deck.unknown_card {card}`、`deck.bad_count {card}`、`deck.too_many_copies {name_ja, count, max}`、`deck.too_few {total, min}`。中文說明由前端依 key 查表,MUST NOT 在 Python 端組成。

#### Scenario: 同名卡過多
- **WHEN** 檢查含 5 張ミズチ的牌組
- **THEN** 問題清單含 `{key: "deck.too_many_copies", params: {name_ja: "ミズチ", count: 5, max: 4}}`

### Requirement: 入門組與主題組
`data/decks/*.json` SHALL 各定義一副預組 `{id, name, order, cards: [{id, count}]}`。每副預組 MUST 合乎構築規則:總張數 40 張以上、魔源以外的同名卡 4 張以內,且只使用 `cards.json` 中存在的卡。`load_decks()` SHALL 依 `order`(由小到大)排列預組,`/api/decks` 與首頁、構築頁的選單都照這個順序。

預組 SHALL 有兩類:

- 入門組:`starter`「初始之試煉」一副,排在最前面。只用香草仲魔、結界仲魔與簡單效果的卡,五種卡片都有;仲魔 MUST 混合熱、水、風,任何一種屬性都 MUST NOT 超過五分之二。
- 主題組:`theme-magic`「魔法連發」、`theme-sleep`「夢魘沉睡」、`theme-oni`「羅剎狂怒」、`theme-blade`「神兵突襲」、`theme-fusion`「降伏合體」、`theme-giant`「巨神降臨」,依這個順序排在入門組之後。每副以互相搭配的卡組成一種戰術,FD 與 FC 的卡混用;任何一種屬性的仲魔都 MUST NOT 超過全部仲魔張數的一半。

#### Scenario: 預組合法
- **WHEN** 載入 `data/decks/` 下的每副預組
- **THEN** 張數 ≥ 40、魔源以外每種卡 ≤ 4 張,且每個卡號都存在於 `cards.json`

#### Scenario: 預組的順序
- **WHEN** 請求 `GET /api/decks`
- **THEN** 依序是 `starter`、`theme-magic`、`theme-sleep`、`theme-oni`、`theme-blade`、`theme-fusion`、`theme-giant`

#### Scenario: 主題組不是單一屬性
- **WHEN** 檢查每副主題組的仲魔
- **THEN** 每種屬性的張數都不超過全部仲魔張數的一半

#### Scenario: 入門組不會被一種結界擋住
- **WHEN** 檢查 `starter` 的仲魔
- **THEN** 熱、水、風都有,每種屬性不超過全部仲魔張數的五分之二

### Requirement: 收錄產品
`data/cards.json` 的每張卡 SHALL 有 `sets`:收錄該卡的產品代號清單,至少一個,不重複。代號有 `goumaden`(降魔傳,包含補充包、黑之傳承與赤之傳承兩款基本包、轉卡機版)與 `maohfuin`(真王封印,包含轉卡機版);載入時遇到缺少、空的、重複或未知的代號 MUST 報錯。

#### Scenario: 降魔傳的卡
- **WHEN** 載入卡片資料
- **THEN** FD-001–163 與 FC-001–042 的 `sets` 都是 `goumaden`

#### Scenario: 真王封印的卡
- **WHEN** 載入卡片資料
- **THEN** SD 與 SC 的 `sets` 都是 `maohfuin`

#### Scenario: 未知的產品代號
- **WHEN** 某張卡的 `sets` 有不在清單中的代號
- **THEN** 載入失敗,錯誤訊息指出卡號

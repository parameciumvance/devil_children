## MODIFIED Requirements

### Requirement: 預組與卡片資料
`GET /api/decks` SHALL 回傳預組清單 `[{id, name, count, cards: [{id, count}]}]`;`GET /api/cards` SHALL 回傳全部卡片定義(`data/cards.json` 的欄位,另加 `implemented`:該卡的效果已由引擎實作,或該卡不需要效果實作時為 true),供前端顯示數值與卡面原文。`GET /api/card-text/{lang}` SHALL 回傳 `data/cards.<lang>.json` 的內容(顯示用的卡名、效果文、魔法名、種族);沒有該語言時 MUST 回 404 `lang.not_found`。

#### Scenario: 列出預組
- **WHEN** 請求 `GET /api/decks`
- **THEN** 回應含 `trial-heat` 與 `trial-water-wind`,張數各 40,`cards` 的張數合計等於 `count`

#### Scenario: 效果是否已實作
- **WHEN** 請求 `GET /api/cards`
- **THEN** 降魔殿 FD-001–163 與 FC-001–042 的 `implemented` 都是 true

#### Scenario: 卡片文字
- **WHEN** 請求 `GET /api/card-text/zh-TW`
- **THEN** 回應涵蓋全部卡號,FD-053 的 `name` 是代理版卡名;請求 `GET /api/card-text/xx` 時回應 404 `lang.not_found`

## ADDED Requirements

### Requirement: 錯誤回應的參數
伺服器回應錯誤時 SHALL 回傳 `{code, reason, message, params}`:`params` 是讓前端組出說明的資料(沒有時為 `{}`);同一個錯誤碼有幾種說明時 `reason` 區分是哪一種(例如 `spell.no_effect` 的 `no_hand`),只有一種時為 `null`;`message` 是伺服器端的中文說明,只在前端沒有翻譯時使用。說明含動態內容(卡號、數字、模式等)的錯誤 MUST 把該內容放在 `params`。`deck.invalid` 的 `params` MUST 是 `{player, problems}`(`problems` 見 card-data「牌組檢查的結果」)。

#### Scenario: 牌組不合法
- **WHEN** 以含 5 張ミズチ的自訂牌組建房
- **THEN** 回應 422,`code` 為 `deck.invalid`,`params.problems` 含 `deck.too_many_copies`

#### Scenario: 同一個錯誤碼的不同說明
- **WHEN** 只指定一副牌組建本機房
- **THEN** 回應 422,`code` 為 `deck.bad_request`,`reason` 為 `two_decks`

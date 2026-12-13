## Why

「入門・熱之試煉」的仲魔全是熱屬性,對上【結界熱】就打不進去,不適合新手。五副屬性組只是把同屬性的卡放在一起,卡與卡之間沒有搭配的效益。使用者 2026-12-13 要求:入門牌組整合成一副、不要單一屬性主題;預組改成屬性以外的主題;NPC 的牌組要有「隨機」選項並作為預設。

## What Changes

- 兩副入門組換成一副 `starter`「初始之試煉」,熱、水、風混合。
- 五副屬性組(`attr-*`)換成六副以戰術為主題的 `theme-*`:魔法連發、夢魘沉睡、羅剎狂怒、神兵突襲、降伏合體、巨神降臨。
- 首頁對 NPC 時,NPC 的牌組多一個「隨機」選項,而且是預設;開始時從預組抽一副。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 預組。
- `battle-ui`: 選擇牌組。
- `battle-api`、`online-room`、`deck-builder`: 情境中的預組 id 與名稱。

## Impact

- `data/decks/`、`frontend/app.js`、`frontend/i18n/*.json`、`tests/`。**BREAKING**:以 `trial-*`、`attr-*` 開局的 API 呼叫會得到 `deck.not_found`。測試用的固定牌組移到 `tests/decks/`。

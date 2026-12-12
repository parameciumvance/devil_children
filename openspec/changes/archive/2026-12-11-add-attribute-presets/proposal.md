## Why

FC 收錄之後只有兩副預組,而且刻意只用香草與簡單效果的卡;想試新卡、新機制(魔力池、オニ、聖闇的必殺與氣絕降魔、交涉、ランド等)的人得自己組 40 張,NPC 房也只能選這兩副或自訂牌組。使用者 2026-12-10 決定:依屬性各做一副 FD / FC 綜合的預組,舊的兩副保留、名稱標明是入門組。

## What Changes

- 新增五副屬性預組:熱之魔道、水之魔道、風之魔道、聖之魔道、闇之魔道(`attr-heat`、`attr-water`、`attr-wind`、`attr-holy`、`attr-dark`)。仲魔以該屬性為主,FD 與 FC 混用;各種戰術分散到適合的屬性。
- 舊預組改名「入門・熱之試煉」「入門・水風之試煉」;id 不變。
- 預組加 `order` 欄位,選單依它排列:入門組在前(首頁兩個選單的預設仍是兩副入門組),屬性組依熱、水、風、聖、闇。
- 以 NPC 互打量測平衡,目標:五副屬性組兩兩 50 局,勝率都在 40–60%。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 預組的種類、`order` 與順序。
- `deck-builder`: 「從預組複製」的範例名稱改成入門組的新名稱。

## Impact

- `data/decks/`(兩副改名、加 `order`;新增五副)、`src/devil/cards.py`(`Deck` 加 `order`,`load_decks` 排序)、測試(預組的順序、屬性比例、合法)。
- 前端不改:選單本來就照 `/api/decks` 的順序。
- `docs/pending-decisions.md` K6 更新。

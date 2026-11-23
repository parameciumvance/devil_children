## Context

gash_card_battle 的做法:牌組存 localStorage、伺服器零儲存、文字碼作為交換格式、開局時把牌組內容送給伺服器驗證。沿用同一個方向,但這個遊戲的構築規則簡單得多(沒有頁位),所以介面是「卡池 + 清單」。

## Goals / Non-Goals

**Goals**:組牌、存檔、交換牌組、用自訂牌組開局(本機雙方與 NPC)。
**Non-Goals**:帳號與雲端儲存;牌組強度分析;FC 與後續系列的卡。

## Decisions

- **儲存**:`localStorage["dc-decks"] = [{id, name, cards: [{id, count}], updated_at}]`。不合法的牌組也可以存(編輯到一半),但首頁的選單只列合法的。
- **開局**:`POST /api/rooms` 的 `decks` 每個元素是預組 id(字串)或 `{name?, cards: [{id, count}]}`。伺服器不信任前端的驗證,一律跑 `validate_deck`;格式錯是 `deck.bad_request`,違反構築規則是 `deck.invalid`(訊息列出每一條)。
- **牌組碼**:`DC1:` + 以逗號分隔的 `卡號x張數`(依卡號排序)。純文字、可讀、可以手改;不含牌組名稱。替代方案是 base64 壓縮,163 張卡的規模不需要。
- **同名卡**:`validate_deck` 與前端都以 `name_ja` 累計(魔源不限)。FD 內沒有同名不同號的卡,這是為 FC 再版預留。
- **介面**:左邊卡池(類型 / 屬性的篩選鈕 + 搜尋卡號、卡名、種族、效果文),點卡加一張,右鍵或「詳」放大;右邊依類型分組的清單,每列有 − / +;上方顯示張數與違規訊息。窄螢幕改成上下排。
- 行為決定見 `docs/pending-decisions.md` K 節。

## Risks / Trade-offs

- [localStorage 被清掉就沒了] → 提供牌組碼匯出。
- [前後端各有一份構築規則] → 規則只有兩條;伺服器是最後裁決,前端只是即時提示。

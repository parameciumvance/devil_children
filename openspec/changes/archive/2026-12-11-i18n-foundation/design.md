## Context

- 前端是沒有框架的 JS(`app.js`、`anim.js`、`decks.js`),中文直接寫在程式裡;行動記錄 `describe(e)` 以 switch 組中文句子。
- 卡名:`cardName(def)` 回 `def.name_zh || def.name_ja`;效果譯文 `effect_zh` 由 `tools/translate_effects.py` 規則式產生並寫回 `cards.json`。
- 伺服器錯誤是 `{code, message}`,`message` 是中文;`validate_deck()` 回中文字串清單,同名卡的訊息用到 `names_zh.json`。前端 `decks.js` 另有一份 `validateDeckCards`,自己組中文訊息。
- 參考 gash_card_battle:`frontend/i18n/{languages,zh-TW,zh-CN,ja,en}.json`、`t(key, params)` 以 `{name}` 代換、`detectLang()`(localStorage → 瀏覽器偏好,簡中別名特別處理)、切換時重新載入;卡片文字 `data/cards.<lang>.json`;`tools/build_zh_cn.py` 以 opencc 轉簡中;`tests/test_i18n_languages.py`。

## Goals / Non-Goals

**Goals:** 之後加一個語言只要加字典檔、卡片文字檔與 `languages.json` 的一列;本 change 完成時畫面與現在相同(只多一個只有繁中的語言選單)。

**Non-Goals:** 簡中、日文、英文的內容(後續三個 change);各語言的用語表(英文 change 時定);卡圖的在地化。

## Decisions

### 字典與 `t()`

- 照 gash:`t(key, params)` 查 `DICT`,`{name}` 代換;查不到時回 key 本身(畫面上看得出漏了)。
- key 依區域命名:`ui.*`(介面)、`log.*`(行動記錄)、`anim.*`(浮動文字)、`prompt.*`(等待中的選擇)、`error.<code>`(錯誤)、`deck.*`(牌組檢查與預組名)、`term.*`(屬性、狀態、類型、區域等列舉)。
- `index.html` 的靜態文字以 `data-i18n` 屬性標記,載入後由程式填入。
- 載入順序:`languages.json` → `detectLang()` → 該語言的字典與卡片文字 → 第一次 render。字典載入失敗時退回 `zh-TW`。

### 行動記錄

- 每種事件一個(或少數幾個)句型 key,例如 `log.magic_used` = `{player}的 {demon} 使用魔法 {magic}{target},變成橫置`;句中的子片段(「(對 X)」)也是 key,不在程式裡接中文。
- 合成行(連續 `card_trashed`)與 `describeDebug` 一起改。
- 驗收:改寫前後以同一批事件(既有測試與隨機對局產生)比對 `describe()` 的輸出,繁中必須逐字相同。

### 卡片文字

- `data/cards.zh-TW.json`:`{卡號: {name, effect, magic, race}}`,依卡號排序。`name` 來自 `names_zh.json`、`effect` 由 `translate_effects.py` 產生、`magic` 照現行規則(與降魔卡同名的換成代理版卡名)、`race` 維持日文。
- 由 API `GET /api/card-text/{lang}` 提供,不把 `data/` 掛成靜態目錄(避免連帶公開 `card_review.json` 等)。
- 前端 `CARD_TEXT[id]`;`cardName(def)` 改成 `CARD_TEXT[def.id]?.name || def.name_ja`。
- `cards.json` 移除 `name_zh`、`effect_zh`;`Card` dataclass 與驗證跟著改。`translate_effects.py` 改寫 `cards.zh-TW.json`,不再動 `cards.json`。核對工具若用到中文名,改讀新檔。

### 錯誤

- 回應 `{code, reason, message, params}`;`IllegalCommand`、`RoomError` 加 `params`(預設 `{}`)與 `reason`(預設 `None`)。
- 同一個錯誤碼底下原本就有好幾種說明(`spell.no_effect` 23 種、`target.invalid` 12 種、`attack.target` 4 種等 12 個錯誤碼),只用錯誤碼查表會把「沒有手牌可以捨」變成籠統的一句。所以這些錯誤每一處都帶 `reason`(例:`spell.no_effect` + `no_hand`),前端依序查 `error.<code>.<reason>`、`error.<code>`,都沒有時用 `message`。錯誤碼本身不變(測試以錯誤碼精確比對,不受影響)。
- 說明含動態內容的錯誤都把內容放進 `params`:`deck.invalid`(`{player, problems}`)、`command.unknown`(`{type}`)、`card.wrong_type`(`{expected}`,前端換成類型名稱)、`spell.no_effect` + `hand_short`(`{need}`)、`deck.not_found`(`{deck}`)、`lang.not_found`(`{lang}`)、`room.mode_unsupported`(`{mode}`)、金手指的 `debug.bad_card`(`{card}`)、`debug.bad_op`(`{op}`)、`debug.bad_value`(`{key}` 或 `{max}`)。
- 所有錯誤(引擎、效果、API、房間)都要有繁中翻譯,由測試以 AST 列舉原始碼中每個 `IllegalCommand` / `RoomError` 的 `error.<code>[.<reason>]` 檢查;同一個錯誤碼有幾種說明時,測試也檢查每一處都帶 `reason`。
- 錯誤提示的格式改成「說明(錯誤碼)」:原本 `message` 是 `IllegalCommand` 的字串形式(`turn.not_yours: 不是你的回合`),畫面上錯誤碼出現兩次;改用字典後只出現一次。這是本 change 唯一刻意改變的畫面文字。
- `validate_deck()` 回 `[{key, params}]`;`name_ja` 交給前端以卡片文字查目前語言的卡名。前端 `validateDeckCards` 改回同樣的結構,兩邊共用同一組 `deck.*` key。
- `deck.*` 的繁中沿用原本前端的句子(全形冒號);伺服器的 `problem_message` 只是沒有翻譯時的退路。

### 列舉與片段

- 屬性、區域、狀態、類型、勝因、送墓理由、魔力顏色、封魔時機、打出方式等列舉放在 `term.<group>.<key>`,字典載入後由 `loadTerms()` 填進原本的 `ATTR`、`ZONE` 等物件,沿用原本的查表寫法。
- 等待中的選擇的說明放在 `prompt.reason.<reason>`(加一層 `reason`,避免伺服器的 reason 名稱和其他 `prompt.*` key 撞名)。
- 句中要放粗體卡名等 DOM 節點時用 `tNodes(key, params)`,回傳字串與節點的陣列。
- 魔法名(`ability.name`、事件的 `magic`)目前畫面顯示日文,本 change 不改;`cards.<lang>.json` 的 `magic` 留給之後的語言使用。

### 語言選單與偵測

- 照 gash 的 `detectLang`:localStorage(`dc-lang`)→ 瀏覽器偏好(簡中別名 → `zh-CN`,其他依主語言)→ 都對不上時 `zh-TW`(gash 是英文;本專案目前只有繁中,完成英文 change 時再改成英文)。
- 選單放首頁與構築頁頂列;切換寫入 localStorage 後重新載入。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 支援繁中、簡中、日文、英文,和 gash 一樣 | Project Decision(使用者 2026-12-09) | — |
| 多語排在部署之前 | Project Decision(使用者 2026-12-11) | — |
| 卡片文字拆成 `cards.<lang>.json`,`cards.json` 只留日文權威資料 | Project Decision(使用者 2026-12-11,選項 A) | 與 gash 一致;譯文只供閱讀的規則落實在檔案結構 |
| 分四個 change:基礎 + 繁中抽出 → 簡中 → 日文 → 英文 | Inferred(agent 2026-12-11,使用者同意開這個 change) | 第一個 change 畫面不變,便於驗證 |
| 卡片文字用 API 提供,不掛 `data/` | Inferred(agent 2026-12-11) | `data/` 有核對記錄等不需要公開的檔 |
| 都對不上時預設繁中(英文 change 後改成英文) | Inferred(agent 2026-12-11) | 目前只有繁中;gash 的預設是英文 |
| 伺服器 `message` 保留中文,當作沒有翻譯時的退路 | Inferred(agent 2026-12-11) | 漏翻時至少看得懂;API 使用者(測試、除錯)也看得懂 |
| 同一個錯誤碼的不同說明以 `reason` 區分,錯誤碼不變 | Inferred(agent 2026-12-11) | 只用錯誤碼查表會讓說明變籠統;改錯誤碼會牽動大量以錯誤碼比對的測試 |
| 錯誤提示改成「說明(錯誤碼)」,不再重複錯誤碼 | Inferred(agent 2026-12-11) | 原本的重複來自 `IllegalCommand` 的字串形式,不是刻意設計 |

## Risks / Trade-offs

- 抽字串的量大(約 450 行含中文),漏抽的字串在其他語言會變成中文 → 字典完整的測試只能抓到「用了 key 但字典沒有」,抓不到「沒用 key」;以掃描前端原始碼中殘留的中日文字(排除註解)的測試補上。
- 行動記錄改寫容易改變繁中句子 → 以改寫前後的逐字比對驗收。
- `cards.json` 的欄位移除會影響所有讀 `name_zh` 的地方(引擎的錯誤訊息、核對工具、NPC 除錯)→ 以 grep 列出並逐一改。

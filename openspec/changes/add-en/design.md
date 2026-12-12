## Context

- 加一個語言要準備三樣:字典 `frontend/i18n/<lang>.json`、卡片文字 `data/cards.<lang>.json`,以及 `languages.json` 的一列。`tests/test_i18n.py` 會檢查各語言字典的 key 與 `{參數}` 和繁中一致,也檢查卡片文字涵蓋全部卡號。
- 這套卡牌沒有英文版,也沒有英文說明書,卡名、效果文、規則用語都要自己翻。
- 卡片共 205 張,其中 176 張有效果文,不重複的效果文有 138 種。繁中效果文由 `tools/translate_effects.py` 產生:以整句對照的規則,把 `effect_ja` 轉成繁中,還有假名沒譯到就報錯。新增卡片時補規則重跑即可。
- 玩家名稱 `P(i)` 依模式不同:NPC 房是「NPC」,線上房是「你 / 對手」,本機房是「玩家 N」。句型裡同一個 `{player}` 會代入這幾種名稱。英文的「You」不能接第三人稱動詞,也不能加 `'s`,中文、日文沒有這個問題。
- 魔法名目前一律顯示日文(`ability.name`,事件的 `magic` 欄也是日文)。卡片文字的 `magic` 欄還沒用到。
- `FALLBACK_LANG` 目前是 `zh-TW`,註解寫明英文完成後改成 `en`。

## Goals / Non-Goals

**Goals:**
- 英文玩家可以完整使用介面、讀懂每張卡。
- 用語前後一致。
- 語言對不上時預設英文。

**Non-Goals:**
- 母語者等級的潤稿。
- 伺服器 `message` 的英文。
- 種族與魔法名以外的卡面圖示說明。

## Decisions

### 卡名

- `data/names_en.json`:卡號 → 英文卡名,手寫,涵蓋全部卡號。同名卡(不同卡號)的英文名相同。
- 方針,依序套用:
  1. 女神轉生系列有通用英文名的仲魔,用該名稱(Pixie、Jack Frost、Lucifer、Odin、Michael、Fenrir…)。
  2. 名稱是女神轉生技能的降魔與魔法,用系列的英文技能名(Agi / Agilao、Bufu / Bufula / Mabufu、Zio / Zionga / Mazio、Zan / Zanma、Hama、Mudo / Mudoon、Dia / Diarahan、Patra / Me Patra、Tarukaja、Sukukaja、Tarunda、Sukunda、Dekaja、Marin Karin、Recarm、Dormina…)。
  3. 本作原創的仲魔、道具、地點:有意思的依意思翻譯(とけいウサギ → Clock Rabbit、銅のナイフ → Copper Knife),純音譯的名字用羅馬拼音。
  4. 人物用羅馬拼音,姓名依英文順序(甲斐 刹那 → Setsuna Kai)。
  5. 魔源:マッカ → Macca、マグネタイト → Magnetite(系列通用名),魔石 → Magic Stone。
- 狀態全部是 Inferred。卡名清單寫完後請使用者抽看。

### 效果文

- 新工具 `tools/translate_effects_en.py`,結構照 `translate_effects.py`:
  - 規則是整句對照的正規表示式,數字、屬性、卡名以群組帶入。
  - 文中提到的卡名換成 `names_en.json` 的英文名;魔法名換成英文魔法名(工具內的對照表)。
  - 輸出中還有假名或漢字時報錯,所以新增卡片時一定要補規則。
- 輸出 `data/cards.en.json`:`{name, effect, magic, race}`,格式同其他語言。`race` 用英文種族名(見用語表)。測試檢查檔案等於工具產生的結果。
- 效果文的寫法:
  - 用卡牌遊戲常見的祈使句(「Deal 30 Fire damage to any 1 Demon.」)。
  - 【魔法】【必殺】【結界】寫成 `[Magic]`、`[Finisher]`、`[Barrier]`。
  - 「〜できる」譯成 may,「選ぶ」譯成 choose,保留可選與由誰選的語意。

### 用語

這套卡牌沒有英文版,下表由 agent 訂定(Inferred);屬性與種族由使用者決定。

| 本專案(繁中) | 英文 | 依據 / 狀態 |
|---|---|---|
| 魔力戰士 | Master | 日文「マスター」 |
| 玩家 N / 你 / 對手 | Player N / You / Opponent | 座位名稱 |
| 仲魔 | Demon | 系列英文版把仲魔稱為 demon |
| 降魔 / 魔裝 / 封魔 / 魔源 | Spell / Equip / Seal / Source | 程式識別字 |
| 魔法 / 必殺 / 結界 | Magic / Finisher / Barrier | 程式識別字 |
| 交戰區 / 備戰區 | Battle Circle / Bench | 日文「バトルサークル」「ベンチ」 |
| 上 / 下魔力場 | Upper / Lower Mana Field | 日文「上の魔力場」 |
| 墓地、送進墓地 | Trash、put into the Trash | 日文「トラッシュ」 |
| 牌堆 / 手牌 | Deck / Hand | — |
| 氣絕 / 傷害標示 / 得點 | faint / damage counter / points(得點區:Score) | 日文「気絶」「ダメージカウンター」 |
| 調和 / 合體 / 交涉 | Harmonize / Fusion / Negotiate | 日文「ハーモナイズ」;fusion 是系列英文用語 |
| 沉睡 / 橫置 / 直立 | Asleep / Tapped / Untapped | 卡面「横にする」= tap |
| 應戰 | Intercept | 程式識別字 |
| 擲骰 | roll the die | — |
| 回合 / 費用 | turn / cost | — |
| 魔力顏色 紅 / 藍 / 白 | Red / Blue / White | 卡面「魔力〔赤〕」 |
| 屬性 聖 / 闇 / 熱 / 風 / 水 | Holy / Dark / Fire / Wind / Water | 「熱」譯成 Fire(使用者 2026-12-12 決定;系列英文版的火炎屬性是 Fire,程式識別字仍是 `heat`) |
| 種族 カミ / テンシ / アクマ / ヨウマ / レイ / オニ / リュウ / ミュート / ボス | God / Angel / Fiend / Yoma / Spirit / Oni / Dragon / Mute / Boss | 使用者 2026-12-12 確認;アクマ不譯成 Demon,以免和「仲魔」撞名;ミュート照音譯 |
| 封魔的翻開 / 蓋著 | reveal / face-down | — |
| 牌組 / 預組 / 牌組構築 / 牌組碼 | Deck / Preset deck / Deck Builder / Deck code | — |
| 金手指 | Cheats | 本機房的測試工具 |
| 投降 | Concede | 卡牌遊戲常用說法 |

### 句型

- **人稱**:同一個 `{player}` 會代入 You、Opponent、NPC、Player N,所以英文句型不能依人稱變化:
  - 行動記錄一律用過去式(「{player} summoned “{card}” to the {zone}」),過去式不必依主詞變化。
  - 不寫 `{player}'s`,也不寫 `of {player}`(「of You」不通),改寫成「“{demon}” ({player})」、「held by {player}」、「belonging to {player}」、「for {player}」。
  - 玩家名稱後面不接第三人稱現在式(「You goes」「You has」),改用過去式或 will。
  - 測試檢查 `en.json` 裡,玩家類參數(`player`、`to`、`from`、`controller`、`owner`、`winner`)後面沒有直接接 `'s`。
- **卡名**:行動記錄裡的卡名加英文引號 “…”(對應日文的「」);封魔提示的卡名是 DOM 節點,不加。
- **複數**:`t()` 不支援複數。數量盡量放在不必變化的位置(「Deck: {n}」);避不開時寫 `card(s)`,照 gash 的做法。
- **標點**:清單分隔用「, 」,括號用半形「 (…)」;可有可無的片段(`log.frag.*`)自帶前導空白。

### 魔法名的顯示

- 新增 `magicName(def)`,回傳 `CARD_TEXT[id].magic || def.ability.name`。以下各處都改用它:選單的「魔法 X」、等待中的選擇「使用魔法 X」、卡片詳細的能力列、行動記錄 `log.magic_used`(由事件的仲魔查卡片定義;查不到時退回事件的 `magic`)。
- 所有語言一起改,不寫死語言代碼。
  - 繁中:只有與降魔卡同名的魔法名會變成代理版卡名(アギラオ → 灼熱之炎),和繁中效果文「【魔法】灼熱之炎」一致;其餘照舊顯示日文。
  - 日文:不變。
- 動畫浮動文字裡的魔法名一併檢查,改成同一個函式。

### 預設語言

- `FALLBACK_LANG` 改成 `en`。語言偵測的順序不變:選過的語言 → 瀏覽器偏好 → 預設。
- 字典載入失敗時退回的語言,也跟著變成英文。

### 字型

- `:lang(en)` 改用 `"Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", system-ui, sans-serif`。英文介面也全是英文卡名,不需要中文字型。`system-ui` 放後面:在 Linux 上它可能對到明體類字型,實測時退成等寬字體。

### 測試

- `en` 在語言清單,`names_en.json` 涵蓋全部卡號,`cards.en.json` 等於工具產生的結果。
- FD-001 的英文:`name` 是 Cool、`magic` 是 Agilao、`race` 是 Fiend,效果文提到 Fire damage。
- `en.json` 與 `cards.en.json` 沒有假名、漢字(全形標點也不行)。
- 指定 key 用了用語表的詞,例如 `term.zone.battle` 是「Battle Circle」、`term.type.spell` 是「Spell」。
- 玩家類參數後面沒有 `'s`、前面沒有 `of`,後面不接第三人稱現在式。
- 魔法名的顯示:放進瀏覽器檢查。英文時選單與行動記錄顯示 Agilao,繁中時顯示灼熱之炎。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 支援英文;完成後語言對不上時預設英文 | Project Decision(使用者 2026-12-09) | 見 todo.md |
| 英文效果文用規則式工具產生 | Inferred(agent 2026-12-12) | 和繁中一致;新增卡片時沒譯到會報錯,不會漏 |
| 卡名沿用女神轉生系列的英文名,原創的意譯或音譯 | Inferred(agent 2026-12-12) | 沒有官方英文版;系列名稱英文玩家認得 |
| 用語表(屬性、種族除外) | Inferred(agent 2026-12-12) | 沒有官方英文用語 |
| 屬性「熱」譯成 Fire | Project Decision(使用者 2026-12-12) | 系列英文版的火炎屬性是 Fire |
| 種族的英文名 God / Angel / Fiend / Yoma / Spirit / Oni / Dragon / Mute / Boss | Project Decision(使用者 2026-12-12) | アクマ譯成 Fiend 以免和 Demon 撞名 |
| 英文句型用過去式,不寫 `{player}'s` | Inferred(agent 2026-12-12) | 同一個句型要能代入 You 和第三人稱名稱 |
| 魔法名依目前語言顯示,所有語言一起改 | Inferred(agent 2026-12-12) | 英文不能顯示片假名;繁中因此和效果文一致 |

## Risks / Trade-offs

- agent 翻的英文與卡名可能不自然,或和玩家熟悉的名稱不同。→ 用語表與卡名清單請使用者抽看;之後回報的問題改 `en.json`、`names_en.json` 或工具的規則。
- 英文字串較長,按鈕和盤面標籤可能換行或溢出。→ 在瀏覽器檢查首頁、對局、構築頁,必要時改短譯文,不改版面。
- 規則式翻譯若遇到句型特殊的效果文,規則會很長。→ 需要時允許以單張卡號為鍵的整段對照,並在工具註明。

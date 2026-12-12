# card-data Design

## 資料來源與流程

- 權威來源是卡圖上的日文卡面。卡圖(megatenwiki 掃描)與舊 OCR 結果(`card_text/cards_bilingual.json`)在 Google Drive 的 `DevilChildrenTCG/`,不進 git;OCR 只當提示,缺費用與屬性。
- `data/cards.json` 由 agent 逐張看卡圖轉錄。核對用 `tools/card_review_server.py`(只在本機跑的網頁,http://127.0.0.1:8770;取代原本的靜態核對頁 `build/card_review.html`):
    - 規則在 `src/devil/card_review.py`。`needs(card)`:有實質的 `review_notes`(扣掉只記轉錄格式的兩種註記)要「逐張核對」(detail);降魔 / 魔裝 / 封魔要看「屬性圖示」(icon,官方卡表沒有這一欄)。兩者都不需要的(目前是 71 隻仲魔:FD 54、FC 17)直接是 `verified_basis: official`。
    - 核對的結果記在 `data/card_review.json`(`detail`、`icon` 兩份已確認的卡號清單與 `issues` 待修清單,進 git)。每次操作後 `apply()` 依它重算每張卡的 `verified` / `verified_basis` 並寫回 `cards.json`;`cards.json` 的這兩欄不手改,`tests/test_card_review.py` 檢查兩個檔一致。
    - 「有問題」只記進待修清單,不改資料;該卡維持未核對。修正由 agent 依清單改 `cards.json`(改之前列出差異給使用者),改完從清單移除、請使用者重看。
    - 屬性圖示頁把每張卡左下角裁下來依記錄的屬性分組,同組裡不一樣的一眼可見;逐張核對頁只把 `review_notes` 提到的欄位標色(`flagged_fields`:註記以「欄位: 說明」開頭)。
    - 核對結果(2026-12-08):使用者看完 109 張(逐張 69、屬性圖示 77),全部正確、待修清單是空的;163 張都是 `verified: true`(`image` 109、`official` 54)。交涉、合體卡左下的彩色箭頭 / 方塊圖示與沒有圖示的魔裝,確認記為無屬性。之後新增或修改卡片資料時,該卡要重新核對(從 `card_review.json` 的清單移除)。
    - FC 的核對結果(2026-12-10,change `add-fc-cards`):使用者看完 25 張(逐張 7:FC-001、002、003、004、006、007、010;屬性圖示 18:FC-025–042),待修清單是空的;205 張都是 `verified: true`(`image` 134、`official` 71)。
    - 卡圖只有 352×512(megatenwiki 的掃描,Google Drive 的原檔也是這個大小),效果文的小字放大後仍然模糊;逐張核對時效果文主要靠官方卡表的佐證。
- `src/devil/cards.py` 的 `load_cards()` / `load_decks()` 載入並驗證,結果快取;`validate_deck()` 回傳問題清單 `[{key, params}]`(`deck.unknown_card`、`deck.bad_count`、`deck.too_many_copies`、`deck.too_few`;同名卡以 `name_ja` 表示),說明由前端依目前語言組成,`problem_message()` 是伺服器端的繁中退路。
- 卡片範圍:降魔殿是 FD-001–FD-163(163 張)加 FC-001–FC-042(42 張)。OCR 資料把 FC 標成「魔殿復活」,但卡圖放在降魔殿資料夾,以使用者確認為準。FD 與 FC 都已收錄(205 張);最終支援全部系列。
- 顯示用的卡片文字(change `i18n-foundation`,2026-12-11)放在 `data/cards.<lang>.json`(卡號 → `{name, effect, magic, race}`,依卡號排序),`cards.json` 只留日文權威資料;由 `GET /api/card-text/{lang}` 提供(`load_card_text()`),不把 `data/` 掛成靜態目錄。目前有 `cards.zh-TW.json`、`cards.zh-CN.json`、`cards.ja.json`、`cards.en.json`。
- 簡中卡片文字(change `add-zh-cn`,2026-12-12)由 `tools/build_zh_cn.py` 從繁中自動轉換,不手改:卡名只用 OpenCC `t2s` 轉字形(沿用代理版譯名,沒有大陸代理版),效果文用 `tw2sp` 加工具內的保留 / 改寫詞表(例:「牠」→「它」);日文的種族與魔法名不受影響。屬性「闇」轉成「暗」。改了繁中(含重跑 `translate_effects.py`)要接著重跑;`tests/test_i18n.py` 檢查簡中檔等於轉換結果、沒有殘留繁體字。
- 日文卡片文字(change `add-ja`,2026-12-12)由 `tools/build_ja_card_text.py` 從 `cards.json` 產生,不手改:`name` = `name_ja`、`effect` = `effect_ja`、`magic` = 魔法名原文(沒有魔法時為 null)、`race` = 種族。改了 `cards.json` 要重跑;`tests/test_i18n.py` 檢查檔案等於產生結果。
- 英文卡片文字(change `add-en`,2026-12-12)由 `tools/translate_effects_en.py` 產生,不手改。卡名來自手寫的 `data/names_en.json`(方針:女神轉生系列有英文名的仲魔與技能沿用系列名稱,原創的意譯或音譯,人物用羅馬拼音;同名卡同英文名)。效果文照繁中工具的做法以整句對照的規則產生(擲骰條件、屬性、數字、卡名帶入;句間補空白),輸出有假名、漢字或全形標點就報錯並指出卡號;`magic` 是英文魔法名(與卡同名的用卡名,其餘查工具內的 `MAGIC`),`race` 是英文種族名。新卡要先補 `names_en.json`,句型沒有規則時補 `RULES`。
- 繁中卡名沿用台灣代理版的卡名(Project Decision,使用者 2026-11-23):`data/names_zh.json` 是從代理版卡表(「第一系列基本包&補充包、第二系列補充包」的 FD / FC / SD 清單,照片在 Google Drive 的 `DevilChildrenTCG/chinese/`)轉錄的卡號 → 卡名對照,`tools/translate_effects.py` 把它寫進 `cards.zh-TW.json` 的 `name`。介面(盤面提示、行動記錄、卡片詳細、構築頁)顯示目前語言的卡名,日文名附在旁邊;引擎與同名卡判定仍用 `name_ja`。卡表上沒有魔法名,所以仲魔的魔法名只有在和某張降魔卡同名時(例如アギラオ = FD-116 灼熱之炎)才換成代理版卡名,其餘維持日文。
- 繁中效果文(`cards.zh-TW.json` 的 `effect`)由 `tools/translate_effects.py` 以規則式替換從 `effect_ja` 產生(整句對照,數字與屬性帶入);有沒譯到的假名就報錯,所以新增卡片後要重跑並補規則。使用者回報譯文不順時改腳本裡的規則再重跑,不要直接改 `cards.zh-TW.json`。FC 卡原本有 9 張手寫的譯文,i18n-foundation 補了規則後全部由工具產生;唯一的字面差異是 FC-030 地返しの玉「轉為直立」→「轉回直立」(與 FD 一致,使用者 2026-12-11 合併時未提異議)。`magic` 是與降魔卡同名時換成代理版卡名的魔法名,`race` 維持日文;畫面的魔法名從 add-en 起依目前語言讀 `magic`(見 battle-ui design)。對戰畫面與構築頁的卡片詳細先顯示中譯,下面以較淡的字附原文。
- 卡圖由 `tools/sync_card_images.py` 依 `download_manifest.csv` 複製到 `frontend/assets/cards/`(git 忽略)。

## 卡面圖示的讀法

- 費用:左上直排圖示,白圈=白、紅色長方塊=紅、藍色水滴=藍。目前收錄的卡中,仲魔費用都是白 + 紅,降魔與魔裝都是白 + 藍。
- 魔源:マグネタイト=紅寶石(紅 1)、魔石=藍寶石(藍 1)、マッカ=金幣(送墓地換白 3)。
- 屬性:仲魔看右上圓章的漢字;降魔 / 封魔看左下圖示。
- 結界的屬性與仲魔本身的屬性無關,另記在 `ability.barrier_attribute`。

- 官方卡表的比對(2026-11-23):megatencard.com 存檔的第 1 彈卡表(`cardlist/naka_01`、`gou_01`、`fuu_01`、`maso_01`、`mag_01`)有 163 張的名稱、數值、費用、種族、屬性與效果文,已逐張和 `cards.json` 比對。卡圖與官方卡表一致而原本轉錄錯的,改了 FD-039、FD-067、FD-090、FD-091 的費用與 FD-017 的魔法名(コールドブレス);卡圖反光讀不出的,依官方卡表補 FD-021 的 HP(30)與 FD-003 的種族(ボス)。FD-088(卡面「破壊する」)與 FD-157(卡面有「好きな」)是官方卡表的寫法不同,維持卡面。卡圖仍是權威;官方卡表是第二來源,`verified` 沒有因此改成 true。
- FC 的官方卡表比對(2026-12-09):Wayback 的 megatencard.com 第 2 彈卡表,FC-001–040 以程式比對名稱、數值、費用、種族與效果文,0 不一致;封魔卡表(`cardlist/fuu_maden.html`)回 429 沒有抓到,FC-041、042 沒有比對(效果文各只有一句,屬性圖示已由使用者核對)。

## 預組

預組 JSON 有 `order`,`load_decks()` 依 `(order, 檔名)` 排序,`/api/decks` 與各選單照這個順序;入門組在前,首頁兩個選單的預設就是兩副入門組。

### 入門組

兩副 40 張:「入門・熱之試煉」與「入門・水風之試煉」(原名「熱之試煉」「水風之試煉」,2026-12-10 改名;id `trial-heat`、`trial-water-wind` 不變),各 16 仲魔、10 降魔 / 魔裝、14 魔源(紅寶石 9、藍寶石 4、金幣 1)。只用香草仲魔、結界仲魔、加減數值的魔裝與傷害 / 回復類降魔。官方有兩款固定 40 張的構築濟起始包(「黒の伝承」「赤の伝承」),但目前找不到卡表:官方站存檔只確認各自的 3 張專用卡(黒:FD-027、FD-031、FD-093;赤:FD-064、FD-065、FD-095),使用者 2026-11-23 的查詢結果。這兩副是本專案為測試設計的,取得起始包的實際內容後再改成官方組成;隨機自我對戰中水風之試煉勝率約 79%,待 NPC 完成後再調整。

### 屬性組(change `add-attribute-presets`,2026-12-10)

五副 40 張:熱、水、風、聖、闇之魔道(`attr-heat`、`attr-water`、`attr-wind`、`attr-holy`、`attr-dark`),FD / FC 綜合;各仲魔 16、降魔 / 魔裝 / 封魔 10、魔源 14。仲魔四分之三以上是該屬性,其餘是別的屬性的結界仲魔(1–3 隻)。戰術的分配:熱 = 高攻擊與ファイヤーランド;水 = 水傷害魔法、マジックの御香、交涉;風 = 數量與大型仲魔;聖 = 打闇的必殺與聖傷害氣絕;闇 = 魔力加速、打聖的必殺、手牌破壞。卡表見 `data/decks/attr-*.json`,逐張清單與調整過程在 change 的 design.md。

平衡以 NPC 互打量測(每組 100 局,先攻輪流):屬性組兩兩 43–57%。對入門組不設目標:風之魔道對入門・熱之試煉 30%(6 隻【結界風】),聖之魔道對入門組 68–78%。量測用臨時腳本,不在測試套件裡;NPC 只有一步前瞻,依賴交涉、手牌破壞、魔力加速的牌可能被低估。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 降魔 / 封魔左下的六芒星圖示視為無屬性(`attribute: null`) | Project Decision(使用者 2026-11-17) | 說明書寫「畫齒輪圖示的表示無屬性」,卡面上沒有齒輪而有六芒星 |
| 第一版從降魔殿(FD-001–FD-163)只收 56 種不需要效果系統或效果很簡單的卡:無特殊能力與只有結界的仲魔、只加減數值的魔裝、傷害 / 回復 / 加攻擊 / 抽牌的降魔、2 種封魔、3 種魔源;兩副預組用其中 26 種。由 agent 轉錄、使用者抽查。挑選時漏收了同樣不需要新機制的 8 張(純結界仲魔 FD-007、070、079、081;數值魔裝 FD-137、138、139、150),在第二批補上 |
| 第二批補 26 張(共 82 張):13 隻只有簡單魔法(傷害、取下傷害標示、抽牌、改變狀態)的仲魔、漏收的 8 張、3 隻香草仲魔(FD-004、019、022)、2 張改變狀態的降魔(FD-097、113);燙金卡讀不清的數值取再版卡(FC-001、FC-005)或由使用者提供(FD-007 70/20、FD-010 10/40、FD-004 種族ミュート),寫在 `review_notes` | Project Decision(使用者 2026-11-18) | 隨魔法效果分批收錄 |
| 第三批補 20 張(共 102 張):目標是魔力戰士 / 魔源 / 魔裝、全體效果、回手牌、使氣絕、交換位置、以降魔發動攻擊的卡(ルシファー、ゼブル與 18 張降魔);ルシファー / ゼブル 的燙金數值與魔法費用、恨みの勾玉 / ムドラ 的費用讀得不確定,寫在 `review_notes` | Project Decision(使用者 2026-11-19) | 不需要擲骰、中途詢問或戰鬥時機的一批先收 | Project Decision(使用者 2026-11-16) | 先讓引擎有足夠的卡跑完整局,其餘卡隨效果分批加入 |
| 第四批補 61 張(共 163 張,FD 全部收錄):擲骰、交涉、合體、回合內加減值、需要選擇的降魔與魔法、有持續效果的魔裝、必殺仲魔、封魔。由三個 agent 分組看放大的卡圖轉錄;骰目的分隔統一寫成「、」,【交渉】【合体】(印在文框外)錄在 `effect_ja` 第一行。讀不準的欄位寫在 `review_notes`,會影響對戰的列在 `docs/pending-decisions.md` B 節 | Pending Confirmation(agent 2026-11-21,待使用者抽查) | 使用者指示把 163 張做完 |
| 核對只看讀不準的欄位與官方卡表沒有的欄位(降魔 / 魔裝 / 封魔的屬性);其餘接受轉錄與官方卡表一致,以 `verified_basis`(`image` / `official`)標明依據 | Confirmed(使用者 2026-12-08) | 163 張全看一直沒有做;偏離「卡圖才是權威」之處用欄位標明,之後可以回頭全看 |
| 核對進度另存 `data/card_review.json`,`cards.json` 的 `verified` / `verified_basis` 由它推導;「有問題」只進待修清單,不在工具裡改欄位 | Inferred(agent 2026-12-08) | 推導可以重算與取消;修正要先列差異給使用者 |
| FC-001–FC-042 屬於降魔殿 | Project Decision(使用者 2026-11-18) | 使用者確認;OCR 資料的系列標示(魔殿復活)不採用 |
| FC 42 張一次收錄(共 205 張),由 agent 看卡圖轉錄;核對規則與 FD 相同(17 隻仲魔 `official`,25 張由使用者對照卡圖) | Confirmed(使用者 2026-12-10 核對完) | change `add-fc-cards` |
| FC-001 クール、FC-005 ベール 與 FD 的同名卡數值不同,是不同卡號的同名卡;同名上限以 `name_ja` 合計,可以互相調和 | Verified(說明書的同名卡規則;卡面) | 再版卡的數值與 FD 的燙金卡不同 |
| FC 沒有預組 | 已知限制 | 記在 `todo.md` |
| 卡片支援順序:FD 全部 → FC → 後續系列,最終支援全部卡 | Project Decision(使用者 2026-11-18) | 使用者的目標 |
| 依屬性做五副屬性組、FD / FC 綜合、保留入門組並改名 | Project Decision(使用者 2026-12-10) | — |
| 屬性組的名稱、id、`order` 欄位、主屬性四分之三、平衡目標兩兩 40–60% | Inferred(agent 2026-12-10) | 見 change `add-attribute-presets` 的 design.md |
| 屬性組的卡表 | Pending Confirmation(agent 設計,待使用者看過) | 官方沒有屬性預組;K6 |
| 卡片文字拆成 `cards.<lang>.json`,`cards.json` 只留日文權威資料 | Project Decision(使用者 2026-12-11,選項 A) | 與 gash 一致;譯文只供閱讀的規則落實在檔案結構 |
| 卡片文字用 API 提供,不掛 `data/` | Inferred(agent 2026-12-11) | `data/` 有核對記錄等不需要公開的檔 |
| 簡中由繁中自動轉換,不手動翻譯 | Project Decision(使用者 2026-12-11,開 add-zh-cn) | 照 gash;四語各維護一份成本太高 |
| 簡中卡名只轉字形,沿用台灣代理版譯名 | Inferred(agent 2026-12-11) | 沒有大陸代理版;專有名詞換詞會變成不同的名字 |
| 屬性「闇」在簡中是「暗」 | Inferred(agent 2026-12-12) | OpenCC 的標準簡化;沒有大陸代理版可以參照 |
| 日文卡片文字由 `cards.json` 產生 | Inferred(agent 2026-12-12) | 卡面日文就是權威資料,沒有另外翻譯的必要 |
| 英文效果文以規則式工具產生 | Inferred(agent 2026-12-12) | 與繁中一致;新增卡片沒譯到會報錯 |
| 英文卡名沿用女神轉生系列的英文名,原創的意譯或音譯 | Inferred(agent 2026-12-12) | 沒有官方英文版 |
| 屬性「熱」譯成 Fire;種族 God / Angel / Fiend / Yoma / Spirit / Oni / Dragon / Mute / Boss | Project Decision(使用者 2026-12-12) | 系列英文版的火炎屬性是 Fire;アクマ譯 Fiend 以免和 Demon 撞名 |

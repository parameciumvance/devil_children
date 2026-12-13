# battle-ui Design

## 結構

`frontend/index.html`、`style.css`、`i18n.js`(介面語言)、`app.js`、`anim.js`(事件動畫),vanilla JS,沒有建置步驟。首頁(選雙方預組與先攻)與對戰畫面在同一頁切換。

## 介面語言(change `i18n-foundation`,2026-12-11)

- 字典 `frontend/i18n/<lang>.json`(扁平的 key → 句型),語言清單 `frontend/i18n/languages.json`(順序即選單順序;目前是 `zh-TW`、`zh-CN`、`ja`、`en`)。`t(key, params)` 以 `{name}` 代換,查不到時回 key 本身;句中要放 DOM 節點(粗體卡名)時用 `tNodes()`。
- key 的區域:`ui.*` 介面、`log.*` 行動記錄(每種事件一個句型,變化用 `log.<type>.<variant>`,可有可無的片段 `log.frag.*`)、`anim.*` 浮動文字與橫幅、`prompt.*` 等待中的選擇(伺服器的 reason 在 `prompt.reason.<reason>`)、`term.<group>.<key>` 列舉(由 `loadTerms()` 填進 `ATTR`、`ZONE` 等物件)、`error.*`(見 battle-api design)、`deck.*`(牌組問題與預組名 `deck.<id>`,沒有時用預組檔的名稱)。
- `index.html` 的靜態文字以 `data-i18n`(textContent)、`data-i18n-title`、`data-i18n-placeholder`、`data-i18n-aria` 標記,載入字典後填入。
- 載入順序:`init()` 同時讀 `/api/cards`、`/api/decks` 與 `loadLanguage()`(`languages.json` → `detectLang()` → 字典與 `/api/card-text/<lang>`,失敗時退回 `zh-TW`),之後 `loadTerms()` 再畫首頁。
- `detectLang()` 照 gash:localStorage `dc-lang` → 瀏覽器偏好(簡中別名 → `zh-CN`,其他依主語言)→ 都對不上時 `FALLBACK_LANG`(`en`,add-en 起;字典載入失敗時也退回它)。語言選單在首頁右上角與構築頁頂列,切換時寫入 localStorage 並重新載入頁面(構築頁有未儲存的變更時先確認)。
- 簡中(change `add-zh-cn`,2026-12-12):`zh-CN.json` 由 `tools/build_zh_cn.py` 從 `zh-TW.json` 轉換,不手改。介面用語用 OpenCC `tw2sp` 換成大陸慣用詞(点击、保存、链接、在线、创建房间…),遊戲術語只轉字形(魔装、交战区、气绝、伤害标示、得点…);不適合的詞放在工具的 `TERMS`(宣告、複製、文字保留;牠→它、逾時→超时、自訂→自定义),每條註明理由。`<html lang>` 是 `zh-CN` 時以 `:lang(zh-CN)` 改用簡中字型(Noto Sans SC / Microsoft YaHei)。新增或修改繁中字典後要重跑工具,否則 `tests/test_i18n.py` 會失敗。
- 日文(change `add-ja`,2026-12-12):`ja.json` 手寫,新增介面字串時要和繁中一起加。遊戲用語照日文卡面(マスター、バトルサークル、ベンチ、上の魔力場 / 下の魔力場、トラッシュ、山札、手札、魔装、気絶、ダメージカウンター、得点、ハーモナイズ、応戦、眠り / 横向き、赤 / 青 / 白),卡面沒有的由 agent 翻譯(座位「プレイヤー N / あなた / 相手」、「チート」等;投降用「降参」是使用者決定),完整用語表在 change 的 design.md。行動記錄照日文語序重寫(`{player}が「{card}」を…`,卡名加「」;封魔提示的卡名是 DOM 節點,不加)。卡名或效果文與原文相同時(日文介面)只顯示一次:卡片詳細不附原名、不重複效果文,卡圖提示 `cardTitle()` 只放卡名。`:lang(ja)` 用日文字型(Noto Sans JP / Yu Gothic / Meiryo)。`tests/test_i18n.py` 檢查日文字典沒有殘留中文用語、指定 key 用了卡面用語。
- 英文(change `add-en`,2026-12-12):`en.json` 手寫,新增介面字串時要和繁中、日文一起加。用語表在 change 的 design.md(Master、Demon、Spell / Equip / Seal / Source、Battle Circle / Bench、Upper / Lower Mana Field、Trash、damage counter、points、Harmonize / Fusion / Negotiate、Tapped / Untapped / Asleep、Intercept;屬性 Holy / Dark / Fire / Wind / Water 與種族英文名由使用者決定)。同一個 `{player}` 會代入 You / Opponent / NPC / Player N,所以英文句型不隨人稱變化:行動記錄用過去式或 will,不寫 `{player}'s`、`of {player}`、`{player} has` 之類(改成「“{demon}” ({player})」、held by / belonging to / for),`tests/test_i18n.py` 會擋。卡名加英文引號 “…”;片段(`log.frag.*`、`ui.first_mark`、`ui.paren`、`ui.stats_damage`)自帶前導空白;複數避不開時寫 `card(s)`。`:lang(en)` 用 Segoe UI / Roboto / Helvetica Neue / Arial,`system-ui` 放後面(Linux 上可能對到明體)。已知小問題:上魔力場的標籤會換兩行、對手手牌的直排小標會被截斷(見 todo.md)。
- 卡名 `cardName(def)` 取 `CARD_TEXT[id].name`,沒有時用 `name_ja`;卡片詳細的效果文與種族也讀卡片文字。魔法名由 `magicText(日文魔法名)` 取目前語言卡片文字的 `magic`(由卡面魔法名找到卡片定義;沒有譯名時用日文),選單、等待中的選擇、卡片詳細、行動記錄與動畫的浮動文字都用它(add-en 起;繁中因此把與降魔卡同名的魔法名顯示成代理版卡名)。
- 錯誤提示的格式是「說明(錯誤碼)」(`errorText()`;原本錯誤碼會出現兩次)。
- 驗收:改寫前後以同一批事件比對 `describe()`(測試套件產生的 41,696 個事件 × 本機 / NPC / 線上三種視角,0 差異),並擷取 8 局對戰、首頁、構築頁、放大檢視的畫面文字逐字比對。`tests/test_i18n.py` 檢查前端用到的 key 都在字典、程式碼(註解以外)沒有寫死的中日文字、各語言字典的 key 與參數一致。

新增介面文字時一律加 key 到每個語言的字典,不在程式裡寫中文。

## 資料流

- 啟動時讀 `/api/cards`(卡號 -> 卡片定義)與 `/api/decks`。
- 每次指令或金手指的回應都帶完整快照,前端以它整個重畫盤面;沒有增量更新。指令的回應先經事件動畫管線(見下)才換成新快照,行動記錄隨動畫逐格附加;金手指、開局與重新整理直接重畫。
- 行動記錄需要已離場的卡名,所以前端累積一份 uid -> 卡號的對照(每次快照中看得到的卡都記下)。
- 房號、token、模式與自己的座位存在 `localStorage`(`dc-local-room`,只記一局);重新整理時本機房與 NPC 房以 `GET /state` 與 `GET /events` 重建,失敗就清掉並回首頁。
- **線上房**(online-room design):畫面的更新全部來自推送連線(`openOnline` → `connectOnline` → `handlePush`),`QUEUE` 依序演出,`SEQ` 記住已處理的事件序號供重連接續。`seatLayout()` 在進入對局時把 `.mat.bottom` / `.hand-row.bottom` 的 id 設成自己的座位(`ME()`;本機房與 NPC 房固定 0),繪製與動畫照舊用 `#side-<座位>` 與 `data-anchor` 找元素;樣式一律用 `.mat.top` / `.hand-row.top`,不用座位 id。線上房以「你」/「對手」稱呼(`P()`)。計時房的倒數(`renderTimer`):`onPush` 收到訊息時把快照的 `time_left` 換算成本機的到期時刻 `deadline_at`,每 250ms 重畫;沒有事件的推送只更新 `connected`、`unresponsive`、`deadline_at`。對手被判定沒有回應時頂列顯示 `#absence` 的兩個按鈕(`answerAbsence`);推送連線以 4404 關閉(房間被關閉)時清掉儲存的對局並回首頁。
- **頂列**:左上角是回首頁圖示(`#leave`,卡背的圓徽 `icon.png`,載入失敗時換成「⌂」;使用者 2026-11-26 要求,原本右側的「回首頁」文字按鈕移除,Inferred);`#presence` 顯示對手離線或重新連線中;「投降」在 NPC 房與線上房、對局未結束時顯示。

## 操作模型

```
點手牌 / 場上仲魔 / 魔源 --> 從 legal 篩出與這個 uid 有關的指令
    (card == uid;swap 的 target == uid;attack 則是點己方交戰區仲魔)
  --> 浮動選單列出動作 --> 以該指令 player 的 token 送出 --> 以回應的快照重畫
```

- 放置封魔要再選一張送進墓地的魔源(上或下魔力場皆可),選單第二層列出;攻擊備戰區、魔裝、調和時,每個可選目標是一個選單項目。
- 有對象的降魔與魔法採兩步操作(使用者要求):選單只列一項「使用」/「使用魔法 〈名稱〉」,選了之後進入選擇對象狀態(`picking = {label, cmds, step}`)。對象欄位依序比對 `target`(仲魔、魔源、魔裝,以 `data-uid` 找元素)或 `target_player`(墊上的 `.mat-info` 得點區),再來 `attack_target`。每一步把候選指令在該欄位的值加 `.targetable` 發光、提示列說明;點一個就縮小候選,只剩一個指令時送出(カオスブレイク 在對手交戰區空著時會有第二步)。點其他地方或 Esc 取消,任何快照更新也會清除。沒有對象的降魔與魔法(含只能對自己的魔法)選了就直接送出。魔法的選單從點自己的仲魔打開(`use_magic` 的 `demon == uid`)。
- 等待中的選擇(快照的 `pending`):`renderPrompt` 在畫面下方的 `#prompt` 面板顯示問題,標明被問的玩家,並以 `pending.player` 的 token 送 `choose`;這時 `actionsFor` 回傳空清單(不能做其他行動)。`count`、`zone`、`option`(起手重抽)、`player` 是按鈕;`retarget` 是「在盤面上點選新的對象 / 放棄」(點選沿用 `picking`)。封魔的面板依 `pending.info` 顯示時機(對手打出的卡名取自快照的 `playing`、「反擊之前」、「戰鬥結束,回合結束之前」)。不是封魔的手牌在選單多一項「蓋在封魔區」,由畫面自己補(伺服器的 `legal` 只列封魔;Inferred,agent 2026-11-24:官方允許虛張聲勢,但把每張手牌都列進 `legal` 會讓 NPC 與隨機對局的分支暴增);`cards` 列出候選卡圖,以 `chosen` 記勾選,張數在 `min`–`max` 內才能按確定;`seal` 有「翻開 / 不翻開 /(回合進行中)本回合不再詢問」,需要對象時按「翻開」後沿用選擇對象狀態(`picking`,候選是 `legal` 裡帶 `target` 的 `choose`);`demon` 同樣在盤面上點選。`kind: wait` 只顯示在等誰。
- ネクロマ:`legal` 的 `equip` 帶 `zone` 時,選單只列一項「裝備到墓地的仲魔…」,開對話框選墓地的仲魔,再選區域。
- 魔裝給的橫置效果(`use_magic` 帶 `equip`):仲魔的選單多一項「使用魔裝〈卡名〉的效果」,選對象的流程與魔法相同;選單分組的鍵含 `equip`,所以和仲魔自己的魔法分開列。
- 魔力池:快照的 `pool` 不是 0 時,上魔力場的標題附上「魔力 紅 N / 藍 N」。
- オニ的次數(`count`,`reason: finisher_counters`)與ジバク要送的仲魔(`demon`,`reason: sacrifice`)沿用既有的數量按鈕與點選對象。
- 仲魔的標籤另有「必殺」(`finisher`)、「應戰」(`temp`)、「玩家 N 的卡」(`owner` 不是控制者);備戰區超過 2 隻時全部顯示。頂列在有ランド時顯示「本回合:X ランド」。
- 首頁:模式(對 NPC / 本機雙方)、兩個牌組選單(預組與已儲存的合法牌組,見 deck-builder design)、先攻、開始、返回進行中的對局、牌組構築。NPC 房(快照的 `npc` 不是 null)以「NPC」稱呼那位玩家(`P()`)、不顯示金手指;NPC 的手牌本來就只有張數(卡背)。`SESSION.tokens` 以玩家為索引,NPC 房只有 `[真人的 token]`。回應的 `steps` 逐段交給 `applyUpdate`(每段播完動畫就以該段的快照重繪),所以 NPC 的每個行動都會先更新盤面再演下一個;演出設定為「關」時各段立即套用,只看得到最後的盤面。
- 卡片詳細的「此卡效果尚未支援」依 `/api/cards` 的 `implemented` 顯示,前端不自己維護清單。
- 有可用動作的卡加黃框;「結束回合」只在 `legal` 含 `end_turn` 時可按。
- 錯誤以提示框顯示伺服器的中文訊息與錯誤碼。
- 連續的 `card_trashed`(全體送墓)在行動記錄中每位魔力戰士合成一行,列出張數與卡名統計。
- 事件的中文說明在 `app.js` 的 `describe`;傷害會寫出屬性(「受到 10 點熱傷害」);不認得的事件類型會原樣印出 JSON,方便發現漏網。
- 盤面是兩張場地墊對坐(見「盤面配置」),回合玩家的墊加亮框;不依觀看者翻轉視角。仲魔顯示攻擊力、剩餘 HP、傷害、得點,以及調和張數、狀態、結界的標籤;橫置轉 90 度,沉睡轉 180 度。

## 盤面配置(場地墊)

依使用者提供的場地墊照片(`docs/rule/1000002850.jpg`)。玩家 1 的墊在下,玩家 2 的墊旋轉 180° 在上;手牌在墊外(玩家 2 最上方、玩家 1 最下方)。不使用照片本身,全部以 CSS 畫出;場地墊下方的規則說明條不放(使用者決定)。

### 墊的結構

從該玩家的方向看(玩家 1 的墊就是畫面上的樣子;玩家 2 的墊整個旋轉 180°):

```
+---------------------------------------------------------------------+
| +-----------+                                    +------+           |
| | 上魔力場  | [封魔(橫)] [ 交戰區 ]+魔裝欄        | 牌堆 |   玩家名  |
| +-----------+                                    +------+   得點    |
| | 下魔力場  |   [ 備戰 ]+魔裝  [ 備戰 ]+魔裝      | 墓地 |  N / 20   |
| +-----------+                                    +------+           |
+---------------------------------------------------------------------+
```

- 墊是 CSS grid(`grid-template-areas`),兩列六欄:魔力場 | 封魔 | 交戰區 | (空) | 牌堆墓地 | 得點;列:交戰區 | 備戰區,備戰區橫跨中間三欄,得點跨兩列。上魔力場占交戰區那一列、下魔力場占備戰區那一列。交戰區兩側的欄同寬,所以交戰區在墊的正中。
- **和實體場地墊不同的地方**(Confirmed,使用者 2026-11-26,change `compact-battle-layout`):實體墊的封魔在交戰區前方、自成一列;為了讓畫面不用上下捲動,封魔移到交戰區的左側,墊只剩兩列。得點原本在封魔那一列,改放牌堆 / 墓地的外側(位置 Inferred)。
- **旋轉 180° 的做法**:玩家 2 的墊不使用 `transform: rotate(180deg)`(會讓卡圖倒過來,且動畫量到的座標與點擊範圍都要另外處理),而是用另一組 `grid-template-areas`:欄順序左右對調、列順序上下對調。卡圖、數值、標籤都維持正向。
- **對手卡圖倒置**(使用者要求):玩家 2 那一側(`.mat.top` 與對手手牌)的卡圖以 `.card img { transform: rotate(180deg) }` 倒置,轉的是卡內的圖,不是 `.card` 元素本身:
  - 橫置 / 沉睡的旋轉與 FLIP 動畫都作用在 `.card` 或外層,不會和倒置互相覆蓋(倒置 + 橫置 90° 看起來就是對手那側的橫置)。
  - 傷害標示、數值、標籤、魔裝的加減值都在圖外,維持正向。
  - 右側詳細、放大檢視、出牌聚焦的中央大圖不在墊內,一律正向。飛進墓地的複製品維持正向,落地後由重繪換成倒置。
- 交戰圈:`#board` 中央一個圓(`border-radius: 50%` 的光暈環),跨在兩張墊的交界,圓心在兩格交戰區之間、圍住兩格(`positionRing`;Inferred)。圓是裝飾層(`pointer-events: none`),不影響點擊。
- **上方手牌列**:高 `--hand-peek`(46px),以 `clip-path` 只露出卡的下半截(倒置的卡圖露出的是卡名與圖);`:hover` 或列內有 `.card.selected` 時以 transform 整張滑出、蓋在墊上,不改變版面高度。本機雙方模式要能操作玩家 2 的手牌,所以不是只顯示張數(Inferred;使用者同意的是「改成一條細的」)。觸控裝置沒有 hover,只能點露出的半張卡展開。

### 卡位與內容

- **卡位**:圓角框,`box-shadow` 做藍色外光暈,內側淺色。空位只顯示卡位框與區名(墊上的淡字),不再寫「空」。
- **交戰區 / 備戰區**:沿用固定大小的仲魔格(卡圖 + 傷害標示 + 數值 / 標籤列),魔裝欄在卡位外側(玩家 1 在右、玩家 2 在左,跟著旋轉)。
- **封魔**:橫放卡位;卡圖轉 90° 放進去。蓋著時顯示卡背。
- **魔力場**:大框,魔源小卡圖在框內排列換行;區名與合計(紅・藍・白)在框的角落。兩框之間保留墊上的「⟲」箭頭圖示(魔源回到上魔力場的方向)。
- **卡背**:官方卡背圖。megatenwiki 有 Cloudflare 驗證,工具不能直接下載,由使用者以瀏覽器下載 `DCCG_Card_Back_Card.png`,放在 `frontend/assets/cards/` 或卡圖資料夾的 `cards/` 下;`tools/sync_card_images.py` 找到時轉存為 `frontend/assets/cards/back.webp`(保留透明圓角;和卡圖一樣不進 git)。`.card.back` 把它畫在 `::before` 偽元素上(載入失敗時退回斜紋花紋),對手那側和卡圖一樣把偽元素轉 180°;若直接當 `.card` 的背景就沒辦法只轉圖。牌堆、蓋著的封魔、隱藏的手牌都用同一個樣式。同一支工具另從卡背裁出中央的五芒星圓徽(圓形去背),存成 `emblem.png`(首頁標題上方的圖)與 `icon.png`(網頁圖示);網站標題是「Devil Children Card Game Online」(Project Decision,使用者 2026-11-23)。圖檔不存在時首頁不顯示圖。
- **牌堆**:卡位裡一疊卡背(2–3 層錯位陰影)與張數;維持 `data-anchor="deck-<p>"`。
- **墓地**:卡位裡最上面一張的卡圖與張數,點擊開墓地清單;空的時候只有卡位框。維持 `data-anchor="trash-<p>"`。
- **得點**:牌堆 / 墓地的外側(玩家 1 右側、玩家 2 左側),跨兩列,大字;維持 `data-anchor="score-<p>"`。玩家名與先攻標示放在得點旁。
- 回合玩家的墊加亮框。

### 尺寸

- 設計基準:1400×800 視窗、右欄 320px。Playwright 量到盤面底端 762px;1400×800 與 1920×940 不需要上下捲動,更矮或更窄的視窗由盤面縮放處理(見下一條)。右側面板限制在視窗高度內(`max-height: calc(100vh - 64px)`),過長時面板內捲動。
- **盤面依視窗縮放**(fit-board-to-viewport,2026-12-08):`fitBoard()` 在每次重畫盤面與視窗改變大小時計算 `BOARD_ZOOM = min(1, 可用高度 / 原始高度, 可用寬度 / 原始寬度)`,下限 `BOARD_ZOOM_MIN`(0.75),以 CSS `zoom` 套在 `#board`;等於 1 時不設樣式,大螢幕和沒有這項功能時相同。頂列、右側面板、選單、提示、對話框不縮放。
    - 原始高度用量的(目前高度除以目前比例)。可用寬度從 `#layout` 算(扣掉留白,橫排時再扣面板與間距),不用 `#board` 自己的寬度:1000px 以下直排時它只有內容那麼寬,會讓比例卡在下限回不來。
    - `getBoundingClientRect` 量到的是縮放後畫面上的位置。把量到的差值寫回盤面內的樣式時要除以比例:交戰區圓環(`positionRing`)、卡片移動(`anim.js` 的 `flip`)、攻擊衝刺(`lunge`)。飛行中的複製品在盤面外的 `#fx-layer`,不用改。之後新增在盤面內用量到的 px 做位移的動畫時要照做。
    - 量到的結果:1366×650 比例 0.83、1280×600 0.76、1180×750(iPad 橫放,寬度較緊)0.92,都不用捲;1024×500 到下限 0.75,要捲。修改前 1180 寬時盤面左邊 26px 被切到畫面外,縮放後解決。
    - 決定(使用者 2026-12-08 選等比縮小;下限 0.75、`zoom` 的做法、不縮放的範圍是 Inferred)。觸控不另外處理:操作全部是點擊(使用者 2026-12-08),觸控模擬下點手牌、選單、上方玩家露出的手牌都可操作。
    - 限制:0.75 時場上仲魔的數值字約 8px;手機不支援;牌組構築與首頁不縮放;沒有實機測試(13 吋筆電、iPad 都是瀏覽器的視窗大小與觸控模擬)。
- 卡片 `--card-w` × `--card-h` 為 56×82(魔源 / 魔裝小卡圖 28×41)。墊高 = 交戰區列 + 備戰區列(`--slot-h`)+ 間距。尺寸都是 `:root` 的 CSS 變數。
- 墊寬(`--mat-w`,932px)= 魔力場欄(`--side-w`)+ 兩個封魔欄(`--seal-w`)+ 交戰區欄(`--slot-w`)+ 牌堆欄(`--pile-w`)+ 得點欄(`--info-w`,兩者合計等於 `--side-w`)。視窗寬度 1280 以上才能和右側面板並排。
- 還能再省高度的做法(未做):仲魔的數值與標記疊到卡圖上(示範過,約省 144px,使用者 2026-11-26 決定先不做);依視窗高度等比例縮小。
- 交戰圈由 `positionRing()` 在每次重繪與視窗縮放時量雙方交戰區卡位的中心定位:圓的上下緣穿過兩個交戰區中心。卡位底色近不透明,交戰圈看起來在卡位後面。疊放順序:`.table` 以 `isolation: isolate` 自成疊層,交戰圈 `z-index: 1`,墊內各區 `z-index: 2`;墊本身(含回合玩家的強調樣式)不可設 `z-index`,否則墊自成疊層,裡面的卡會被交戰圈蓋住(使用者回報過)。
- 視窗更大時盤面置中、不放大;更小時整頁捲動(不做縮放)。

## 盤面細節

- 魔源與魔裝以 `mini-card`(28×41)小卡圖呈現,沿用 `cardNode`,所以點選、可操作的外框與 `data-uid` 都與手牌一致。
- 場上的格固定大小(`--demon-w` × `--demon-h`):仲魔是 2 欄 × 3 列的 grid,左上是 `card-h` 見方的卡圖區(橫置轉 90 度也放得下),右上是魔裝欄(`--equip-w`),下面兩列是數值與標籤(單行,超出截掉)。交戰區一格、備戰區固定兩格,空格只顯示光暈卡位與墊上的區名。(使用者要求格子不隨內容伸縮)
- 傷害標示:卡圖區上緣疊紅色圓形標示,個數 = 累積傷害 ÷ 10(進位;只有金手指會設出不是 10 倍數的值),超過 6 個改顯示一個標示加「×N」。標示在卡圖區而不在卡圖內,所以仲魔橫置時不跟著轉。演出中舊盤面同步傷害時一併重畫標示(`damageTokens` 由 app.js 提供)。
- 魔裝在魔裝欄由上往下排,小卡圖上緣標出加減值(`攻+20` / `HP+20`,換行);3 張以上時往上重疊,仍露出上緣的加減值。魔裝有自己的 `data-uid`,所以魔裝的出牌聚焦改為 FLIP 落到小卡圖;FLIP 時外層仲魔已在移動的話,內層的魔裝不另外移動。
- 橫置 / 沉睡的旋轉只套在仲魔本身的卡圖(`.art > .card`),不轉魔裝與傷害標示。
- 卡片詳細(`#detail`)左側 120px 卡圖、右側資料;點卡圖以 `#modal.zoom` 開放大檢視:原尺寸卡圖(高度上限 min(90vh, 640px))加旁邊的資料區(`.zoom-info`,寬 340px、可捲;820px 以下排在卡圖下方),列出卡片資料與效果文(中譯與原文)——卡圖只有 352×512,效果文的小字看不清楚,構築頁原本因此看不到效果文(使用者 2026-12-09 回報,change `card-zoom-details`)。資料由 `cardInfo(def, extra)` 組出,`showDetail` 與 `zoomCard` 共用,樣式以 `.card-info` 與 `#detail` 共用規則。點卡圖或外面關閉;點資料區不關閉(`stopPropagation`;Inferred,agent:要能選取文字與觸控捲動)。放大檢視以卡號查資料,顯示的是那張卡自己,不是場上仲魔的狀態。調和的仲魔在詳細下方列出疊放的每一張(快照的 `cards` 只有卡號,所以只供放大,不另顯示資料)。做法參考 gash_card_battle 的寬螢幕卡片詳情面板與放大檢視。
- 金幣付費進墓地的判斷改看卡片資料(只產生白色魔力的魔源),不依賴色塊對照表。

## 事件動畫管線(`frontend/anim.js`)

做法參考 gash_card_battle 的事件動畫管線(該專案 battle-ui design)。動畫只讀事件與前後兩份快照,不重新實作規則;伺服器不為動畫提供額外資料。

```
Anim.play(events, prev, next, render)        每批排隊,前一批播完才播下一批
  1. 量測:記下舊盤面上每個 [data-uid] 與各區域錨點(牌堆、墓地、魔力場、封魔)的位置
  2. 時間軸(在舊盤面上,依事件順序)
       出牌聚焦 / 攻擊衝撞 / 傷害數字 / 結界無效 / 氣絕飛墓地 / 降魔目標發光 / 回合橫幅
  3. 重繪 next
  4. 移動(FLIP):next 中每個 [data-uid] 若舊位置存在且不同,從舊位置滑到新位置;
     沒有舊位置的(抽牌)從該玩家的牌堆錨點出發
```

- **為什麼分「時間軸」與「移動」**:離場的東西(氣絕、用完的降魔、送墓的金幣)在新盤面找不到,只能在舊盤面上以複製品演出;出場或換位置的東西用前後位置差補動畫,不必為每種事件寫終點。
- **出牌**:時間軸中把卡的複製品從手牌位置放大移到中央,停留後縮回;重繪後真正的卡由 FLIP 從中央(而非手牌)滑到目的地。所以出牌事件會把「起點」改成中央。
- **舊盤面同步**:傷害數字出現時,同步改舊盤面上該仲魔的傷害 / 剩餘 HP 文字(取事件的 `total`),避免「數字飛出、HP 沒變」。

### 事件對應表(`STEPS`)

| 事件 | 時間軸(舊盤面) | 移動(重繪後) |
|---|---|---|
| `source_placed` | 出牌聚焦 | 中央 → 上魔力場 |
| `demon_summoned` | 出牌聚焦 | 中央 → 交戰區 / 備戰區 |
| `demon_harmonized` | 出牌聚焦 | 中央 → 疊到目標仲魔 |
| `demon_equipped` | 出牌聚焦 | 中央 → 目標仲魔 |
| `seal_set` | 出牌聚焦;`sacrifice`、`replaced` 飛進墓地 | 中央 → 封魔格 |
| `spell_cast` | 出牌聚焦 → 目標發光 → 飛進使用者墓地 | — |
| `magic_used` | 使用者發光並浮出魔法名稱(帶 `equip` 時是魔裝的卡名)→ 目標發光(魔法不是出牌,不做中央聚焦) | — |
| `magic_nullified` | 目標上顯示結界盾與「無效」 | — |
| `card_trashed` | 卡從原位置飛進所有者的墓地;連續的同類事件(`GROUPS`)同時演出 | — |
| `hand_discarded` | 手牌全部飛進墓地 | — |
| `demon_returned` | 仲魔發光,魔裝飛進墓地;疊放的卡記下起點 | 場上 → 手牌 |
| `equip_returned` | 魔裝發光 | 仲魔身上 → 手牌 |
| `effect_faint` | 目標發光並浮出「氣絕」,接著 `demon_fainted` | — |
| `mana_paid` | 金幣飛進墓地 | 寶石 上 → 下魔力場 |
| `mana_returned` | — | 下 → 上魔力場 |
| `card_drawn` | — | 牌堆 → 手牌 |
| `demon_moved` | — | 交戰區 ↔ 備戰區 |
| `demon_status` | — | 轉向(CSS transition);效果造成的(帶 `by`)記錄寫出來源 |
| `attack_declared` / `counterattack` | 攻擊者朝目標衝撞再回位;直接攻擊時朝對手得點區。以降魔發動的攻擊,還在中央的降魔先飛進墓地 | — |
| `damage_dealt` | 目標震動,浮出「−N」,同步舊盤面 HP | — |
| `attack_nullified` / `damage_nullified` | 目標上顯示結界盾與「無效」 | — |
| `damage_removed` | 目標浮出「+N」(綠色),同步舊盤面 | — |
| `demon_fainted` | `cards` 全部飛進各自所有者的墓地 | — |
| `score_gained` | 得點數字放大跳動,浮出「+N」 | — |
| `turn_started` | 回合橫幅 | — |
| `dice_rolled` | 畫面中央跳出骰子點數 | — |
| `seal_flipped` | 封魔從封魔格放大到中央(目標發光),批次結束時飛進墓地 | — |
| `demon_trashed` | 與 `demon_fainted` 相同 | — |
| `stat_modified` / `finisher_used` | 仲魔發光並浮出「攻+N」「HP+N」「必殺」 | — |
| `demon_taken` | 仲魔發光並浮出「交涉成功」 | 對手場上 → 自己場上 |
| `counters_moved` | 來源浮出「+N」、接收者浮出「−N」 | — |
| `land_set` / `spell_nullified` / `battle_nullified` | 橫幅 | — |
| `game_over` | — | (重繪後由既有的結果顯示接手) |

未列入的事件(`turn_ended`、`battle_ended`、`first_turn_no_source`、`effects_expired`、`hand_revealed`、`cards_retrieved`、`effect_fizzled`、`battle_cancelled`、`mana_gained`、`mana_pool_cleared`、`attack_stopped` 等)只進行動記錄。

結算停在等待中的選擇時,一個指令的事件會分成好幾批(每次 `choose` 一批);還在中央的降魔在該批結束時就飛進墓地,即使引擎要等選擇完才把它放進墓地。

### 時間與跳過

- 標準:出牌聚焦停留 1000ms、移動 400ms、衝撞 350ms、傷害數字 600ms、回合橫幅 800ms;「快」全部減半。
- 排隊 ≥ 2 批時自動用「快」(與 gash 相同)。
- 播放中放一層透明遮罩(`#anim-shield`)擋住盤面操作;點擊遮罩結束目前這格,之後的格照常播放。每格有硬性逾時保底,逾時就直接進下一格。
- 行動記錄的條目與時間軸同步附加:每格開始時附加該格對應事件的記錄。

- 出牌聚焦的中央大圖固定 185px 寬,不隨盤面卡片尺寸變化。

### 不播動畫的情形

- 重新整理接回對局(`resumeGame`)、開局第一次顯示、金手指回應:直接 `render()`。
- 演出設定為「關」:直接 `render()`。

### 演出設定

- `localStorage` 的 `dc-motion`:`normal` / `fast` / `off`;不存在時依 `prefers-reduced-motion` 取 `off` 或 `normal`。讀寫包 try/catch。
- 設定放在對戰畫面上方列(循環切換按鈕「演出:標準 / 快 / 關」)。

### DOM 標記

- 每張卡元素加 `data-uid`(手牌、魔源、魔裝、封魔;場上仲魔以 `demon.uid`,疊放的卡不單獨顯示,歸到仲魔)。墓地格只顯示最上面一張,不帶 `data-uid`。
- 區域錨點:`data-anchor="deck-<p>" / "trash-<p>" / "mana-up-<p>" / "mana-down-<p>" / "seal-<p>" / "score-<p>"`。`deck-<p>` 是牌堆格裡的卡背疊,作為抽牌起點;`hand-<p>` 是墊外的手牌列。版面改動時這些標記必須保留,動畫只靠它們與畫面座標,不依賴版面結構。
- 動畫的複製品放在 `#fx-layer`(`position: fixed`,`pointer-events: none`),不在 `#board` 底下,重繪不影響它。

### 封魔的卡面

本機對戰雙方全知,封魔的出牌聚焦顯示卡面。線上對戰時,快照中對手的封魔是 `{hidden: true}`、`seal_set` 不帶卡號,聚焦改顯示卡背;本 change 只在程式中依「快照裡看不看得到這張卡」決定,不另外處理。

## 調和的仲魔的卡面(change `harmonize-top-card`)

- `faceOf(uid)`:場上的仲魔回傳最上面那張(`demon.cards` 的最後一個)的卡片定義,其他卡回傳自己。`demonNode` 的卡圖、`showDetail` 的資料、選單與點選提示的魔法名稱都用它。
- `UIDS[d.uid]` 仍對應最底下那張(`uid` 是那張卡的);名稱相同,所以 `nameOf` 不受影響。
- 顯示最上面那張的卡圖是 agent 的判斷(Inferred,2026-12-09):官方要求後出的卡疊在上面。FD 內同名卡的卡圖相同,沒有在瀏覽器實測;FC 收錄後(FD-001 與 FC-001 クール可以混疊)仍未實測,記在 `todo.md`。

## 封魔的自動 pass(change `seal-auto-pass`)

- 線上房每個時機都問蓋著卡的玩家(online-room design);這個時機不能翻開時 `pending.selections` 是空的,面板只有「不翻開」與倒數。
- `scheduleAutoPass`(`render()` 呼叫):開關開著、被問的是自己、`selections` 是空的時,100ms 一個 tick 累計 3 秒(`AUTO_PASS_MS`)後送 `choose {use: false}`。`render()` 在演出播完後才被呼叫,倒數自然從演出結束開始。
- 「同一次詢問」的鍵是 `S.pending` 這個物件:新的快照是新的物件;只更新連線狀態的推送不換 `S`,倒數照舊。送出後記在 `AUTO_PASSED`,更新回來之前不重複送出。
- `#modal`(卡片內容、放大、墓地清單)或 `#menu` 開著時歸零,關閉後重新倒數;關掉開關、狀態改變、`leave()` 時取消。
- 開關 `#auto-pass` 在頂列,只在線上房顯示;`localStorage` 的 `dc-seal-auto-pass`,不是 `"off"` 就算開(預設開)。
- 沒有事件的推送:`handlePush` 比較 `pending`、`legal`、`awaited`,不同就換成新的快照(不播動畫)。不翻開封魔之後沒有東西要結算時,指令被接受但沒有事件;原本只當成連線狀態改變,畫面會停在詢問。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 不能用時 3 秒自動 pass,開關預設開 | Project Decision(使用者 2026-12-09) | 參考 gash_card_battle;使用者知悉開著時剛好 3 秒仍透露「不能用」 |
| 拿掉「本回合不再詢問」按鈕 | Project Decision(使用者 2026-12-09) | 見 game-engine design |
| 開關只在線上房顯示 | Project Decision(使用者 2026-12-09 確認只有線上房每個時機都問) | 其他模式不會出現不能翻開的詢問 |
| 查看卡片時暫停,關閉後重新倒數 3 秒 | Inferred(比照 gash) | gash 的使用者決定 |
| 驗收只有手動的雙瀏覽器腳本,沒有進測試套件 | 已知限制 | 專案還沒有瀏覽器測試的基礎設施 |

## 驗收方式

目前沒有進 pytest 的瀏覽器測試。畫面以 Playwright 腳本驅動 headless Chromium 驗收(實際點擊、動畫播完後 DOM 的 `data-uid` 與 `GET /state` 一致、依 `legal` 隨機下指令打完整局);腳本以 `Anim.idle()` 等待動畫播完;dev 依賴含 `playwright`,WSL 需先 `playwright install-deps chromium`。

## 首頁的版本號(change `docker-deployment`)

- 首頁副標題下方以小字顯示 `ui.home.version`(「版本 {version}」),值來自 `GET /api/meta`;本機開發顯示「版本 dev」。取得失敗時留空,不影響其他功能。
- 用來在發布後確認新版已上線。

| 決定 | 狀態 | 理由 |
|---|---|---|
| `dev` 也照樣顯示 | Inferred(agent 2026-12-12) | 本機開發時看得出不是正式版 |
| 版本號旁有公開倉庫的連結(change `home-repo-link`) | Project Decision(使用者 2026-12-12) | 寫在 `index.html`,版本號取得失敗時照常顯示 |
| 連結只放首頁,對戰畫面不放 | Inferred(agent 2026-12-12) | 頂列空間有限 |

## 規則頁(change `rules-page`)

- 獨立的遮罩 `#rules`(在動畫層之上),首頁 `#home-rules` 與頂列 `#game-rules` 開啟。不用 `#modal`:它開著時會暫停封魔的自動 pass,而且會被卡片放大檢視取代。Esc 只關最上層的規則頁;關閉後焦點回到開啟的按鈕。
- 內容檔 `frontend/i18n/rules.<lang>.json`:`sections` 每段有 `id`、`title`、`blocks`,區塊是 `p`、`list`、`table`、`note`(和說明書不同、或說明書沒寫的地方)、`figure`(圖例)其中一種,文字以純文字放進畫面。第一次開啟時才載入;失敗時在規則頁內說明,下次開啟再試。
- 圖例(change `rules-figures`):內容檔只有圖的名稱與依序對應的說明 `items`,構成寫在 `app.js` 的 `RULE_FIGURES`。使用既有的卡圖,載入失敗時顯示卡名;場地配置以 CSS grid 畫,位置同對戰畫面自己那一側。卡面讀法用 FD-038(數值各不相同、有魔法),標示框是卡圖的百分比,換這張卡圖時要重新確認位置;編號放在框外,不蓋住費用的圓點。
- 各語言的結構必須相同,簡中由 `tools/build_zh_cn.py` 產生。`tests/test_rules_page.py` 檢查結構、漏翻,以及起手張數、得點上限、牌組張數等數字與程式常數一致;其他文字沒有自動檢查,改規則時要人工同步(AGENTS.md「多語」)。
- 已知限制:規則頁蓋住盤面,開著時輪到自己或有封魔可以翻開,沒有另外提醒。開關、跳段、線上更新、計時與自動 pass 以臨時的瀏覽器腳本驗過,沒有進測試套件。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 網站要有給玩家看的規則 | Project Decision(使用者 2026-12-12) | 上線後使用者指出缺少 |
| 內容以引擎的裁決為準,和說明書不同處加附註 | Inferred(agent 2026-12-12) | 玩家照著讀到的規則操作,結果必須和裁決一致 |
| 讀規則時不暫停計時與自動 pass | Inferred(agent 2026-12-12) | 不讓對手多等 |
| 規則頁要有圖例 | Project Decision(使用者 2026-12-12) | — |
| 六張圖例的選擇與範例卡 | Inferred(agent 2026-12-12) | 挑文字最難說明的部分 |
| 不做互動教學 | Inferred(agent 2026-12-12) | 先補上缺少的規則 |

## 指令不重複送出(change `turn-skip-fix`)

起因:單機房的一次回應會包含整個 NPC 回合;攻擊送出後舊盤面仍可操作,多按的「結束回合」會排隊,把自己的新回合直接結束。

- 鎖定放在 `send()`(所有指令的唯一入口):`BUSY` 從送出到 `applyUpdate` 的各段都完成。線上房的盤面由推送更新,只鎖到 POST 回應為止,而且不擋 `choose`:推送可能比回應先到,擋掉的話封魔的自動 pass 會漏送。
- 線上房不會發生跳過自己回合的問題(對手的回合由真人進行,多送的指令得到 `turn.not_yours`),鎖定只是避免連點。
- 「結束回合」可不可以按集中在 `refreshEndTurn()`:`legal` 有 `end_turn`、不在 `BUSY`、而且距離新回合開始滿 1 秒。時間到時重新計算。
- 提示「攻擊後回合自動結束」依事件判斷:同一位玩家的 `attack_declared` 之後出現 `turn_ended`;中間可能隔著封魔的詢問,所以跨回應記錄。NPC 與對手的攻擊不提示。
- 已知限制:伺服器仍接受排隊的指令,同一個座位開兩個分頁時仍可能發生;連按超過 1 秒緩衝也會結束新回合。以臨時的瀏覽器腳本驗過(動畫開與關),沒有進測試套件。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 攻擊後自動結束回合要有提示 | Project Decision(使用者轉達的玩家回饋) | — |
| 回應處理完之前不送其他指令 | Inferred(agent) | 盤面還是舊的,玩家的點擊不是針對新回合 |
| 新回合開始 1 秒內不能結束回合 | Inferred(agent) | 連點跳過演出的位置和「結束回合」重疊時會誤按 |

## 不能做的原因與攻擊的預測(change `action-hints`)

- 選單在可做的動作之後以 `blockedItems()` 列出快照的 `blocked`(灰色、不可按),文字用 `error.*`,費用不夠改用短的 `ui.blocked.no_mana`。`playable` 的標示仍只看 `actionsFor()`。
- 攻擊項目下面以 `forecastNode()` 顯示快照 `forecasts` 中 `target` 相同的一筆。前端不自己計算。
- 四種語言與手機寬度以臨時的瀏覽器腳本驗過,沒有進測試套件。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 顯示無法出牌的原因、攻擊前顯示預測 | Project Decision(使用者轉達的玩家回饋,2026-12-13) | 新手看不出原因與結果 |
| 費用不夠只提示「魔源不足」 | Project Decision(使用者 2026-12-13) | — |
| 會讓對手獲勝時只用紅字警告,不另外要求確認 | Project Decision(使用者 2026-12-13) | 不增加點擊 |

## NPC 的牌組隨機(change `theme-presets`)

- 在前端抽(`deckSpec()`),API 不變。範圍是預組,不含玩家存的牌組。抽到哪一副不另外告知。
- 「隨機」只在對 NPC 時列出;切換模式再回來時保留對 NPC 的選擇。

| 決定 | 狀態 | 理由 |
|---|---|---|
| NPC 的牌組有隨機選項,預設隨機 | Project Decision(使用者 2026-12-13) | — |
| 隨機只從預組抽、不顯示抽到哪一副 | Inferred(agent 2026-12-13) | 玩家存的牌組可能是半成品;對手的牌組本來就不公開 |

## 封魔的提示(change `add-tutorial`)

- 觀看者看得到內容的封魔由 `sealNode()` 畫成卡背(保留 uid 與點選),角落疊一個不接受點擊的小圓圖 `.seal-hint`,只取卡圖上半的圖案。看不到內容的只有卡背。
- 教學的面板、目標發光與鎖定在 `frontend/tutorial.js`,見 tutorial design。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 看得到的封魔顯示卡背加小圓圖 | Project Decision(使用者 2026-12-13) | 封魔是蓋著的;小卡圖看起來像多一張卡,所以改成小圓 |
| 本機雙方對戰時,兩邊的封魔都這樣顯示 | Inferred(agent) | 同一個畫面操作雙方,本來就都看得到 |

## 查看牌組(change `view-deck-list`)

- 快照的玩家有 `deck_list` 時,牌堆格加 `.viewable` 與點擊,開 `showDeckList()`;沒有時(對手)維持原樣、不可點。視窗沿用墓地的 `openModal` 與 grid,依牌組構築頁的 `TYPE_ORDER` 分組;`left` 為 0 的卡加 `.gone` 淡化。
- 點卡以卡號 `zoomCard()` 放大(牌堆中的卡不公開 uid,不用右側的 `showDetail`);點擊要 `stopPropagation`,否則冒泡到 `#modal` 會被當成點外面而立刻關閉。
- 標題的玩家名稱用 `P()`,和墓地相同(對 NPC 時是「玩家 1」)。
- 對 NPC、本機雙方、教學、390px 寬以臨時的瀏覽器腳本驗過,沒有進測試套件。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 點牌堆開牌組視窗,顯示「剩餘 / 帶入」 | Project Decision(使用者 2026-12-13) | — |
| 牌堆裡沒有的卡淡化、不隱藏 | Inferred(agent 2026-12-13) | 一眼看到整副牌組與已經用掉的部分 |

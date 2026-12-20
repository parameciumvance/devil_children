# battle-api Specification

## Purpose
對戰服務的 HTTP 介面：建立房間、提交指令、取得依觀看者過濾的對局快照與事件，以及前端需要的預組與卡片資料。

## Requirements

### Requirement: 建立本機房
`POST /api/rooms` SHALL 接受 `{mode: "local", decks: [<牌組>, <牌組>], seed?, first_player?}`,以兩副牌組開局,並回傳房號 `code`、雙方的玩家 token `player_tokens`(索引即玩家)、開局事件 `events` 與觀看者 `all` 的快照 `state`。每副牌組是預組的 id(字串),或自訂牌組 `{name?, cards: [{id, count}]}`。自訂牌組 MUST 由伺服器以構築規則檢查(40 張以上;魔源以外同名卡最多 4 張;卡號存在;張數是正整數),不合法時回 422 `deck.invalid`,訊息列出每一條違規;格式不對回 422 `deck.bad_request`。預組不存在、`decks` 不是兩副(線上房見 `online-room`),或 `mode` 不支援時 MUST 回 4xx 與錯誤碼,且不建立房間。同樣的 `seed` 與 `first_player` MUST 產生相同的開局。

#### Scenario: 建立本機房
- **WHEN** 以 `{mode: "local", decks: ["starter", "theme-magic"], seed: 1}` 建房
- **THEN** 回應含 6 碼房號、兩個不同的 token、`first_player_decided` 等開局事件,`state` 的觀看者為 `all`,且雙方手牌都含卡號

#### Scenario: 不存在的預組
- **WHEN** `decks` 含不存在的預組 id
- **THEN** 回應 422,`code` 為 `deck.not_found`,房間數不變

#### Scenario: 尚未支援的模式
- **WHEN** 以 `local`、`npc`、`online` 以外的 `mode` 建房
- **THEN** 回應 422,`code` 為 `room.mode_unsupported`

#### Scenario: 自訂牌組
- **WHEN** `decks` 的第一副是合法的 `{cards: [...]}`(共 40 張)
- **THEN** 玩家 0 的手牌與牌堆合計 40 張,都是那副牌組裡的卡

#### Scenario: 不合法的自訂牌組
- **WHEN** 自訂牌組含 5 張同名的仲魔,或只有 39 張,或含不存在的卡號
- **THEN** 回應 422,`code` 為 `deck.invalid`,房間數不變

### Requirement: 提交指令
`POST /api/rooms/{code}/commands` SHALL 以標頭 `X-Player-Token` 識別玩家,接受 `{command: {...}}`。伺服器 MUST 以 token 對應的玩家覆寫指令中的 `player`。合法時回傳 `{actor, events, state}`;引擎拒絕時 MUST 回 400 與引擎的錯誤碼,且對局狀態不變。房號不存在 MUST 回 404 `room.not_found`;token 不屬於該房 MUST 回 403 `room.bad_token`。

#### Scenario: 合法指令
- **WHEN** 回合玩家以自己的 token 提交 `{type: "place_source", card: <手牌中的魔源 uid>}`
- **THEN** 回應 200,`events` 含 `source_placed`,`state` 中該魔源在上魔力場

#### Scenario: 非法指令
- **WHEN** 非回合玩家以自己的 token 提交 `{type: "end_turn"}`
- **THEN** 回應 400,`code` 為 `turn.not_yours`,之後讀取的快照與提交前相同

#### Scenario: 自報玩家被忽略
- **WHEN** 玩家 1 的 token 提交 `{type: "end_turn", player: 0}`,而目前是玩家 0 的回合
- **THEN** 回應 400 `turn.not_yours`

#### Scenario: 錯誤的 token
- **WHEN** 提交時沒有帶 token,或帶了其他房間的 token
- **THEN** 回應 403 `room.bad_token`

### Requirement: 對局快照
`GET /api/rooms/{code}/state` SHALL 以 `X-Player-Token` 決定觀看者(本機房一律為 `all`)並回傳快照。快照 MUST 包含:回合數、回合玩家、先攻玩家、階段、是否必須先放魔源、勝者與勝因、等待中的玩家 `awaited`,以及雙方的手牌、牌堆張數、墓地、上 / 下魔力場、交戰區與備戰區的仲魔、封魔、得點。每張卡以 `{uid, card}` 表示(`card` 為卡號)。仲魔 MUST 另附目前的攻擊力、HP、得點、傷害、狀態、疊放的卡、魔裝、屬性與結界屬性(數值含魔裝與回合內的加減),以及 `owner`(卡的所有者)、`temp`(回合結束時會送墓地)、`finisher`(有已實作的必殺)。快照 MUST 另附 `pending`(等待中的選擇,沒有時為 null)與 `lands`(本回合生效的ランド屬性)。快照 MUST 附上 `legal`:等待中的玩家目前可以提交的指令清單(付費省略,由伺服器自動挑選);遊戲結束時為空。等待選擇時 `legal` 只有 `choose` 指令,且要以被問的玩家的 token 提交。

快照 MUST 另附 `playing`:已經從手牌打出、還在等封魔回應的卡(`{uid, card, player, action}`,`action` 是 `summon` / `harmonize` / `equip` / `necroma` / `spell`),雙方都看得到。`pending.kind` 另有 `option`(起手重抽)、`player`、`retarget`(見 game-engine「中途的選擇」)。對局可能在第 1 回合開始之前就有等待中的選擇(起手重抽,這時 `turn` 為 0)。

#### Scenario: 仲魔數值含魔裝
- **WHEN** 交戰區的ミズチ(20 / 20)裝備ハイドアーマー(+10 / +30)後讀取快照
- **THEN** 該仲魔的 `attack` 為 30、`hp` 為 50,`equips` 含該魔裝

#### Scenario: 合法指令清單
- **WHEN** 先攻首回合、手牌有魔源時讀取快照
- **THEN** `legal` 只有 `place_source` 指令,每個手牌魔源一個

#### Scenario: 等待另一位玩家選擇
- **WHEN** 玩家 0 對玩家 1 使用マリンカリン後讀取快照(觀看者 `all`)
- **THEN** `pending.kind` 為 `cards`、`pending.player` 為 1,`awaited` 為 1,`legal` 全部是 `choose`

#### Scenario: 打出的卡
- **WHEN** 玩家 0 召喚仲魔、玩家 1 正被問要不要翻開封魔時讀取快照
- **THEN** `playing` 有那張仲魔(`action: "summon"`),牠不在玩家 0 的手牌也不在場上

### Requirement: 依觀看者過濾
快照與事件 SHALL 依觀看者過濾,過濾只在伺服器的單一位置進行。觀看者為某一玩家時,對手的手牌與牌堆 MUST 只給張數、對手蓋著的封魔 MUST 只表示「有封魔」而不含卡號、對手抽到的卡 MUST 不含卡號;等待中的選擇只有被問的玩家看得到內容,其他玩家 MUST 只看到 `{kind: "wait", player}`;`hand_revealed` 事件的 `cards` 與 `card_ids` 只有使用者與被看的玩家看得到;`deck_peeked` 事件的 `cards` 與 `card_ids` 只有使用者看得到,牌堆的主人也 MUST NOT 看到。觀看者為 `all` 時全部公開。

#### Scenario: 玩家視角看不到對手手牌
- **WHEN** 以觀看者 0 產生快照
- **THEN** 玩家 1 的手牌只有張數,玩家 1 的封魔只有 `hidden: true`

#### Scenario: 全視角
- **WHEN** 以觀看者 `all` 產生快照
- **THEN** 雙方手牌與封魔都含卡號

#### Scenario: 抽牌事件
- **WHEN** 以觀看者 0 過濾玩家 1 的 `card_drawn` 事件
- **THEN** 事件保留 `player`,但不含 `card`

#### Scenario: 看不到對手的選項
- **WHEN** 玩家 1 被問要不要翻開封魔時,以觀看者 0 產生快照
- **THEN** `pending` 為 `{kind: "wait", player: 1}`,`legal` 為空

#### Scenario: 看牌堆的內容
- **WHEN** 玩家 0 看玩家 1 的牌堆,以觀看者 1 過濾事件與快照
- **THEN** `deck_peeked` 沒有 `cards`,`pending` 是 `{kind: "wait", player: 0}`

### Requirement: 事件記錄
`GET /api/rooms/{code}/events` SHALL 回傳該房自開局以來依觀看者過濾的全部事件(依發生順序),供前端重新整理後重建行動記錄。帶 `since=N` 時 SHALL 只回傳序號 N 之後的事件(序號 = 事件在記錄中的位置,從 0 起算)。指令、建房與加入的回應 SHALL 帶 `seq`(回應當下事件記錄的長度)。線上房尚未開局時回傳空清單。

#### Scenario: 重建記錄
- **WHEN** 開局後提交兩個合法指令,再讀取事件
- **THEN** 回應依序含開局事件與兩次指令產生的事件

#### Scenario: 只取後段
- **WHEN** 記下某次回應的 `seq`,再提交一個合法指令,然後以 `since=<那個 seq>` 讀取事件
- **THEN** 回應只含那個指令產生的事件

### Requirement: 預組與卡片資料
`GET /api/decks` SHALL 回傳預組清單 `[{id, name, count, cards: [{id, count}]}]`;`GET /api/cards` SHALL 回傳全部卡片定義(`data/cards.json` 的欄位,另加 `implemented`:該卡的效果已由引擎實作,或該卡不需要效果實作時為 true),供前端顯示數值與卡面原文。`GET /api/card-text/{lang}` SHALL 回傳 `data/cards.<lang>.json` 的內容(顯示用的卡名、效果文、魔法名、種族);沒有該語言時 MUST 回 404 `lang.not_found`。

#### Scenario: 列出預組
- **WHEN** 請求 `GET /api/decks`
- **THEN** 回應含 `starter` 與 `theme-magic`,張數各 40,`cards` 的張數合計等於 `count`

#### Scenario: 效果是否已實作
- **WHEN** 請求 `GET /api/cards`
- **THEN** 降魔傳 FD-001–163 與 FC-001–042 的 `implemented` 都是 true

#### Scenario: 卡片文字
- **WHEN** 請求 `GET /api/card-text/zh-TW`
- **THEN** 回應涵蓋全部卡號,FD-053 的 `name` 是代理版卡名;請求 `GET /api/card-text/xx` 時回應 404 `lang.not_found`

### Requirement: 靜態前端
服務 SHALL 在 `/` 提供 `frontend/` 的對戰畫面,卡圖在 `/assets/cards/<卡號>.webp`。

#### Scenario: 首頁
- **WHEN** 請求 `GET /`
- **THEN** 回應 200 的 HTML

### Requirement: NPC 房
`POST /api/rooms` 的 `mode` 為 `npc` 時 SHALL 建立真人對 NPC 的房間:`decks` 的第一副是真人(玩家 0)的、第二副是 NPC(玩家 1)的;`player_tokens` 只有真人的一個 token;回應與之後的快照 MUST 以真人為觀看者(NPC 的手牌只有張數、蓋著的封魔不含卡號、NPC 抽到的卡不含卡號),並附 `mode: "npc"` 與 `npc: 1`。輪到 NPC 輸入時(它的回合,或它要回答選擇),伺服器 SHALL 在同一個請求內讓 NPC 連續下指令,直到輪到真人或對局結束,並把這段期間的事件接在回應的 `events` 後面。建房與提交指令的回應 SHALL 另附 `steps`:依序每個指令一段 `{events, state}`(第一段是建房的開局或真人的指令,之後 NPC 的每個指令各一段,`state` 是該指令結算後的快照),讓畫面能一個行動一個行動地更新;各段的事件相接等於 `events`,最後一段的 `state` 等於回應的 `state`。本機房的 `steps` 只有一段。NPC 先攻時,建房的回應 MUST 已經包含它的第一個回合。NPC 房 MUST NOT 提供金手指(403 `debug.forbidden`)。本機房的快照同樣附 `mode: "local"` 與 `npc: null`。

#### Scenario: 建立 NPC 房
- **WHEN** 以 `{mode: "npc", decks: [...], first_player: 0}` 建房
- **THEN** `player_tokens` 只有一個,`state.viewer` 為 0,`state.players[1].hand` 是 `{count: 7}`,`state.awaited` 為 0

#### Scenario: NPC 在同一個回應走完回合
- **WHEN** 真人提交 `end_turn`
- **THEN** 回應的事件依序含 NPC 的回合開始與下一個真人的回合開始,`state.awaited` 為 0;NPC 的 `card_drawn` 不含 `card`;`steps` 的第一段是真人的指令(`state.awaited` 為 1),之後 NPC 每個指令一段

#### Scenario: NPC 先攻
- **WHEN** 以 `first_player: 1` 建房
- **THEN** 回應的事件已含 NPC 的第一個回合,`state.awaited` 為 0

### Requirement: 快照的魔力池
快照中每位玩家 MUST 另附 `pool: {red, blue}`:以魔法得到、還沒用掉的魔力(見 game-engine「魔法產生的魔力」)。雙方都看得到。`legal` 列出的指令 MUST 把魔力池算進付得起的範圍。

#### Scenario: 得到魔力之後
- **WHEN** 玩家 0 的とけいウサギ使用魔法之後,玩家 1 讀取快照
- **THEN** `players[0].pool` 是 `{red: 0, blue: 1}`

### Requirement: 錯誤回應的參數
伺服器回應錯誤時 SHALL 回傳 `{code, reason, message, params}`:`params` 是讓前端組出說明的資料(沒有時為 `{}`);同一個錯誤碼有幾種說明時 `reason` 區分是哪一種(例如 `spell.no_effect` 的 `no_hand`),只有一種時為 `null`;`message` 是伺服器端的中文說明,只在前端沒有翻譯時使用。說明含動態內容(卡號、數字、模式等)的錯誤 MUST 把該內容放在 `params`。`deck.invalid` 的 `params` MUST 是 `{player, problems}`(`problems` 見 card-data「牌組檢查的結果」)。

#### Scenario: 牌組不合法
- **WHEN** 以含 5 張ミズチ的自訂牌組建房
- **THEN** 回應 422,`code` 為 `deck.invalid`,`params.problems` 含 `deck.too_many_copies`

#### Scenario: 同一個錯誤碼的不同說明
- **WHEN** 只指定一副牌組建本機房
- **THEN** 回應 422,`code` 為 `deck.bad_request`,`reason` 為 `two_decks`

### Requirement: 服務資訊
`GET /api/meta` SHALL 回傳 `{"version": ...}`:值取環境變數 `DEVIL_VERSION`,沒有設定時是 `"dev"`。這個端點不需要任何身分,也用於容器的健康檢查。

#### Scenario: 未設定版本
- **WHEN** 沒有設定 `DEVIL_VERSION` 時呼叫 `GET /api/meta`
- **THEN** 回 200,`version` 是 `"dev"`

#### Scenario: 設定版本
- **WHEN** `DEVIL_VERSION=v0.1.0` 時呼叫 `GET /api/meta`
- **THEN** 回 200,`version` 是 `"v0.1.0"`

### Requirement: 快照的操作提示
快照 MUST 附上 `blocked`(不能做的動作與原因)與 `forecasts`(每個攻擊指令的預測),內容見 game-engine「不能做的動作的原因」「攻擊的預測」。兩者和 `legal` 一樣只給能代表等待中玩家的觀看者,其他人 MUST 得到空清單。

#### Scenario: 對手看不到
- **WHEN** 輪到玩家 0,玩家 1 讀取快照
- **THEN** `blocked` 與 `forecasts` 為空

### Requirement: 教學房
`POST /api/rooms` 的 `mode` 為 `tutorial` 時 SHALL 建立教學房:不需要牌組,先攻固定為玩家,回傳玩家座位的 token。教學房的快照 MUST 附上 `tutorial`:步驟代號、目前第幾步與總步數、這一步接受的指令、要點來看的卡、是否為最後一步、是否為自由操作的挑戰(`free`)、挑戰已打開的提示層數(`hint`)與第三層提示要點的指令(`hint_expect`,贏不了時為空)。提交這一步不接受的指令 MUST 以 409 `tutorial.locked` 拒絕且狀態不變;挑戰接受所有合法的指令,回合結束還沒獲勝時,回應的 `steps` MUST 先有回合結束的演出,再有回到挑戰開始的局面與 `tutorial_retry` 事件(`score`:回合結束時玩家的得點)。`POST /api/rooms/{code}/tutorial/next` SHALL 從說明的步驟前進一步並回傳 `steps`;目前的步驟要做指定操作或是挑戰時 MUST 以 `tutorial.locked` 拒絕,不是教學房時 MUST 以 `tutorial.not_tutorial` 拒絕。`POST /api/rooms/{code}/tutorial/retry` SHALL 把挑戰的局面回到開始並產生 `tutorial_retry` 事件;`POST /api/rooms/{code}/tutorial/hint` SHALL 打開下一層提示(最多 3 層)。這兩個端點在不是挑戰的步驟 MUST 以 409 `tutorial.not_challenge` 拒絕,不是教學房時 MUST 以 `tutorial.not_tutorial` 拒絕。教學房 MUST 拒絕金手指與棄權。

#### Scenario: 不接受的指令
- **WHEN** 這一步要放魔源,提交 `end_turn`
- **THEN** 回應 409 `tutorial.locked`,對局與步驟不變

#### Scenario: 不是教學房
- **WHEN** 對 NPC 房呼叫 `tutorial/next`
- **THEN** 回應錯誤 `tutorial.not_tutorial`

#### Scenario: 挑戰失敗
- **WHEN** 挑戰中提交 `attack`(還沒用アギラオ)
- **THEN** 回應的 `steps` 最後一段的快照回到挑戰開始,事件含 `tutorial_retry`(`score` 19),步驟仍是挑戰

#### Scenario: 不是挑戰時要提示
- **WHEN** 在第 1 步呼叫 `tutorial/hint`
- **THEN** 回應 409 `tutorial.not_challenge`,提示層數不變

### Requirement: 快照的牌組資訊
快照中每位魔力戰士 SHALL 附 `deck_list`:該玩家所擁有的每種卡一筆 `{card, total, left}`,`card` 為卡號,`total` 為該玩家擁有的這種卡的張數(開局帶入的牌組;本機房以金手指加入的卡也算在內),`left` 為目前在牌堆中的張數。`deck_list` 依卡號排序,MUST NOT 透露牌堆的順序。觀看者看不到該玩家的私密資訊時(見「依觀看者過濾」),`deck_list` MUST 為 null。

#### Scenario: 開局後的牌組資訊
- **WHEN** 玩家 0 以 40 張的牌組開局、起手 7 張後,以觀看者 0 讀取快照
- **THEN** 玩家 0 的 `deck_list` 的 `total` 合計 40、`left` 合計等於 `deck_count`,每種卡的 `total` 等於牌組中的張數

#### Scenario: 抽牌與打出後的剩餘張數
- **WHEN** 牌組中有 3 張的某種仲魔,1 張在手牌、2 張在牌堆時讀取快照
- **THEN** 該卡一筆的 `total` 為 3、`left` 為 2;把手牌那張召喚上場後 `left` 仍為 2;再抽到一張後 `left` 為 1

#### Scenario: 對手的牌組資訊
- **WHEN** 以觀看者 0 讀取快照
- **THEN** 玩家 1 的 `deck_list` 為 null;以觀看者 `all` 讀取時雙方都有 `deck_list`

### Requirement: 快照的支付方式
快照 SHALL 附上 `payments`,與 `legal` 一一對應:要付費的指令(召喚、調和、魔裝、降魔、魔法)是它的支付方式清單,每一種是要動用的魔源 uid 陣列,第一種是預設;不付費的指令(含放置封魔)與費用全由魔法得到的魔力支付的指令是 `null`。指令本身帶 `payment` 時,清單只列能讓指令合法的支付方式,第一種與指令帶的相同。`payments` 和 `legal` 一樣只給能代表等待中玩家的觀看者。

#### Scenario: 對應合法指令
- **WHEN** 輪到玩家 0,上魔力場有紅寶石 2、藍寶石 1,手牌有費用 紅 1 + 白 1 的仲魔,玩家 0 讀取快照
- **THEN** 該仲魔的每個 `summon` 指令在 `payments` 的對應位置是兩種支付方式:兩張紅寶石,與一張紅寶石加藍寶石;`end_turn` 的位置是 `null`

#### Scenario: 對手看不到
- **WHEN** 輪到玩家 0,玩家 1 讀取快照
- **THEN** `payments` 為空清單

### Requirement: 隨機生成牌組
`GET /api/random-deck` SHALL 回傳一副依 deck-builder「隨機生成牌組」生成的牌組 `{count, cards: [{id, count}]}`(依卡號排序)。可帶整數參數 `seed`:同一個 `seed` MUST 得到相同的牌組;不帶時每次不同。生成的牌組以自訂牌組的形式用於建房,伺服器不保存它。

#### Scenario: 同一個種子
- **WHEN** 兩次請求 `GET /api/random-deck?seed=7`
- **THEN** 兩次的 `cards` 相同,`count` 是 40

#### Scenario: 用生成的牌組開局
- **WHEN** 把 `GET /api/random-deck` 的 `cards` 當作自訂牌組建立 NPC 房
- **THEN** 建房成功

### Requirement: 快照的結界清單
快照中的仲魔 SHALL 以 `barriers`(屬性的陣列,可以是空的)表示目前生效的全部結界,含魔裝給的;取代原本單一值的 `barrier`。介面 SHALL 在該仲魔上標出每一種。

#### Scenario: 魔裝給的結界
- **WHEN** 有【結界闇】的仲魔裝著天使の翼
- **THEN** `barriers` 含 `dark` 與 `water`,畫面標出兩種結界

### Requirement: 看到的卡附卡號
手牌與牌堆裡的卡不在觀看者的快照中,所以 `hand_revealed`、`deck_peeked`、`deck_revealed` 事件,以及 `order` 與ゴールデン盗賊団的 `pending`,SHALL 在 `cards`(uid)之外附上依序對應的 `card_ids`(卡號)。`card_ids` 的過濾 MUST 與 `cards` 相同。

#### Scenario: 看對手的手牌
- **WHEN** 線上房的玩家 0 以效果看玩家 1 的手牌
- **THEN** 玩家 0 收到的 `hand_revealed` 有 `card_ids`,行動記錄顯示卡名

### Requirement: 快照的魔源資訊
快照的每位玩家 SHALL 附 `extra_sources`(這回合還能多放幾張マグネタイト或魔石),`pool` SHALL 含 `white`。線上房逾時代打遇到 `order` 時 SHALL 照原本的順序回答,遇到ガネーシャ的詢問時 SHALL 選擇不捨牌。

#### Scenario: 使用金蘋果派之後
- **WHEN** 使用金のリンゴパイ後讀取快照
- **THEN** 該玩家的 `extra_sources` 是 1;放魔石後變成 0

### Requirement: 快照標示不受傷害的仲魔
快照的每隻仲魔 SHALL 有布林欄位 `guard`:這回合不受傷害時為 true。雙方都看得到。

#### Scenario: ホーリーバリア
- **WHEN** 翻開ホーリーバリア指定一隻聖仲魔
- **THEN** 雙方快照中那隻仲魔的 `guard` 為 true,對手的回合結束後為 false

### Requirement: 放回牌堆的卡
仲魔放回牌堆的事件 `demon_to_deck {player, demon, cards, trashed}` SHALL 對雙方公開,因為那些卡原本就在場上;之後的牌堆內容 MUST 照樣只給張數。

#### Scenario: 對手看到事件
- **WHEN** 攻擊的仲魔因ダークゲート放回牌堆
- **THEN** 雙方都收到 `demon_to_deck`,快照只有牌堆的張數

### Requirement: 標示以封魔區為對象的降魔
`GET /api/cards` 的每張卡 SHALL 有布林欄位 `targets_seal`:這張降魔的 `target_player` 指的是那位魔力戰士的封魔區時為 true,畫面據此讓玩家點封魔區。

#### Scenario: 魔力探知機與デビゲノム
- **WHEN** 取得卡片清單
- **THEN** 只有 SD-038 與 SD-039 的 `targets_seal` 為 true

### Requirement: 封魔區的卡進墓地的事件
蓋著的卡因效果進墓地時,`card_trashed` 的 `zone` SHALL 是 `"seal"`,並對雙方公開是哪一張(墓地是公開的)。

#### Scenario: 對手的封魔
- **WHEN** 以魔力探知機指定對手的封魔區
- **THEN** 雙方都收到 `card_trashed`,`zone` 是 `"seal"`,帶有那張卡的 uid

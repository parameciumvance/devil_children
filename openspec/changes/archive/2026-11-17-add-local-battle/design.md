## Context

引擎(`src/devil/engine/`)已提供 `new_game` / `submit` / `IllegalCommand` / `awaited_player` / `legal_commands`,介面與 gash_card_battle 相同。gash 的服務層(`src/gash/api/app.py`、`rooms.py`、`views.py`)與前端(`frontend/app.js`,vanilla JS)是本 change 的範本,但只取本機房需要的部分。

## Goals / Non-Goals

**Goals:**
- 房間、視角過濾與指令提交的結構一次做對,之後加 WebSocket、線上房與 NPC 只是增加,不用改寫。
- 前端不含任何規則判斷:可做什麼完全由快照的 `legal` 決定。

**Non-Goals:**
- 房間閒置回收、計時器、斷線重連、觀戰(屬於 online-room)。
- 動畫、音效、手機版排版的細修;卡圖以外的美術。
- 瀏覽器自動化測試進 pytest(之後需要時另加,標 `slow`)。本 change 以 Playwright 腳本手動驗收;dev 依賴已加入 `playwright`。

## Decisions

### 服務結構

```
src/devil/api/
  app.py     FastAPI:路由、錯誤轉換、靜態檔
  rooms.py   Room(code, mode, tokens, game, events);RoomStore(記憶體 dict)
  views.py   snapshot(game, viewer)、filter_events(events, viewer):唯一的視角過濾點
  debug.py   金手指操作(只改 Game,不經 submit)
frontend/
  index.html、app.js、style.css
```

- 事件記錄直接用引擎的 `game.log`(開局事件與每次合法指令的事件都會累積在這裡),金手指的 `debug_edit` 也附加在後面;`GET /events` 由它過濾而來,房間不另存一份。
- 房號 6 碼(大寫英數),token 為 `secrets.token_hex(12)`;本機房建房時一次發兩個 token。
- 同一房間的指令以 `asyncio.Lock` 序列化(gash 相同做法);本機房其實只有一個瀏覽器,但線上時需要。
- 啟動:`.venv/bin/uvicorn devil.api.app:app --reload`。

### 觀看者

- 觀看者由 token 決定。本機房任何一個 token 的觀看者都是 `all`(雙方手牌全開,使用者決定);線上房才會是 `0` / `1`。`views.py` 從一開始就實作 `0` / `1` 的過濾並有測試,避免之後補做時漏掉。
- 過濾內容:對手的手牌與牌堆只給張數;對手的封魔只給 `{hidden: true}`;對手的 `card_drawn` 拿掉 `card`。其餘(場上、魔力場、墓地、得點)本來就公開。
- 引擎的 `seal_set` 事件不含封魔卡號(只有 `sacrifice` / `replaced`),不需要過濾;`replaced` 是被換下送進墓地的舊封魔,進墓地後即公開。

### 快照格式

```
{
  turn, turn_player, first_player, phase, must_place_source,
  winner, win_reason, awaited, viewer,
  players: [{
    hand: [{uid, card}] | {count},  deck_count,
    trash: [{uid, card}], mana_up: [...], mana_down: [...],
    battle: Demon | null, bench: [Demon],
    seal: {uid, card} | {hidden: true} | null,
    score
  }, ...],
  legal: [command, ...]
}
Demon = {uid, cards: [卡號...], equips: [{uid, card}], damage, status,
         attack, hp, score, attribute, barrier}
```

- `cards` 是疊放的卡(底下在前),`card` 欄位與 `/api/cards` 的 `id` 對應,前端用卡號查卡名與卡圖。
- 數值直接取引擎的 `attack_of` / `hp_of` / `score_of` / `barrier_of`,前端不自己加魔裝。
- `legal` 是 `legal_commands(game)` 的結果(只對 `awaited` 玩家;觀看者是另一位玩家時為空)。付費一律省略,由引擎自動挑選。

### 前端操作模型

```
 點手牌 / 場上仲魔 --> 從 legal 篩出與這個 uid 有關的指令
                     (card == uid、target == uid,或攻擊者 == 己方交戰區)
                  --> 浮動選單列出動作:「召喚到交戰區」「調和到 ○○」「攻擊 ○○」...
                  --> 送出指令(用 awaited 玩家的 token)--> 以回應的 state 重畫
```

- 指令與按鈕文字的對照、錯誤碼與事件的中文說明都寫在 `app.js` 的對照表;沒有對照的錯誤碼顯示原碼,方便發現漏網。
- 盤面以上下兩半呈現雙方,回合玩家那一半加框;不翻轉視角(本機全開)。
- 房號與兩個 token 存在 `localStorage`,重新整理時用 `GET /state` 與 `GET /events` 重建;讀取失敗時回首頁。

### 金手指

- 直接修改 `Game` 並在 `game.log` 加一筆 `debug_edit`,不經 `submit`:金手指刻意繞過回合、付費等規則,混進指令路徑會讓「非法指令狀態不變」的保證變複雜。
- 新卡的 uid 取目前最大 uid + 1,所有者為指定玩家;`CardInst` 登記到 `game.cards`。
- 得點限 0–19、傷害限 0 到 HP − 1:金手指不負責觸發氣絕與勝利判定,避免繞過引擎的結算路徑產生不一致的狀態。要測氣絕或勝利,先調到差一點,再用正常指令打。
- 錯誤碼:`debug.forbidden`(非本機房,403)、`debug.bad_op` / `debug.bad_card` / `debug.bad_target` / `debug.bad_value`(422)、`game.over`(409)。

## Risks / Trade-offs

- [房間只在記憶體,服務重啟就消失] → 本機測試可接受;前端讀取失敗時回首頁重開。
- [金手指新增的卡沒有出現在牌組裡,牌組張數與原本預組不同] → 刻意如此;`debug_edit` 事件讓記錄看得出來。
- [降魔在手上無法使用] → 使用者已決定先接受;選單不會出現降魔的動作,卡片仍可點開看效果文。
- [沒有瀏覽器自動化測試,UI 錯誤只能手動發現] → API 與 views 以測試覆蓋;UI 以實際開服務點一局驗收。

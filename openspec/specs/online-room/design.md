# online-room Design

房號約戰、無帳號。做法參考 `gash_card_battle` 的 online-room(change `online-room`,2026-12-07 歸檔);計時、逾時代打與沒有回應的處理是 change `turn-timer-and-absence`(2026-12-08 歸檔)。

## 結構

```
src/devil/api/rooms.py     Room(game 可為 None、decks、sockets、last_activity;計時:timer_seconds、deadline、timeout_streak、
                           streak_base、absent_since、unresponsive)、RoomStore.create_online / join / cleanup_idle、clock()
src/devil/api/app.py       POST /api/rooms(mode=online)、/join、/forfeit、/absence、/ws;_broadcast、_state、_payload;
                           tick / _tick_room / _autoplay / _close_room(lifespan 的背景迴圈每 TICK_SECONDS 秒呼叫 tick)
src/devil/api/autoplay.py  default_command(game):逾時代打的預設指令
src/devil/engine           forfeit(game, player, reason)
frontend/app.js            hostOnline / joinOnline / openOnline / connectOnline / handlePush / seatLayout / renderTimer / answerAbsence
```

## 流程

```
建房者                         伺服器                          加入者
POST /rooms {online, [deck]} -> Room(game=None, tokens={t0:0})
  <- code, token, waiting
WS /ws?token=t0&since=0      -> welcome {state: waiting}
                                                      <- POST /join {deck}
                                new_game(decks),先攻隨機      -> token, seat 1, 開局事件
  <- update(開局事件, 玩家 0 視角)
                                                      <- WS /ws?token=t1&since=<seq>
POST /commands               -> submit -> _broadcast  -> update(actor, 事件, 玩家 1 視角)
  <- HTTP 回應(同一批事件)與 update;前端以 seq 去重
```

- 指令走 HTTP,推送連線只有下行;錯誤碼直接在 HTTP 回應。
- `seq` 是事件記錄的長度。視角過濾只遮欄位、不刪事件,所以序號對每位觀看者一致;前端記住已處理的 `seq`,重連時帶 `since`。
- 線上房的前端只從推送更新畫面(`QUEUE` 依序演出);送指令時推送連線斷著才改用 HTTP 回應。沒有事件的 `update`(連線狀態改變)只更新提示,不重置正在進行的選擇。
- 斷線由前端每 1.5 秒重連;關閉碼 4401(token 無效或房間不存在)時清掉儲存的對局並回首頁。
- 畫面依自己的座位擺放:`seatLayout()` 把下方的墊與手牌列的 id 設成自己的座位(見 battle-ui design)。

## 計時、逾時代打、沒有回應

```
每 TICK_SECONDS 秒:tick() 逐一鎖住房間 -> _tick_room(room, clock())
  只看線上房、對局進行中
  1 期限到了(計時房):_autoplay 代被等待的玩家送 default_command,timeout_streak +1,重設期限
  2 更新各座位 absent_since(沒有連線的起點;連著就是 None)
  3 計時房:  unresponsive[p] = timeout_streak[p] - streak_base[p] >= 2;雙方 timeout_streak 都 >= 2 -> 關閉房間
    不計時房:unresponsive[p] = 輪到 p 且 p 斷線滿 60 秒;雙方都斷線滿 60 秒 -> 關閉房間
  4 有事件或 unresponsive 改變 -> _broadcast
```

- 期限在開局(`join`)與每個被接受的指令之後重設(`Room.reset_deadline`);被拒絕的指令不重設。對局結束後期限是 None。
- 玩家自己的指令被接受時 `Room.responded` 把他的 `timeout_streak`、`streak_base` 歸零並清除判定。
- `/absence` 的 `wait`:`streak_base = timeout_streak`(計時房)、`absent_since = 現在`(不計時房,還斷著的話)。`end`:`forfeit(game, 對手, reason="absent")`。
- `timed_out` 事件由房間層插進 `game.log`,排在代打指令的事件之前;`seq` 仍等於事件記錄的長度。
- 預設指令被引擎拒絕時,`_autoplay` 依序改試其他合法指令;都不行就只留下 `timed_out` 並記警告。
- 快照的 `time_left` 是距離期限的秒數;前端收到訊息時換算成本機的到期時刻(`deadline_at`),每 250ms 重畫倒數。
- 關閉房間:從 `store` 刪除,以 4404 關閉連線;前端收到 4404 清掉儲存的對局並回首頁。
- 測試替換 `rooms.clock` 並直接呼叫 `tick`(`TestClient` 以 context manager 使用,經 `client.portal.call`),背景迴圈的間隔調大不插手。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 不做觀戰、暱稱、牌桌 | Inferred(agent 2026-11-26;使用者只說「做線上對戰」,範圍已告知) | 先做能對打的最小集合 |
| 線上房以 `new_game(seal_ask_always=True)` 開局:蓋著卡的玩家每個時機都被問;本機房與 NPC 房不開 | 每個時機都問:Project Decision(使用者 2026-12-09,change `seal-auto-pass`);只有線上房:Inferred(agent,待確認) | 本機房是同一個人操作雙方、NPC 把對手的封魔當作不會翻開,虛張聲勢沒有對象,多出來的詢問只會讓每個動作多等 3 秒。gash 是所有模式都開 |
| 自動 pass 是被接受的指令:重設期限、不算逾時 | 已知取捨 | 蓋著卡而掛著不動的人在對手回合不會累計逾時;輪到自己的回合仍會逾時,判定不受影響 |
| 線上房建房時沒有對局,第二位玩家加入時才 `new_game` | Inferred | 與參考專案相同;開局要雙方的牌組 |
| 先攻隨機,不能指定;沒有 seed | Inferred | 線上對戰不該由建房者指定先攻 |
| 推送連線只有下行,指令仍走 HTTP | Inferred | 與參考專案相同 |
| 連線狀態(`connected`)在計時房只是提示;不計時房用它判定沒有回應 | Inferred | 計時房斷線的人照樣被計時與代打 |
| 每個被接受的指令之後重新計時(不是每回合一個總時限) | Confirmed(使用者 2026-12-08) | 一個回合由同一個人連續送很多指令,等待的人不變;每個動作各有 N 秒最簡單 |
| 被拒絕的指令不重新計時 | Inferred | 否則可以靠送非法指令無限延長 |
| 逾時代打的預設指令:自己的回合結束回合;第一回合必須放魔源時放合法指令中的第一張;重抽選保留;封魔不翻;可選效果不使用;非選不可時取引擎列出的第一個合法選項,選卡取最少張數 | Confirmed(使用者 2026-12-08 同意對照表) | 不替缺席的人做決定,能不做就不做 |
| 非選不可時自動取第一個選項,不違反 AGENTS.md「選ぶ不可自動挑第一個」 | Confirmed(使用者 2026-12-08) | 那條規範的是正常對局由誰選;代打是房間層替缺席的人送指令,事件有 `timed_out` 標記 |
| 逾時不判負;計時房連續被代打 2 次判定沒有回應,由另一方決定結束或繼續等 | Inferred(與參考專案相同) | 1 次可能只是長考 |
| 次數以代打的指令計:第一回合「放魔源」和「結束回合」各算 1 次 | Inferred | 實作最直接;先攻者第一回合完全不動就會被判定 |
| 不計時房:輪到的一方沒有連線滿 60 秒判定沒有回應;重新連上就清除 | Confirmed(要做,使用者 2026-12-08)/ Inferred(60 秒) | 不計時房沒有逾時可算 |
| 「繼續等」之後,再連續代打 2 次或再斷線 60 秒才再次判定 | Inferred(與參考專案相同) | |
| 雙方都沒有回應時刪除房間(計時房雙方連續代打都 ≥ 2,不看「繼續等」;不計時房雙方都斷線滿 60 秒) | Inferred(與參考專案相同) | 否則沒有人的對局會一直被代打 |
| 快照給 `time_left`(還剩幾秒),不給到期時刻 | Inferred | 兩邊的時鐘可能不同 |
| NPC 房與本機房不計時;首頁預設 60 秒 | Inferred | NPC 不需要被催,本機房是一個人操作雙方 |
| 棄權:線上房與 NPC 房可以,本機房不行(409) | Inferred | 本機房一個人操作雙方;與參考專案相同 |
| 閒置 2 小時且沒有連線的房間在建立新房間時回收(各種模式) | Inferred | 與參考專案相同;原本房間永遠不刪 |
| 加入連結沒有密碼,先到先得;瀏覽器只記一局 | Inferred | 最小做法 |

## 已知限制

- 房間在單一行程的記憶體:伺服器重啟對局就消失,不能開多個 worker。
- 尚未部署;對外開放需要 HTTPS 與反向代理放行 WebSocket。
- NPC 仍在請求內同步計算(battle-api design),NPC 房不使用推送。
- 每個指令重新計時,所以可以靠反覆交換仲魔(引擎沒有次數限制)無限拖延;沒有回合總時限。
- 一直在線但連續兩次來不及操作的玩家也會被判定沒有回應。
- 不計時房以連線判定:分頁被瀏覽器凍結、連線斷開時也會被判定,重新連上才清除。
- 倒數由前端依收到訊息的時刻推算,演出動畫期間顯示的是上一次的倒數;逾時以伺服器為準。

## 驗收方式

`tests/test_api_online.py`(建房 / 加入 / 錯誤、身分、推送的視角過濾、重連、連線狀態、棄權、回收)。瀏覽器以兩個獨立的 context 驗證過建房、用連結加入、輪流操作、重新整理接回、離開再返回、投降、第三人加入被拒(腳本不在 repo)。

`tests/test_api_timer.py`(計時選項、期限、各種局面的代打、連續逾時、`/absence`、不計時房斷線、關閉房間、預設指令)。瀏覽器驗證過倒數(真實速度),以及用加速 15 倍的時鐘驗證連續逾時 → 繼續等 → 結束對局、雙方都不動 → 房間關閉、不計時房輪到的人關掉分頁 → 結束對局(腳本不在 repo)。尚未在兩台機器上以真人實測。

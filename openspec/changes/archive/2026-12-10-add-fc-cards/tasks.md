## 1. 卡片資料

- [x] 1.1 由卡圖轉錄 FC-001–042,加進 `data/cards.json`(依卡號排序),套用核對規則
- [x] 1.2 與官方卡表(Wayback `cardlist/{naka,gou,maso}_maden.html`)比對:FC-001–040 沒有不一致;FC-041、042 沒有比對到(封魔的卡表沒抓到)
- [x] 1.3 同步卡圖到 `frontend/assets/cards/`(不進 git)
- [x] 1.4 使用者核對 25 張(2026-12-10 完成,沒有標出問題)(逐張 7:FC-001、002、003、004、006、007、010;屬性圖示 18:FC-025–042)

## 2. 引擎

- [x] 2.1 魔力池:`PlayerState.pool`、付費先抵、需要費用的行動後消失、回合結束消失、蓋封魔不能用且會消失
- [x] 2.2 回合開始的效果改用框架結算,可以問控制者(セイレーン);アンクー照舊
- [x] 2.3 必殺可以先問控制者次數(オニ);自己氣絕時不攻擊、沒有人得點
- [x] 2.4 `use_magic` 的 `equip`:魔裝給的橫置效果(マジックの御香)
- [x] 2.5 `Sacrifice`、`GainMana`、`CounterBonus`、`FaintTarget(score=False)`、`ANY_MACCA`
- [x] 2.6 攻擊方在回應中變成橫置或沉睡:不攻擊、照樣反擊(`attack_stopped`)
- [x] 2.7 登記 42 張的效果;`is_implemented` 對 205 張都是 true

## 3. API 與畫面

- [x] 3.1 快照的 `pool`;NPC 試跑的複本帶著魔力池
- [x] 3.2 畫面:魔力池、魔裝效果的選單與記錄、オニ的次數提示、新事件的記錄文字

## 4. 測試與文件

- [x] 4.1 `tests/test_fc_cards.py`:每張非香草的 FC 卡與新機制的各分支(85 個)
- [x] 4.2 `pytest`:531 通過;慢測 6 通過(隨機對打含 FC 全部卡)
- [x] 4.3 瀏覽器實測:魔力池、御香、オニ、セイレーン(NPC 回答)
- [x] 4.4 `docs/pending-decisions.md`、`todo.md`
- [x] 4.5 歸檔時同步規格,更新 card-data、card-effects、game-engine、battle-api、battle-ui 的 design.md、capability map(design 已更新;規格由 `openspec archive` 同步)

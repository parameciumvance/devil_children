## 1. NPC

- [x] 1.1 `npc/simulate.py`:`clone`(洗牌堆、換亂數)與 `apply`
- [x] 1.2 `npc/evaluate.py`:盤面評估
- [x] 1.3 `npc/__init__.py`:`choose_command`(投影、收尾、對手的回應、擲骰取平均、複本中的選擇)
- [x] 1.4 引擎:合體素材的 `combos`

## 2. API

- [x] 2.1 `rooms.py`:`npc` 模式、`Room.npc`、只發真人的 token、觀看者是真人
- [x] 2.2 `app.py`:`_drive_npc`(建房後與每個指令後);快照附 `mode` / `npc`

## 3. 測試

- [x] 3.1 `tests/test_npc.py`:回傳合法指令且不改動對局、不受隱藏資訊影響、明顯的戰術(直接攻擊、致勝的攻擊、叫仲魔擋、不送死、用必殺、翻ガードカプセル救仲魔、回答被迫捨牌)、163 張混用的 NPC 互打、對隨機對手的勝率(`slow`)
- [x] 3.2 `tests/test_api.py`:NPC 房的 token / 視角 / 金手指被拒、NPC 在同一個回應走完回合、NPC 先攻、整局打完

## 4. 前端

- [x] 4.1 首頁的模式選擇與標籤;NPC 房顯示「NPC」、隱藏金手指
- [x] 4.2 Playwright:以自訂牌組開 NPC 房、NPC 的手牌是卡背、結束回合後記錄有 NPC 的行動、整局打完並顯示結果、無 JS 錯誤

## 5. Reconciliation

- [x] 5.1 新增 `npc-opponent` 的 spec / design;更新 `battle-api`、`battle-ui`、`game-engine` 的 spec / design 與 capability map;`docs/pending-decisions.md` L 節;歸檔

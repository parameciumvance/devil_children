## 1. 卡片資料

- [x] 1.1 由卡圖轉錄 19 張(放大逐張看),讀不準的寫 `review_notes`;卡名與種族和 megatenwiki 卡表比對;資料測試
- [x] 1.2 `names_zh.json`(SD 代理版已有,SC 翻譯)、`names_en.json`(megatenwiki)、效果文規則;重跑四個產生工具
- [x] 1.3 卡圖同步

## 2. 引擎(先寫失敗測試)

- [x] 2.1 新舊付費算法的比對測試;`payment.py` 改用每張魔源的產出;紅水晶、蒼水晶、天然石
- [x] 2.2 魔力池的白、`draw_mana`、金のリンゴパイ的 `extra_sources`
- [x] 2.3 升階(含封魔回應、調和、魔裝、ネクロマ、交涉來的仲魔)
- [x] 2.4 登場抽牌 3 隻、回合開始多抽 2 隻
- [x] 2.5 離場的詢問與回合結束的框架;ガネーシャ(氣絕、合體、全體傷害、回合結束、スモークボム)
- [x] 2.6 看牌堆、重排、翻牌堆 6 張;`order` 的選擇
- [x] 2.7 ルシファーフロスト改成可以追加張數

## 3. API、NPC 與介面

- [x] 3.1 事件過濾、逾時代打、快照欄位
- [x] 3.2 NPC 的重排與捨留、升階與天然石;自我對戰打完整局並量測時間
- [x] 3.3 介面:升階、取出天然石的魔力、重排牌堆、看牌堆的結果、行動記錄與動畫;四種語言;規則頁
- [x] 3.4 瀏覽器檢查(四種語言,含窄畫面);全部測試通過

## 4. 核對

- [x] 4.1 使用者以 `tools/card_review_server.py` 核對 19 張

## 5. Reconciliation

- [x] 5.1 歸檔後更新受影響 capability 的 design.md(含行為決定與理由)與 `docs/pending-decisions.md`
- [x] 5.2 `openspec/capability-map.md`;`openspec validate --all --strict` 通過

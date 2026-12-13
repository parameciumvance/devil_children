## ADDED Requirements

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

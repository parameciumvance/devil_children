## Why

兩副預組各有 6 張降魔,在本機對戰中目前只能看不能用(`effect.unsupported`)。這些降魔只有「屬性傷害」與「取下傷害標示」兩種效果,是建立效果系統最小、最好驗證的第一批。

## What Changes

- 新增效果登記表:以卡號登記效果,效果寫成資料節點(不用 lambda),之後加入停點與續體時可直接沿用。
- 新增 `cast_spell` 指令:自己的回合進行中,支付費用、指定目標使用手牌的降魔,用完進墓地。
- 實作 5 張降魔:アギ(FD-135)、アギラオ(FD-116)、ブフ(FD-129)、ブフーラ(FD-134)、ディア(FD-136)。
- 結界擴充到降魔的屬性傷害:同屬性的傷害被無效。
- 降魔造成的氣絕沿用既有規則:得點給使用者,讓自己的仲魔氣絕時無人得分。
- 對戰畫面:點選手牌的降魔可以選擇目標使用,行動記錄顯示降魔的使用、傷害、回復與無效。
- 不包含:結算中途詢問玩家(pending)、戰鬥中的必殺 / 封魔時機、封魔發動、仲魔的魔法與必殺、交涉、合體,以及預組以外的降魔。

## Capabilities

### New Capabilities

- `card-effects`:逐卡效果的行為(本批 5 張降魔)。

### Modified Capabilities

- `game-engine`:新增降魔的使用;結界涵蓋降魔的屬性傷害;「尚未支援的卡」不再包含已實作的降魔。
- `battle-ui`:降魔的操作與行動記錄。
- `battle-api`:`/api/cards` 加上 `implemented` 欄位。

## Impact

- 引擎:新增 `src/devil/engine/effects/`(節點與登記表),`engine.py` 加入 `_cast_spell` 與 `legal_commands` 的降魔目標列舉。
- API:快照格式不變(`legal` 會出現 `cast_spell`);事件新增 `spell_cast`、`damage_removed`、`damage_nullified`,`damage_dealt` 新增 `attribute`。
- 前端:`app.js` 的動作標籤與事件說明。

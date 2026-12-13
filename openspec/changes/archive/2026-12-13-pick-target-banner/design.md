## Context

- 選對象的狀態是 `picking = {label, cmds, step}`;`pickingKey()` 是這一步要比對的欄位(`target` / `target_player` / `attack_target`),`markTargets()` 把候選加 `.targetable`(紫色外框)。
- 提示文字由 `pickHint()` 產生,放在頂列的 `#hint`(窄畫面時是頂列下的一整行);降魔的 `label` 是「使用」,看不出是哪張卡。
- 等待中的選擇(`S.pending`)也用 `picking`:`retarget`、`seal` 翻開後的對象、`demon`;這時不能取消(點其他地方不會結束,`pickValue` 在 `S.pending` 時不 `endPicking`)。

動機見 proposal.md。

## Goals / Non-Goals

**Goals:** 一眼看出要點什麼、點哪裡;不改流程;手機與寬畫面都看得到。

**Non-Goals:** 改成先選對象再選動作;攻擊備戰區、ネクロマ等其他選擇的介面。

## Decisions

### D1. 提示條固定在頂列下方、水平置中

`#pick-banner`(`position: fixed`,頂列下方,置中,`z-index` 在盤面之上、選單之下)。不放進盤面的排版流:放進去會讓盤面往下移、重新縮放。固定在頂列下方,手機捲動時也看得到;這個位置通常蓋住對手的手牌列,手牌不會是對象。

- 曾考慮的替代方案:疊在場地墊中央(交戰區之間)。不採用:交戰區的仲魔常常就是對象,會被蓋住。
- 風險:手機上捲到對手的墊在畫面頂端時,提示條可能蓋住對手的卡。提示條本身不接收點擊(只有按鈕可點),點擊穿透到下面的卡;另外半透明背景讓下面的發光看得到。

### D2. 提示的內容

- 來源:`cast_spell` 用卡名(`nameOf(card)`);`use_magic` 用魔法名(或魔裝名);等待中的選擇沿用現有的 `label`(例:「翻開封魔 X」),前面加 `{player}`。
- 種類:看這一步所有候選的值:`target_player` → 魔力戰士;`attack_target` → 攻擊對象;`target` 依 uid 判斷是場上的仲魔、魔力場的魔源或仲魔身上的魔裝;好幾種混在一起時是「一個對象」。
- 新字串:`ui.pick.banner`(`{source}:選擇{what}`)、`ui.pick.banner_wait`(`{player}・{source}:選擇{what}`)、`ui.pick.one.demon` / `source` / `equip` / `player` / `attack` / `any`、`ui.pick.cancel_hint`;舊的 `ui.pick.hint`、`ui.pick.hint_demon`、`ui.pick.what_*` 不再使用時刪除。

### D3. 凸顯對象

- `.targetable` 加呼吸動畫(外框亮度與陰影循環,約 1.2 秒);系統設定「減少動態效果」(`prefers-reduced-motion`)時不加動畫,只留發光(與教學的發光相同)。
- 選對象時 `#board` 加 `.picking`,不是對象的卡片 `opacity` 降到約 0.45;是對象的仲魔裡的卡、對象本身不變暗。得點區是對象時(選魔力戰士)不變暗卡片以外的東西。

## Risks / Trade-offs

- [提示條蓋住盤面的一部分] → 見 D1,點擊穿透、半透明。
- [變暗讓盤面資訊不好看] → 只在選對象的短暫期間;取消就恢復。

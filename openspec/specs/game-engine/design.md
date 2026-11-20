# game-engine Design

## 架構

純 Python、無 I/O 的規則引擎(`src/devil/engine/`),介面沿用 gash_card_battle:

- `new_game(decks, seed, db, first_player=None)`:驗證牌組、指派 uid、洗牌、發 7 張、決定先攻並開始第一回合。開局事件放在 `game.log`。
- `submit(game, cmd) -> events`:執行一個指令並回傳事件清單。非法指令拋出 `IllegalCommand(code)`,狀態與亂數產生器還原成送出前(先深複製快照)。
- `awaited_player(game)`:目前該誰下指令;`legal_commands(game)`:列出目前合法的指令(自我對戰、NPC 與介面提示用)。
- 模組:`state.py`(狀態與數值計算)、`payment.py`(付費檢查與自動挑選)、`engine.py`(回合流程與行動)、`effects/`(卡片效果的登記表與節點,見 card-effects design)、`errors.py`。

### 狀態模型

- 每張實體卡有唯一的 `uid`(`Game.cards: uid → CardInst(uid, card_id, owner)`),各區域只放 uid。手牌、牌堆、墓地、上 / 下魔力場都是 uid 清單;牌堆的 `[0]` 是最上面。
- 場上的仲魔是 `Demon(uid, stack, damage, status, equips)`:`uid` 用最底下那張卡的 uid,`stack` 是調和疊上的卡,`status` 為 `ready` / `tapped` / `asleep`。交戰區 `battle: Demon | None`,備戰區 `bench: list[Demon]`(最多 2)。
- 卡的所有者記在 `CardInst.owner`,與目前在誰的場上無關(交涉之後會用到);離場一律回所有者的墓地。
- 牌組、手牌與蓋著的封魔是私有資訊;視角化留給 battle-api,引擎狀態本身是全知的。

### 指令

| type | 欄位 | 說明 |
|---|---|---|
| `place_source` | `card` | 放置魔源 |
| `summon` | `card`, `zone`(`battle` / `bench`), `payment?` | 召喚 |
| `harmonize` | `card`, `target`, `payment?` | 調和 |
| `equip` | `card`, `target`, `payment?` | 魔裝 |
| `set_seal` | `card`, `sacrifice` | 放置封魔;`sacrifice` 是上或下魔力場的魔源 |
| `swap` | `target` | 交戰區與指定的備戰區仲魔交換;交戰區空著時把它移上去;指定交戰區仲魔且備戰區有空位時移到備戰區 |
| `attack` | `target?` | 攻擊;只有攻擊備戰區時要指定,對手場上沒有仲魔時不可帶(`attack.target`) |
| `end_turn` | | 不攻擊,結束回合 |
| `cast_spell` | `card`, `target?`, `target_player?`, `attack_target?`, `payment?` | 使用降魔;目標欄位依效果的目標範圍(見 card-effects design),`attack_target` 只用於發動攻擊的降魔 |
| `use_magic` | `demon`, `target?`, `target_player?`, `payment?` | 使用仲魔的魔法;只能對自己的魔法可省略 `target` |
| `fusion` / `negotiate` | | 一律拒絕:`effect.unsupported` |

`card` / `target` / `payment` / `sacrifice` 都是 uid。

### 付費

- 寶石先付自己顏色的費用,剩下的付白;金幣只能付白,一張最多 3 點。
- 指定 `payment` 時要「剛好足夠」:付得起,且拿掉任一張就付不起(`payment.insufficient` / `payment.excess`)。這讓「多的作廢」只發生在金幣面額大於剩下白色費用時,而不是玩家點錯。
- 省略 `payment` 時自動挑選:先用對應顏色的寶石,白色費用依序用剩下的寶石(留下較多的顏色優先用)、最後才用金幣,金幣只用到需要的張數。

### 回合流程

- 回合開始全自動(說明書四步驟 + 抽牌),沒有需要玩家輸入的時機;牌堆抽完時該玩家敗北。之後進入回合進行(`main`),攻擊後戰鬥立即結算,接著回合結束並自動開始對手的回合。
- 先攻首回合:不抽牌;進入回合進行時手牌沒有魔源就自動結束回合;有魔源時,在放置魔源之前,除 `place_source` 以外的指令一律 `first_turn.source_first`(包含 `end_turn`)。
- 指令檢查順序:`game.over` → `command.player` → `turn.not_yours` → 未知 / 未支援指令 → `first_turn.source_first` → 各行動自己的檢查。

### 降魔

- `cast_spell` 的檢查全在付費之前:卡在手牌(`card.not_in_hand`)→ 是降魔(`card.wrong_type`)→ 已登記(`effect.unsupported`)→ 目標在範圍內(`target.invalid`)→ 各效果節點的 `check`。所以付不起且目標不合法時回 `target.invalid`。
- 結算順序:付費 → 從手牌移除 → `spell_cast {player, card, target}` → 依序執行效果節點 → 降魔送進所有者的墓地。使用降魔不結束回合。
- 結算順序的例外:效果會發動攻擊的降魔(ローアタック、カオスブレイク)在執行節點之前就進墓地,戰鬥後發 `battle_ended` 並結束回合(戰鬥中達到 20 分則遊戲結束)。
- `legal_commands` 對每張已登記、自動付費付得起的降魔,列出每個通過檢查的選擇(目標欄位的組合,含 `attack_target`)各一個 `cast_spell`;沒有目標的降魔列一個不帶目標欄位的指令。

### 魔法

- `use_magic` 的檢查全在付費之前:`demon` 是自己場上的仲魔(`target.invalid`)→ 有魔法(`magic.none`)→ 已登記(`effect.unsupported`)→ 直立(`magic.not_ready`)→ 目標合乎範圍(`target.invalid`)→ 目標沒有同屬性結界時,各節點的 `check`。交戰區與備戰區的仲魔都能用。
- 結算順序:付費(`ability.cost`)→ `magic_used {player, demon, magic, target}` → 仲魔橫置(`demon_status`,`by` = 自己)→ 目標有【結界(仲魔屬性)】時發 `magic_nullified {demon, by, barrier}` 且不執行節點,否則依序執行節點。先發 `magic_used` 再橫置,讓動畫先演出使用者發光。使用魔法不結束回合。
- `legal_commands`:自己每隻直立、魔法已登記、自動付費付得起的仲魔,依目標範圍列出(ANY_DEMON 每個通過檢查的目標一個,目標有同屬性結界時照列;SELF 一個;NONE 一個)。

### 戰鬥

- 攻擊對象由 `_choose_defender` 決定(對手交戰區優先;空著時要指定備戰區仲魔;都沒有時直接攻擊),結算由 `_battle` 處理(宣告、傷害、氣絕 / 反擊),不含回合結束。一般攻擊在 `_battle` 後發 `battle_ended` 並結束回合;以效果發動的攻擊(card-effects 的 `Attack` 節點)共用這兩個函式。

### 數值與氣絕

- 攻擊力、HP、得點 = 疊放的每張卡相加 + 魔裝加減值;攻擊力最低 0。
- 累積傷害 ≥ HP 時氣絕:疊放的卡與魔裝回各自所有者的墓地,得點給造成氣絕的玩家(戰鬥中是攻擊 / 反擊的一方,魔裝是裝備的玩家,效果是使用者;讓自己的仲魔氣絕時沒有人得分)。得點 ≥ 20 立即勝利。
- 傷害事件 `damage_dealt` 帶 `attribute`:戰鬥是攻擊仲魔的屬性,效果是效果文寫的屬性。【結界X】使 X 屬性的攻擊、反擊、效果傷害與 X 屬性仲魔的魔法都無效(戰鬥發 `attack_nullified`,效果傷害發 `damage_nullified`,魔法發 `magic_nullified`)。

### 尚未支援

尚未登記效果的降魔與魔法,以及必殺、封魔發動、合體、交涉的指令一律回 `effect.unsupported`。戰鬥目前一次結算完;加入效果系統時要拆成「宣告攻擊 → 必殺 / 封魔時機 → 結算」並以 `GameState.pending` 詢問玩家。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 對手交戰區沒有仲魔但備戰區有時,攻擊方選一隻備戰區仲魔攻擊,打倒得點、沒打倒受反擊 | Project Decision(使用者 2026-11-16) | 說明書流程圖畫了「交戰區沒有 → 備戰區有 → 給予傷害、受到反擊」,但沒畫打倒的分支 |
| 對手交戰區有仲魔時只能攻擊交戰區 | Project Decision(使用者 2026-11-17) | 流程圖只在交戰區沒有仲魔時才走到備戰區;FD-119 ローアタック「相手ベンチの仲魔1体に攻撃できる」也說明一般情況下不能 |
| 剛召喚的仲魔當回合可以攻擊 | Project Decision(使用者 2026-11-16) | 說明書沒有召喚當回合的限制 |
| 魔源在付費時才移動,一次付費用不完的魔力作廢 | Project Decision(使用者 2026-11-16) | 說明書「同一回合取得的費用用一次就沒了」 |
| 先攻首回合不抽牌,第一個行動必須是放置魔源,沒有魔源就結束回合 | Project Decision(使用者 2026-11-16) | 場地墊「對戰前準備」第 4 條 |
| 攻擊力大於或等於剩餘 HP 時氣絕 | Project Decision(使用者 2026-11-17) | 說明書「累積受到的傷害大於或等於 HP 時氣絕」;場地墊流程圖只寫「多 / 少」 |
| 打倒被攻擊仲魔時不反擊;被攻擊仲魔是橫置或沉睡時不反擊 | Project Decision(使用者 2026-11-17) | 流程圖「多」的分支直接得點、戰鬥結束;特殊狀態「不能攻擊、反擊或使用魔法」 |
| 結界也適用於反擊 | Project Decision(使用者 2026-11-17) | 結界「讓特定屬性的攻擊…無效」,反擊也是攻擊 |
| 攻擊後即進入回合結束,不能再行動 | Project Decision(使用者 2026-11-17) | 回合流程是 回合進行 → 戰鬥 → 回合結束 的固定順序 |
| 沉睡 / 橫置在**控制者**的回合開始時回復 | Project Decision(使用者 2026-11-17) | 回合開始的四步驟是對回合玩家的場面描述 |
| 魔裝可以裝備在對手的仲魔上 | Project Decision(使用者 2026-11-17) | 說明書「裝備在仲魔身上」沒有限定;死神の鎌(-20 / -20)只有裝在對手身上才有意義 |
| 魔裝或效果使仲魔在戰鬥以外氣絕時,由裝備 / 使用的玩家得到得點(讓自己的仲魔氣絕時無人得分) | Project Decision(使用者 2026-11-17) | 說明書沒有提到 |
| 攻擊力最低為 0 | Project Decision(使用者 2026-11-17) | 卡面有攻擊力 0 的仲魔(ネクベト),沒有負的攻擊力 |
| 沒有手牌上限 | Project Decision(使用者 2026-11-17) | 說明書沒有手牌上限 |
| 魔法被結界擋下時:費用照付、仲魔照樣橫置,產生 `magic_nullified`;不跑節點的 `check` | Inferred | 與「對同屬性結界的仲魔使用傷害降魔:照付費用、傷害無效」一致;結界是目標的能力,先於效果判斷 |
| 剛召喚的仲魔當回合可以使用魔法 | Inferred | 沿用「剛召喚的仲魔當回合可以攻擊」 |

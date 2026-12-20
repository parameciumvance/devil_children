# game-engine Design

## 架構

純 Python、無 I/O 的規則引擎(`src/devil/engine/`),介面沿用 gash_card_battle:

- `new_game(decks, seed, db, first_player=None)`:驗證牌組、指派 uid、洗牌、發 7 張、決定先攻並開始第一回合。開局事件放在 `game.log`。
- `submit(game, cmd) -> events`:執行一個指令並回傳事件清單。非法指令拋出 `IllegalCommand(code)`,狀態與亂數產生器還原成送出前(先深複製快照)。
- `awaited_player(game)`:目前該誰下指令(有等待中的選擇時是被問的玩家);`legal_commands(game)`:列出目前合法的指令(自我對戰、NPC 與介面提示用)。
- 模組:`state.py`(狀態與數值計算)、`payment.py`(付費檢查與自動挑選)、`engine.py`(回合流程與行動)、`effects/`(卡片效果的登記表與節點,見 card-effects design)、`errors.py`。

### 狀態模型

- 每張實體卡有唯一的 `uid`(`Game.cards: uid → CardInst(uid, card_id, owner)`),各區域只放 uid。手牌、牌堆、墓地、上 / 下魔力場都是 uid 清單;牌堆的 `[0]` 是最上面。
- 場上的仲魔是 `Demon(uid, stack, damage, status, equips, mods, temp)`(`mods`:回合內 / 戰鬥中的加減值與狀態 `guard`、`first_strike`;`temp`:デビライザー叫出、回合結束時送墓地):`uid` 用最底下那張卡的 uid(不隨調和改變),`stack` 是調和疊上的卡(`stack[-1]` 是最上面);屬性、召喚費用、特殊能力以 `Game.face(d)`(最上面那張的卡片定義)為準,攻擊力、HP、得點是各張合計,`status` 為 `ready` / `tapped` / `asleep`。交戰區 `battle: Demon | None`,備戰區 `bench: list[Demon]`(最多 2)。
- 卡的所有者記在 `CardInst.owner`,與目前在誰的場上無關(交涉之後會用到);離場一律回所有者的墓地。
- 牌組、手牌與蓋著的封魔是私有資訊;視角化留給 battle-api,引擎狀態本身是全知的。

### 指令

| type | 欄位 | 說明 |
|---|---|---|
| `place_source` | `card` | 放置魔源 |
| `summon` | `card`, `zone`(`battle` / `bench`), `payment?` | 召喚 |
| `harmonize` | `card`, `target`, `payment?` | 調和 |
| `equip` | `card`, `target`, `zone?`, `payment?` | 魔裝;ネクロマ的 `target` 是自己墓地中的仲魔卡,並以 `zone` 指定出場的區域 |
| `set_seal` | `card`, `sacrifice` | 放置封魔;`sacrifice` 是上或下魔力場的魔源 |
| `swap` | `target` | 交戰區與指定的備戰區仲魔交換;交戰區空著時把它移上去;指定交戰區仲魔且備戰區有空位時移到備戰區 |
| `attack` | `target?` | 攻擊;只有攻擊備戰區時要指定,對手場上沒有仲魔時不可帶(`attack.target`) |
| `end_turn` | | 不攻擊,結束回合 |
| `cast_spell` | `card`, `target?`, `target_player?`, `attack_target?`, `payment?` | 使用降魔;目標欄位依效果的目標範圍(見 card-effects design),`attack_target` 只用於發動攻擊的降魔 |
| `use_magic` | `demon`, `equip?`, `target?`, `target_player?`, `payment?` | 使用仲魔的魔法;只能對自己的魔法可省略 `target`。帶 `equip`(仲魔身上的魔裝 uid)時改用那張魔裝給的橫置效果 |
| `choose` | 依 pending 的種類:`cards` / `order` / `count` / `target` / `zone` / `use`(+ 目標欄位) | 回答等待中的選擇;由被問的玩家送出 |
| `rank_up` | `card`, `target` | 階級提升:以手牌的卡取代自己場上指定卡名的仲魔 |
| `draw_mana` | `source` | 先把付完會回手牌的魔源(天然石)收回手牌,魔力池加白 2 |

`card` / `target` / `payment` / `sacrifice` 都是 uid。

### 付費

- 寶石先付自己顏色的費用,剩下的付白;金幣只能付白,一張最多 3 點。
- 每張魔源的產出登記在 `payment.SOURCES`:(紅、藍、白)→(種類、付完的去處);去處是下魔力場、墓地或手牌(change `maohfuin-batch-b`,取代原本寫死的紅、藍、金幣)。有色費用只能由該色付,其餘的有色與白一起付白。下面以寶石與金幣說明的規則,對只有舊魔源的付費結果不變(`tests/test_payment_kinds.py` 保留舊算法逐一比對);有新魔源時自動挑選依序求:送進墓地最少、回手牌最少、寶石最少、浪費最少。
- 指定 `payment` 時要「剛好足夠」:付得起,且拿掉任一張就付不起(`payment.insufficient` / `payment.excess`)。這讓「多的作廢」只發生在金幣面額大於剩下白色費用時,而不是玩家點錯。
- 省略 `payment` 時自動挑選:先用對應顏色的寶石付紅、藍;剩下的寶石夠付白就只用寶石(留下較多的顏色優先用,同樣多時用紅),不用金幣;不夠時金幣用最少張數,寶石只補金幣付不完的部分。結果一定通過指定 `payment` 時的檢查(change `fix-auto-payment`,2026-12-13;之前用到金幣時會多付寶石,窮舉 5163 種付得起的組合中有 1388 種)。寶石夠付時改用金幣、把寶石留下是合法的,但自動挑選不會這樣做,由玩家在選單換支付方式。
- `payment_options(game, player, cost)` 列出所有合法付法(change `choose-payment`):紅、藍色費用一定用對應顏色的寶石;金幣張數從最少到 `ceil(白 / 3)`,每個張數的付白寶石剛好補到 `白 − 3 × 金幣`,紅藍的分配全部列出。每種取上魔力場順序的前幾張;自動挑選的結果排第一,其餘依金幣少到多、紅寶石多到少。窮舉測試確認與「以 `payment` 指定會被接受的種類組合」完全一致。
- 付費的金幣讓降魔可用(キャッシュバンク):`_cast_payment` 依支付方式的順序找第一種讓效果可用的;不是自動挑選那一種時,`legal_commands` 的指令帶 `payment`。
- 魔力池(`PlayerState.pool = {red, blue, white}`,魔法與 `draw_mana` 得到的魔力;白只能付白):付費時先抵(`after_pool`:紅抵紅、藍抵藍,剩下的抵白),抵完還有費用才用魔源;魔力池夠付時不能再指定魔源(`payment.excess`)。付了不是 0 的費用之後整個清空(`clear_pool`,發 `mana_pool_cleared {player, red, blue, reason: cost}`),費用是 0 的行動(合體、沒有費用的魔法)不清。放置封魔不能用魔力池付,放了之後清空;回合結束時雙方都清空(`reason: turn_end`)。`pay(game, batch, player, cost, payment)` 是唯一的付費入口。

### 回合流程

- 回合開始除了回合開始時的效果要問的選擇(目前只有セイレーン)以外全自動(說明書四步驟 + 抽牌);牌堆抽完時該玩家敗北。之後進入回合進行(`main`),攻擊後戰鬥立即結算,接著回合結束並自動開始對手的回合。
- 先攻首回合:不抽牌;進入回合進行時手牌沒有魔源就自動結束回合;有魔源時,在放置魔源之前,除 `place_source` 以外的指令一律 `first_turn.source_first`(包含 `end_turn`)。
- 指令檢查順序:`game.over` → `command.player` → 有 pending 時(`turn.not_yours` → `pending.required` → 回答的驗證 `choice.invalid`)/ 沒有 pending 時(`turn.not_yours` → `pending.none` → 未知指令 `command.unknown` → `first_turn.source_first` → 各行動自己的檢查)。
- 回合開始的順序:魔源回上魔力場 → 橫置轉正位(帶パララマ的不轉)→ 沉睡轉橫置 → 回合玩家場上仲魔的「回合開始時」效果(`TURN_START`:アンクー、セイレーン)→ 抽牌。有這類仲魔時 `_start_turn` 推上 `turn_start` 框架(`todo` 是還沒處理的仲魔),逐隻處理、可以停在 pending,全部處理完才 `_begin_main`(抽牌、`TURN_DRAW` 的多抽與先攻首回合的判斷);這裡不開封魔的回應時機。
- 回合結束(`_end_turn`):`turn_ended` → 清除 `lands` 與所有仲魔的 `mods`(有清到東西時 `effects_expired`)、清空雙方的魔力池 → `temp` 的仲魔送墓地(`demon_trashed`,`reason: temp`)、傷害 ≥ HP 的仲魔氣絕(不給得點)→ 開始對手的回合。
- 對手的回合由 `next_turn` 框架開始:離場的詢問(下一條)處理完才換人。
- 離場時的詢問(`SALVAGE`,ガネーシャ):`_leave` 先照常送墓(得點照算)並排進 `GameState.departed`,`_run` 在沒有等待中的選擇時先處理它,所以全體傷害等會先把整個效果做完再問。對局已分勝負、或戰鬥中有人得點已達 20(勝負先不判)時不問;スモークボム回溯時連同盤面還原。
- 階級提升(`_rank_up`):沿用出牌的框架與 `summon` 回應時機。不付費;升階前的仲魔整疊與魔裝送墓(`TrashPlayed` 也處理被擋下的情形),新的仲魔直立出場並抽 1 張。能升階的卡與要的卡名登記在 `RANK_UP`,完全相符比對。
- 多放的魔源:`GameState.extra_sources` 記這回合還能多放幾張マグネタイト或魔石,放這類魔源時先用它,一般的 1 張留給其他魔源;回合結束歸零。

### 降魔

- `cast_spell` 的檢查全在付費之前:卡在手牌(`card.not_in_hand`)→ 是降魔(`card.wrong_type`)→ 已登記(`effect.unsupported`)→ 目標在範圍內(`target.invalid`)→ 各效果節點的 `check`。所以付不起且目標不合法時回 `target.invalid`。
- 結算順序:付費 → 從手牌移除 → `spell_cast {player, card, target}` → 封魔的回應時機(`spell`)→ 再 `check` 一次(不能作用或被マカフージ無效時不結算)→ 依序執行效果節點(可能停在 pending)→ 降魔送進所有者的墓地。使用降魔不結束回合。
- 結算順序的例外:效果會發動攻擊的降魔(ローアタック、カオスブレイク)在執行節點之前就進墓地,戰鬥後發 `battle_ended`、開戰鬥後的回應時機,然後判定得點的勝負並結束回合。
- `legal_commands` 對每張已登記、自動付費付得起的降魔,列出每個通過檢查的選擇(目標欄位的組合,含 `attack_target`)各一個 `cast_spell`;沒有目標的降魔列一個不帶目標欄位的指令。

### 魔法

- `use_magic` 的檢查全在付費之前:`demon` 是自己場上的仲魔(`target.invalid`)→ 有魔法(`magic.none`)→ 已登記(`effect.unsupported`)→ 直立(`magic.not_ready`)→ 目標合乎範圍(`target.invalid`)→ 目標沒有同屬性結界時,各節點的 `check`。交戰區與備戰區的仲魔都能用。
- 結算順序:付費(`ability.cost`)→ `magic_used {player, demon, magic, target}` → 仲魔橫置(`demon_status`,`by` = 自己)→ 封魔的回應時機(`magic`)→ 使用魔法的仲魔已離場時 `effect_fizzled`;目標有【結界(仲魔屬性)】時發 `magic_nullified {demon, by, barrier}` 且不執行節點;否則再 `check` 一次(`_retarget`:對象已離場時讓使用者改選或放棄)後依序執行節點。先發 `magic_used` 再橫置,讓動畫先演出使用者發光。使用魔法不結束回合。
- 魔裝給的橫置效果(`equip`):魔裝要在那隻仲魔身上且登記在 `EQUIP_MAGIC`(否則 `magic.none`),仲魔要直立;沒有費用;`magic_used` 帶 `equip`;框架記 `table: "equip_magic"` 與 `equip`,其餘流程與魔法相同(回應時機 `magic`)。`ctx.source` 是魔裝的 uid、`ctx.attribute` 是 None(結界只看效果節點寫的屬性);魔裝在回應中離開仲魔時 `effect_fizzled`。用了之後仲魔橫置,所以和仲魔自己的魔法只能擇一。
- `legal_commands`:自己每隻直立、魔法已登記、自動付費付得起的仲魔,依目標範圍列出(ANY_DEMON 每個通過檢查的目標一個,目標有同屬性結界時照列;SELF 一個;NONE 一個);直立的仲魔身上每張登記在 `EQUIP_MAGIC` 的魔裝另列帶 `equip` 的指令。

### 戰鬥

- 攻擊對象由 `_choose_defender` 決定(對手交戰區優先;空著時要指定備戰區仲魔;都沒有時直接攻擊)。`push_battle` 把 `battle` 框架推上堆疊,一般攻擊在它底下先放 `attack_end`(發 `battle_ended` 並結束回合);以效果發動的攻擊(card-effects 的 `Attack` 節點)也呼叫 `push_battle`,由降魔 / 魔法的框架在結算完後推 `attack_end`。
- `battle` 框架的階段(`stage`,change `maohfuin-batch-c` 改成可以中途停下的步驟):
    - `0` 宣告(`attack_declared`),開回應時機(`attack`,只問被攻擊方)。
    - `open` 決定順序:攻擊仲魔不是直立時發 `attack_stopped {player, demon, status}`,沒有必殺、傷害與直接攻擊的得點,被攻擊仲魔是正位時照樣進反擊;`_strikes_first` 成立時進 `first`,否則進 `attack`。
    - `first` 先制反擊:`counterattack` 帶 `first: true`,反擊方的必殺與傷害。攻擊仲魔氣絕時戰鬥結束,攻擊方的必殺不生效也不詢問;否則記 `countered`、開回應時機(`counter`)後進 `attack`。這次回應使攻擊仲魔不能攻擊時發 `attack_stopped` 並結束,不再反擊。
    - `attack` 攻擊方的必殺(條件成立時自動生效;有 `prompt` 的先問控制者,答 0 不使用;必殺讓攻擊仲魔離場時戰鬥結束)與傷害;被攻擊仲魔氣絕、不是正位、必殺禁止反擊或已經先制反擊過(`countered`)時結束,否則開回應時機(`counter`)。
    - `counter` 雙方還在且被攻擊仲魔仍是正位時發 `counterattack`、反擊方的必殺、反擊。
    - 盤面第一次會因戰鬥改變之前存 `state.battle_snapshot` 並設 `defer_win`(`begun`)。結束時清掉雙方 `until: battle` 的加減值。
- 先制反擊的條件(`_strikes_first`):被攻擊的仲魔是正位、攻擊方的必殺不是 `no_counter`、被攻擊的仲魔有 `first_strike` 的必殺或 `mods` 裡有 クイックバスター 給的 `first_strike`。
- `attack_end` 框架:發 `battle_ended` → 開回應時機(`end_turn`,`info.after_battle`)→ 清掉 `defer_win`、判定得點的勝負(`_check_win`,回合玩家優先)→ 結束回合。
- スモークボム:攻擊宣告後翻開只設框架的 `smoke`;反擊前或戰鬥後翻開時 `_undo_battle` 把 `state.players` 換回 `battle_snapshot`,再把這張封魔放回墓地。快照在回合開始時清掉。
- 回應之後攻擊仲魔或原本的攻擊對象不在場上:`battle_cancelled`,沒有傷害與得點;スモークボム(`smoke`)同樣直接結束。デビライザー把框架的 `defender` 改成叫出的仲魔。
- 帶ジバブー的仲魔不能宣告攻擊(`attack.forbidden`)。

### 數值與氣絕

- 攻擊力、HP、得點 = 疊放的每張卡相加 + 魔裝加減值 + `Demon.mods` 的加減(`until: turn` / `battle`)+ ランド(同屬性每張 +20);攻擊力不會是負的:魔裝、`mods` 依先後逐一加減,每一步最低 0(`Game.attack_of`),最後加ランド。結界是集合(`barriers_of`:仲魔自己的加上 `EQUIP_BARRIERS` 登記的魔裝,扣掉 `lands` 裡的屬性),一隻仲魔可以同時有多個。
- 死者の天秤(`SWAP_EQUIPS`):`_worn_stats` 先算疊放的卡與全部魔裝,裝著奇數張就把攻擊力與 HP 互換,之後才加 `mods` 與ランド。
- 傷害能不能造成一律問 `Game.damage_block(demon, attribute, seal)`:依序是同屬性的結界(`barrier`)、ホーリーバリア(`reason: guard`)、不受封魔傷害的仲魔遇到封魔的傷害(`reason: seal_proof`)。只用在寫著「ダメージ」的效果;送墓、沉睡、沒寫「ダメージ」的氣絕不問。
- 累積傷害 ≥ HP 時氣絕:疊放的卡與魔裝回各自所有者的墓地,得點給造成氣絕的玩家(戰鬥中是攻擊 / 反擊的一方,魔裝是裝備的玩家,效果是使用者;讓自己的仲魔氣絕時沒有人得分)。得點 ≥ 20 勝利(戰鬥中的得點等戰鬥後的回應時機結束才判定)。
- 傷害事件 `damage_dealt` 帶 `attribute`:戰鬥是攻擊仲魔的屬性,效果是效果文寫的屬性。【結界X】使 X 屬性的攻擊、反擊、效果傷害與 X 屬性仲魔的魔法都無效(戰鬥發 `attack_nullified`,效果傷害發 `damage_nullified`,魔法發 `magic_nullified`)。

### 結算堆疊與中途的選擇

```
submit --> 行動的檢查與付費 --> 把框架推上 state.stack
       --> _run: 反覆處理最上面的框架,直到 堆疊清空 / 對局結束 / state.pending 被設定
choose --> 驗證回答 --> 寫進最上面框架的 ctx[key] 或 answer --> _run
```

- 框架是 dict(可深複製,非法指令照樣整個還原):`spell` / `magic` / `seal`(效果,帶 `table`、`card_id`、`index`、`ctx`)、`window`(封魔的回應時機:`trigger`、`info`、`queue`)、`battle`、`attack_end`、`end_turn`、`play`(從手牌打出的仲魔或魔裝:`action`、`uid`、`zone` / `target`、`trashed`,先開回應時機、回應結束才出場)、`mulligan`(起手重抽:`queue`)、`turn_start`(回合開始時的效果:`player`、`todo`、`ctx`)。
- `pending = {kind, player, ...}`;`kind` 與回答的欄位見 spec「中途的選擇」。效果節點問的問題帶 `key`,答案寫進 `ctx[key]` 後重跑同一步;框架自己問的(封魔)寫進框架的 `answer`。
- `cards` 的 pending 可以帶 `combos`(可選的組合清單,目前只有合體的素材):`choose` 只接受其中之一,`legal_commands` 也只列這些。
- `legal_commands` 在等待選擇時只列 `choose`;`cards` 的組合以 `CHOICE_ENUM_LIMIT = 60` 為上限(完整選法看 pending 的 `candidates` / `min` / `max`)。
- 封魔的回應時機:每個行動在宣告之後、結算之前呼叫 `_window(trigger, info)`;只問非回合玩家。`trigger` 是 `source` / `summon`(含調和)/ `equip` / `spell` / `magic` / `set_seal` / `end_turn` / `attack` / `counter` / `dice`(擲骰之後,見「骰子」)。登記為 `no_response` 的降魔(デビゲノム)不開回應時機。`_seal_selections` 找出該玩家蓋著的封魔在這個時機的合法用法。`GameState.seal_ask_always`(`new_game` 的參數,預設關;線上房開)關閉時,沒有合法用法就不問(蓋著的不是封魔時也不問);開啟時只要封魔區有蓋著的卡就問,沒有合法用法時 `selections` 是空清單,`_choose` 以「回答在 `selections` 內」驗證,所以只接受 `use: false`。`npc/simulate.clone` 照抄這個設定。沒有「本回合不再詢問」(2026-12-09 移除)。
- 翻開封魔:封魔進墓地、發 `seal_flipped`、推上 `seal` 框架;它結算完後 `window` 繼續問佇列中的下一位。
- 效果結算中拋出的 `IllegalCommand`(對象在回應中離場等)在 `_run_steps` 轉成 `effect_fizzled` 並結束該效果;只有 `choice.invalid` 會往外拋(拒絕那個回答)。
- 先擲骰的效果(`Effect.late_target`):使用時不帶目標欄位,`_check_effect` 不檢查目標欄位,由擲骰的節點確認「至少有一個可以選的對象」;擲骰成功後節點以 `_late_target` 發出 `demon` / `player` 的選擇(`reason: "effect_target"`)。`ctx["effect"]`(登記表與卡號)讓節點查得到自己的目標範圍。
- 對象消失(`_retarget`):回應之後效果不能作用、且原本指定的對象已經不在目標範圍內時,列出其他通過檢查的選擇,以 `retarget` 詢問;回答寫進框架的 `answer`,框架回到同一個階段重跑。
- キャッシュバンク:`_pay_then_check` 在效果因 `spell.no_effect` 不能用時先付費再檢查一次(付費送進墓地的マッカ可能讓它變得能用),仍然不行就由 `submit` 還原;`legal_commands` 以 `_castable` 做同樣的判斷。
- 骰子:`Game.roll(batch, player, by)`,先用 `state.dice_queue`(測試與金手指),沒有時用對局亂數。
- 擲骰之後的回應(change `maohfuin-batch-c`):`open_dice` 把點數放進 `GameState.dice = {player, by, value}` 並開 `dice` 時機,結束後由擲骰的一方讀點數並清掉。效果節點經由 `_roll`,第一次回傳 `WAIT`,時機結束後重跑同一步;必殺以 `rolls = True` 標記,由戰鬥框架擲骰(`rolling`),點數在 `frame["roll"]`。マモンの要求改寫 `value`,再發一次帶 `reroll: true` 的 `dice_rolled`,之後不再開時機。回合開始的骰子與封魔自己的骰子不開時機。新增會擲骰的節點或必殺時要走這兩條路,不可直接呼叫 `Game.roll`。

### 尚未支援

已收錄的卡效果都已登記。沒有登記效果的降魔與魔法(之後收錄的卡)回 `effect.unsupported`。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 封魔的時機、先回應後出場、對象消失時改選、擲骰之後選對象、スモークボム的回溯、戰鬥得點延後判勝負、起手重抽、攻擊力逐步加減、非封魔的卡可蓋在封魔區:照 2001 年官方 Q&A | Project Decision(使用者 2026-11-24「全部照 2001 年官方」) | 來源與逐項對照見 `docs/pending-decisions.md` M 節;取代先前 I1(b)、I5、I11、I13、C2、E4 的做法。2002–2003 年的新規則(禁卡、直接攻擊的條件、魔力的期限等)不採用 |
| 每個時機都詢問封魔是對局設定(`seal_ask_always`),不是一律開啟 | Project Decision(使用者 2026-12-09:線上對戰每個時機都問,只有線上房開啟;change `seal-auto-pass`) | 虛張聲勢要靠伺服器真的停下來等;NPC 的試跑與本機房不需要多出來的詢問(見 online-room design) |
| 開啟時蓋著的不是封魔也詢問 | Inferred(agent 2026-12-09) | 不問的話對手知道那張不是封魔 |
| 移除「本回合不再詢問」 | Project Decision(使用者 2026-12-09) | 自動 pass 已涵蓋;瞬間跳過會讓對手知道這回合不打算翻 |
| 調和的仲魔:屬性、種族、召喚費用、特殊能力只看最上面那張;攻擊力、HP、得點相加 | Project Decision(使用者 2026-12-09;官方 FAQ 2003 `/d/game/faq/basic.html`,原文見 change `harmonize-top-card` 的 design.md) | 取代原本「以最下面那張為準」(H8)。FD 內同名卡內容相同,現有對局不變 |
| 「特殊能力」是卡面上的各種效果,包含沒有【】標記的(アンクー的回合開始擲骰) | Project Decision(使用者 2026-12-09) | 原文只說「特殊能力」;使用者確認卡面各種效果都算 |
| 場上仲魔的種族目前沒有任何地方讀取;之後用到時以 `Game.face` 讀 | 已知限制 | — |
| 調和的對象在回應中離場:手牌那張可以改成召喚或送墓 | Project Decision(使用者 2026-12-09 確認維持;原為 agent 2026-11-24 的推定) | 官方兩個版本不一致(較早:一起送墓;較晚:可以改成召喚或送墓),採較晚的,它包含較早的結果 |
| 「好きなマスター1人」的擲骰效果也在擲骰之後才選 | Project Decision(使用者 2026-12-09 確認維持;原為 agent 2026-11-24 的推定) | 官方答覆只明講「好きな仲魔」,比照辦理 |
| 效果抽牌抽不到不判負(維持) | Project Decision(使用者 2026-12-09) | 官方只有後面幾彈的卡的裁定可以推論「抽不到就輸」,不是明文(M17) |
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
| 棄權是獨立的函式 `forfeit(game, player, reason="forfeit")`,不經 `submit`;清掉等待中的選擇與結算堆疊,勝因 `forfeit`;房間層因對手沒有回應而結束對局時也走這裡,勝因 `absent`(2026-12-08) | Inferred(agent 2026-11-26) | 說明書沒有棄權;`submit` 只接受等待中玩家的指令,而棄權不看輪到誰。由房間層呼叫(online-room) |
| 魔法被結界擋下時:費用照付、仲魔照樣橫置,產生 `magic_nullified`;不跑節點的 `check` | Inferred | 與「對同屬性結界的仲魔使用傷害降魔:照付費用、傷害無效」一致;結界是目標的能力,先於效果判斷 |
| 必殺一律自動生效,不問「使用 / 不使用」(含卡面寫「できる」的ドッペルゲンガー,以及裝了魔裝時可能吃虧的フェンリル) | Project Decision(使用者 2026-11-22) | 使用者決定「都一致自動」;少按很多次,吃虧的情況只在這兩隻裝了加攻擊力的魔裝時 |
| 擲骰、交涉與合體、回合內的加減值、必殺的其餘解讀、封魔的翻開時機、中途的選擇 | Pending Confirmation(agent 2026-11-21 判斷,待使用者統一確認) | 逐項的做法、理由與其他選項見 `docs/pending-decisions.md` 的 C、D、E、H、I、J 節 |
| 剛召喚的仲魔當回合可以使用魔法 | Inferred | 沿用「剛召喚的仲魔當回合可以攻擊」 |
| 魔法得到的魔力留到「做了需要費用的行動」為止,那一次用不完的作廢;沒有費用的行動不會讓它消失,可以累積;不能拿來放置封魔 | Verified(官方 Q&A 2001–2002;原文在 change `add-fc-cards` 的 design.md) | 「魔力はコストを必要とする行動を行えば消滅」;「封魔を伏せる時のコストは、魔源をトラッシュする行動のみ」 |
| 放置封魔之後魔力池消失 | Confirmed(使用者 2026-12-10) | 放置封魔有「コスト」,是需要費用的行動;原文沒有直接講這個組合 |
| 魔力池在回合結束時消失 | Inferred(agent 2026-12-09;使用者 2026-12-10 看過) | 官方只說不能留到自己的下個回合;對手的回合裡沒有地方可以用,結果相同 |
| 魔力〔紅〕抵紅或白、〔藍〕抵藍或白;魔力池夠付時不能再指定魔源 | Inferred(agent 2026-12-09) | 與寶石相同;沿用「指定的魔源每一張都必要」 |
| 自動挑選的結果也要「每一張都必要」:寶石夠付時不用金幣,不夠時金幣用最少張數、寶石只補不足的部分 | Project Decision(使用者 2026-12-13) | 使用者回報自動支付多付了寶石;寶石夠付時是否改用金幣由玩家手動選擇(金幣是一次性的,可能想留也可能想先用),不由自動挑選決定 |
| 付費的金幣讓降魔可用時看所有支付方式,`legal_commands` 帶 `payment` | Inferred(agent 2026-12-13,使用者核准提案) | 手動選擇支付方式之後,「刻意用金幣付」是合法的操作;帶 `payment` 讓 NPC、逾時代打、教學照原樣送出也合法 |
| 攻擊仲魔在攻擊宣告的回應中變成橫置或沉睡:攻擊不進行,被攻擊的仲魔照樣反擊。原本不檢查、攻擊照打 | Verified(官方 Q&A:ミズチ攻擊 → コールドスリープ → マンドレイク反擊) | 「相手の仲魔が攻撃できない状態になっても、その後の…『反撃』は発生します」 |
| 上一項也適用於直接攻擊(不得點)與以降魔發動的攻擊 | Inferred(agent 2026-12-09) | 不能攻擊的仲魔沒有攻擊 |
| 使用魔法的仲魔在回應中被弄成沉睡:魔法照樣結算 | Confirmed(使用者 2026-12-10 決定維持) | 官方 Q&A 的ヘル例子看起來是不結算,但原文問的是捨牌算費用還是效果,沒有直接說魔法無效 |
| 必殺一律自動生效的例外:オニ(問控制者放幾個) | Confirmed(使用者 2026-12-10) | 見 card-effects design |
| 回合開始時的效果可以停下來問控制者,問完才抽牌 | Inferred(agent 2026-12-09) | セイレーン「取る数は1つでも良い」需要選擇;卡面寫「ターンの初めに」 |
| 限定屬性的魔裝裝給不合的仲魔時拋 `equip.attribute`;合法指令與改裝候選都先排除 | Project Decision(使用者 2026-12-19 核准提案) | 卡面「Xの仲魔に魔装する」 |
| 牌堆被捨光不當場判負,下次要抽牌時才判 | Project Decision(使用者 2026-12-19 核准提案) | 與既有的抽牌判負規則一致 |
| 階級提升不付費、一回合可連續、橫置與沉睡也可以、升階後直立且傷害與魔裝消失、調和的整疊送墓只抽 1 張、對手在出牌的時機回應 | Verified(官方 Q&A 2001–2002) | 原文出處見歸檔的 change `maohfuin-batch-b` design |
| 升階後的位置:交戰區與備戰區有空位的都可以選;只有一區可放時不問 | Confirmed(使用者 2026-12-19) | 與合體一致;另一種解讀是留在原位 |
| 升階被魔除けのお札擋下:只有手牌那張進墓地,原本的仲魔留在場上,不抽牌 | Confirmed(使用者 2026-12-19) | 比照調和的裁定 |
| 回合開始多抽時,一般的 1 張抽得到就不判負,多抽的抽到空為止 | Confirmed(使用者 2026-12-19) | 與效果抽牌一致 |
| 天然石可以先收回得白 2,再放、再收回,合計白 4 | Verified(官方 Q&A) | 付費時才動用做不到,所以有 `draw_mana` |
| 付費的自動挑選把「回手牌」排在「送進墓地」之後考慮 | Project Decision(使用者 2026-12-19 核准提案) | 天然石收回後還能再放,損失比水晶與金幣小 |
| 戰鬥中得點已達 20 時不問ガネーシャ | Inferred(agent 2026-12-19) | 只有スモークボム能改變結果,而它連離場也一起還原 |
| 先制反擊只在被攻擊時有效;「反撃されない」優先;攻擊時翻開クイックバスター,被指定的仲魔先反擊 | Verified(官方 Q&A 2001–2002) | 出處見歸檔的 change `maohfuin-batch-c` design 的 Q1–Q3 |
| マモンの要求可回應對手回合中的擲骰,成功或失敗都行,含必殺;回合開始的骰子不行 | Verified(官方 Q&A) | 同上 Q16 |
| 先制反擊之後、攻擊之前再給被攻擊方一次翻開封魔的機會(`counter`) | Confirmed(使用者 2026-12-19) | 官方的時機清單有「攻撃する」,沒有說先制反擊時怎麼算;另一種做法是不多問 |
| クイックバスター遇到「反撃されない」的攻擊方時沒有作用 | Confirmed(使用者 2026-12-19) | 和ガルム的裁定一致 |
| マモンの要求也可以重擲自己仲魔反擊時的骰子 | Confirmed(使用者 2026-12-19) | 「今振ったダイス」沒有限定是誰擲的 |
| 死者の天秤只換卡面與魔裝的數值,回合內的加減、必殺、ランド不換 | Confirmed(使用者 2026-12-19) | 官方的フェンリル例子裡必殺的加成沒有換(魔裝有換是官方裁定 Q6、Q7) |
| 重擲之後不再開 `dice` 時機 | Project Decision(使用者 2026-12-19 核准提案) | 每人只有一張封魔,回應的一方已經用掉 |

## 操作提示(`hints.py`,change `action-hints`)

- `blocked_actions(game)`:回合玩家每張手牌、每隻自己的仲魔,凡是「這種動作」在 `legal_commands` 中一個都沒有,就附一筆原因。代碼與 `reason` 沿用 `IllegalCommand` 的。付費最先檢查;降魔與魔法的每個對象都不行、而且原因不只一種時,一律說沒有可以作用的對象。新增行動種類或改 `legal_commands` 的條件時要同步改這裡,`tests/test_hints.py` 對每張卡檢查「有合法指令」與「有原因」恰好其一。
- `forecast_attacks(game)`:`legal_commands` 的每個攻擊各一筆。在複本上只跑 `battle` 框架(不含回合結束),和實際結算是同一段程式。擲骰的點數全部列舉(一場戰鬥攻守各最多一次),以可能值的範圍與 `yes` / `maybe` / `no` 表示。
- 預測只用公開資訊:複本拿掉雙方的封魔,清掉指定的骰子點數。オニ 的必殺以不使用計算並標 `choice`。以卡片效果發動的攻擊沒有預測,也不含戰鬥以外的效果。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 預測當作對手不翻開封魔,有蓋著的卡時附註 | Project Decision(使用者 2026-12-13) | 不洩漏隱藏資訊 |
| 擲骰以所有點數的範圍表示 | Inferred(agent 2026-12-13) | 全部列舉成本很低 |
| 同時有多個原因時只給一個,付費優先 | Inferred(agent 2026-12-13) | 選單保持簡短 |

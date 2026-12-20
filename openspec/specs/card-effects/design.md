# card-effects Design

## 結構

```
src/devil/engine/effects/
  nodes.py      效果節點(frozen dataclass,不含卡號)
  registry.py   SPELLS(降魔)、MAGIC(仲魔的魔法)、SEALS(封魔): dict[卡號, Effect(target, steps, triggers)];
                FINISHERS(必殺)、TURN_START(回合開始時的效果)、EQUIP_FLAGS(魔裝的持續效果)、
                EQUIP_MAGIC(魔裝給仲魔的橫置效果);目標範圍 TargetSpec、is_implemented(card)
  cards.py      逐卡登記(依卡號排序,每條附日文效果文)
```

- 每個節點實作 `check(game, ctx)`(不能用時拋 `IllegalCommand`,在付費之前呼叫)與 `run(game, batch, ctx)`(結算並發出事件)。`run` 回傳 `None`(結算完)、dict(要問玩家的選擇:引擎設成 pending,答案寫進 `ctx[key]` 後重跑同一步)或 `PUSHED`(已把戰鬥推上結算堆疊)。
- 封魔的 `Effect.triggers` 列出可以翻開的時機;`ctx["trigger"]` 是那個時機的資訊(`kind`、剛放的 `card`、剛出場的 `demon` 等)。
- 必殺是 `usable(game, me, other, role)`(`role`:`attack` / `counter`;`other` 是戰鬥中的另一隻仲魔,直接攻擊時為 None)加 `apply(game, batch, player, me, other, frame)`。必殺可以另有 `prompt(game, player, me)`:回傳要先問控制者的選擇(目前只有オニ的 `CounterBonus`),答案在框架的 `answer`;答 0 就是不使用。
- `TURN_START[卡號]` 是 `f(game, batch, player, demon, ctx)`,可以回傳要問的選擇(答案寫進 `ctx`,重跑同一隻)。`EQUIP_MAGIC[卡號]` 是 `Effect`,以 `use_magic` 的 `equip` 欄位使用(見 game-engine design)。
- 降魔與魔法共用同一套節點與目標範圍,差別只在來源(手牌的降魔 / 場上的仲魔)與使用代價(見 game-engine design)。
- `ctx` 是可 JSON 序列化的 dict:`player`(使用者)、`source`(效果來源的 uid:降魔卡或使用魔法的仲魔)、`target`(目標的 uid:仲魔、魔源或魔裝;沒有時為 null)、`target_player`(目標魔力戰士)、`attack_target`(以效果發動攻擊時指定的攻擊對象)、`source_kind`(`spell` / `magic`)、`attribute`(降魔 = 卡片屬性;魔法 = 使用魔法的仲魔的屬性)。不存閉包,之後加入結算中途的停點時,可以直接存成續體(方向同 gash_card_battle 的效果樹)。
- `Effect.target` 是 `TargetSpec(name, kind, candidates, empty_no_effect)`:`kind` 決定指令用哪個欄位(`demon` / `source` / `equip` 用 `target`,`player` 用 `target_player`,`none` 都不帶),`candidates(game, player, source)` 列出範圍內的對象。uid 與玩家索引都是整數,所以分成兩個欄位。`empty_no_effect` 的範圍沒有任何對象時,使用本身是 `spell.no_effect`(魔源、魔裝類)。

| 範圍 | kind | 對象 |
|---|---|---|
| `ANY_DEMON` | demon | 雙方交戰區、備戰區的任一仲魔 |
| `SELF` | demon | 使用魔法的仲魔自己 |
| `OWN_DEMON` | demon | 自己的仲魔 |
| `OPP_BENCH` | demon | 對手備戰區的仲魔 |
| `OWN_READY_BENCH` | demon | 自己備戰區直立的仲魔 |
| `SWAPPABLE_BENCH` | demon | 交戰區有仲魔的一方的備戰區仲魔 |
| `OPP_DEMON` | demon | 對手的仲魔(交涉) |
| `OTHER_DEMON` | demon | 使用魔法的仲魔以外的仲魔(ワンドランサー) |
| `ANY_PLAYER` | player | 雙方魔力戰士 |
| `ANY_SOURCE` / `ANY_MAGNETITE` / `ANY_MAGIC_STONE` / `ANY_MACCA` | source | 雙方上 / 下魔力場的魔源;後三者以卡名完全相符比對 |
| `ANY_EQUIP` | equip | 雙方仲魔身上的魔裝 |
| `NONE` | none | 沒有目標(抽牌、全體效果) |

- 新增同類效果的卡只需要在 `cards.py` 登記資料。

## 效果是否已實作

`is_implemented(card)` 是唯一的判斷來源,`/api/cards` 的 `implemented` 欄位與前端的「此卡效果尚未支援」都由它決定:

| 類型 | 判斷 |
|---|---|
| 魔源 | true |
| 仲魔 | 沒有效果文或能力是結界時 true;魔法登記在 `MAGIC`、必殺登記在 `FINISHERS`、沒有【】標記的效果文登記在 `TURN_START` / `ENTER_DRAW` / `TURN_DRAW` / `SALVAGE` / `SEAL_PROOF` 時 true |
| 魔裝 | 有數值加減,或登記在 `EQUIP_FLAGS` / `EQUIP_MAGIC` / `EQUIP_BARRIERS` / `SWAP_EQUIPS` 時 true |
| 降魔 | 有登記時 true |
| 封魔 | 登記在 `SEALS` 時 true |

## 節點行為

- `Damage`:目標的結界與 `attribute` 相同時發出 `damage_nullified {demon, by, barrier}`,不造成傷害;否則累加傷害並發出 `damage_dealt {player, demon, amount, total, by, attribute}`,再以引擎的 `_check_faint` 處理氣絕與得點(得點給 `ctx.player`,自己的仲魔氣絕時沒有人得分)。
- `RemoveCounters(count | None)`:累積傷害減少 `count × 10`(None = 全部),最低 0,發出 `damage_removed {player, demon, amount, total}`;`check` 在累積傷害為 0 時拋 `spell.no_effect`。
- `Draw(count)`:`ctx.player` 從牌堆抽,每張發出 `card_drawn`;牌堆不足時抽到空為止,不判負。
- `SetStatus(status)`:目標變成 `asleep` / `tapped` / `ready`,發出 `demon_status {demon, status, by}`(`by` = 效果來源;回合開始的恢復沒有 `by`);`check` 在目標已經是該狀態時拋 `spell.no_effect`。
- `DamageAll(attribute, amount, score=False)`:先對雙方所有仲魔(使用者的交戰區、備戰區,然後對手的)累加傷害,結界照常擋;全部造成後才依同樣順序判定氣絕,`score=False` 時氣絕不給得點。場上沒有仲魔時 `spell.no_effect`。
- `TrashSources(name=None)`:雙方魔力場符合的魔源全部送進所有者的墓地,每張發出 `card_trashed {card, owner, player, zone}`;沒有符合的魔源時 `spell.no_effect`。
- `TrashTarget()`:目標魔源或魔裝送進所有者的墓地(`card_trashed`,魔裝帶 `demon`)。`TrashAllEquips()`:所有魔裝送墓地。`ReturnEquip()`:目標魔裝回所有者手牌(`equip_returned {card, demon, owner}`)。魔裝離場後重新判定那隻仲魔的氣絕,得點給使用者。
- `ReturnDemon()`:目標仲魔離場,疊放的卡回各自所有者的手牌、魔裝送墓地、傷害清除,不給得點(`demon_returned {player, demon, cards, trashed}`)。
- `DiscardHand()`:`target_player` 的手牌全部送墓地(`hand_discarded {player, cards}`);沒有手牌時 `spell.no_effect`。
- `FaintTarget(attribute, score=True)`:目標有同屬性結界時 `damage_nullified`(`attribute` 是 None 時結界擋不了);否則 `effect_faint {demon, by, attribute}` 後氣絕,得點依效果氣絕的規則,`score=False` 時沒有人得點(ジバク)。
- `Sacrifice()`:把使用者自己的一隻仲魔(不是 `target`)送進墓地(`demon_trashed`,`reason: sacrifice`);有兩隻以上可以送時問使用者(`demon`,`reason: sacrifice`)。`check` 在沒有可以送的仲魔時拋 `spell.no_effect`。
- `GainMana(color)`:使用者的魔力池加 1(`mana_gained {player, color, by, red, blue}`);魔力池的規則見 game-engine design。
- `SwapZone()`:目標備戰區仲魔與其控制者的交戰區仲魔交換(`demon_moved`,與換位指令相同)。
- `Attack(attacker)`:以效果發動攻擊,`"battle"` 由自己交戰區直立的仲魔攻擊目標(不能攻擊時 `spell.no_effect`),`"target"` 由目標依一般攻擊規則攻擊(`attack_target` 不合法時 `attack.target`)。戰鬥呼叫引擎的 `_battle`,並設 `ctx["attacked"]`,引擎據此結束回合(見 game-engine design)。只有含 `Attack` 的效果可以帶 `attack_target`。
- 魔法的目標有與魔法屬性相同的結界時,整個效果無效(引擎發出 `magic_nullified`,不執行也不檢查節點);降魔只有 `Damage` 會被結界擋下。

- `Dice(faces, steps, otherwise)`:擲骰(`ctx["roll"]`),點數在 `faces` 內時結算 `steps`,否則 `otherwise`;`check` 只檢查 `steps`(目標在擲骰前就要合法)。子步驟可以再問選擇(`ctx["dice_i"]` 記進度)。`RollDamage(mult)`:擲骰 × `mult` 的無屬性傷害。
- 無屬性傷害(`Damage(None, n)`)不會被結界擋。
- `SleepAll()` / `FaintAll(attribute, who)`:`target_player`(或使用者)的仲魔全部沉睡 / 氣絕(不給得點;有屬性時結界照擋)。
- `ModStat(attack, hp)`:在目標的 `mods` 加一筆 `until: turn`,發 `stat_modified`。`Land(attribute)`:加進 `state.lands`,發 `land_set`。
- `DiscardAllDraw(n)`、`DiscardDraw(discard, draw)`、`DiscardForDamage(mult)`、`ForcedDiscard()`、`RevealHand()`:手牌的效果;「手牌」不含正在使用的那張降魔。`ForcedDiscard` 的問題問的是 `target_player`。
- `Retrieve(type, max, race)`:從使用者的墓地選卡回手牌(`cards_retrieved`)。
- `RemoveUpTo(limit | "roll")`:由使用者選取下幾個傷害標示。`MoveCounters("source" | "own")`:移動傷害標示(`counters_moved`),`source` 不可以讓接收者氣絕。
- `Negotiate()`:把目標移到使用者的場上(`demon_taken`),需要時先問區域。`Fusion()`:依序問素材、要叫出的仲魔、區域,然後一次結算。
- 封魔專用:`NullifySpell`(把堆疊中那張降魔的框架標成 `nullified`)、`TrashPlacedSource`、`TrashPlayed`、`Intercept(hp)`(改 `battle` 框架的 `defender`)、`NullifyBattle`(設 `battle` 框架的 `smoke`)。
- 必殺:`BonusIf(attribute, amount)`、`DiceBonus(faces, amount)`、`DiceAttack(mult)`(加算)、`CopyAttack()`(加算)、`DiceSleep(faces)`、`NoCounter()`;加減值記成 `until: battle`,戰鬥結束時清除。
- `CounterBonus(amount)`(オニ):只在攻擊時可用(`role == "attack"`)。`prompt` 問控制者放幾個傷害標示(`count`,`reason: finisher_counters`,0 到「放到氣絕」的個數);`apply` 以沒有屬性的 `damage_dealt` 放上標示、每個攻擊力 +`amount`(`until: battle`),放到氣絕時在攻擊之前氣絕,沒有人得點。
- 回合開始:`_ankou`(アンクー)、`_siren`(セイレーン:擲骰 1–3 成功,取下自己的傷害標示;有 2 個以上時問控制者 1 或 2)。
- 魔裝給的橫置效果:FC-036 マジックの御香 = `Effect(ANY_DEMON, (Damage("water", 10),))`。
- 魔裝的持續效果以旗標表示:`necroma`(離開仲魔時仲魔回墓地,在 `_equip_removed` 處理;裝備流程在引擎的 `_equip`)、`no_untap`(回合開始不轉正位)、`no_attack`(不能宣告攻擊)。
- 送墓但不是氣絕的仲魔(合體素材、魔除けのお札、ネクロマ被取下、デビライザー的回合結束)走引擎的 `_remove_demon`,發 `demon_trashed {player, demon, cards, reason}`,沒有人得點。
- 真王封印第一批的節點(change `maohfuin-batch-a`):
    - `Mill(count)` / `MillForDamage(attribute)`:從牌堆上方捨牌,發 `deck_discarded {player, cards, by}`,牌堆不足捨到空為止,變空不當場判負。`MillForDamage` 先以 `pending.kind: count` 問張數。
    - `GainScore`、`ResetScores`(`scores_reset {by}`)、`DiscardAnyDraw`、`RandomDiscard`(伺服器亂數);`Draw(both)`、`Retrieve(attribute)`、`Negotiate(max_score)`、`Fusion(sizes, any_cost)` 是既有節點的新參數。
    - 魔裝:`EQUIP_ATTRIBUTE` 登記只能裝給哪個屬性的仲魔(`fits_equip`),`EQUIP_BARRIERS` 登記魔裝給的結界。依效果文登記,不從卡面的屬性圖示推;測試檢查兩者相符。
- 真王封印第二批(change `maohfuin-batch-b`):
    - 登記表:`RANK_UP`(升階卡 → 要的日文卡名)、`ENTER_DRAW`(召喚與調和時抽牌;ネクロマ、合體、升階叫出時不抽)、`TURN_DRAW`(回合開始多抽)、`SALVAGE`(離場時可捨 1 張手牌把它收回)。流程在引擎,見 game-engine design。
    - `PeekDeck`:看牌堆上方,`deck_peeked {player, to, cards, card_ids}` 只有使用者看得到內容;重排以 `pending.kind: order` 回答(第一個在最上面),SC-022 以 `option`(`trash` / `keep`)。`RevealTop`:公開牌堆最上面,是魔源就加入手牌(`deck_revealed` 的 `taken`)。`ExtraSource`:這回合多放 1 張魔源。
    - `MillForDamage` 改成每次捨完再問要追加幾張(`reason: mill_more`,0 = 停止),最後以合計張數造成一次傷害。
- 真王封印第三批(change `maohfuin-batch-c`):
    - 登記表:`SEAL_PROOF`(封魔的傷害無效)、`SWAP_EQUIPS`(死者の天秤)。必殺 `FirstStrike` 只是標記,順序由引擎處理;時機 `DICE` 不包含在 `TRIGGERS` 裡。
    - `OnAttacker(steps, attacker, defender)`:「攻撃した / 攻撃された時」的封魔共用,檢查是對手的攻擊宣告與仲魔的屬性後,以攻擊的仲魔為目標執行 `steps`。會詢問的步驟只能放在最後。
    - `ReturnToDeck`(發 `demon_to_deck`,整疊放回所有者的牌堆最上面,魔裝送墓)、`TrashDemon`、`DrainSources(count)`(由使用者選 1 到 `count` 張)、`Grant(what)`(給 `guard` 或 `first_strike` 到回合結束,發 `demon_granted`)、`Reroll`、`TrashSeal`(目標 `SEALED_PLAYER`,`card_trashed.zone` 是 `seal`)。
    - `TrashSummoned` 改成 `TrashPlayed(actions)`,デクンダ與魔除けのお札共用;`Intercept` 加 `attack`(キングライザー)。

## 尚未支援

已收錄的 309 張(FD-001–163、FC-001–042、真王封印 104 張)全部已登記;`tests/test_api.py` 檢查每一張的 `implemented`。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| フェンリル、ドッペルゲンガー的必殺是加算(魔裝照算);ミイラ / ナイトメア 的必殺在攻擊被同屬性結界擋下時無效;全體魔法不影響有同屬性結界的仲魔;合體可以放棄;キャッシュバンク可以拿回付費用的マッカ;魔除けのお札 讓打出的卡不出場;スモークボム可以在反擊前或戰鬥後翻開並回溯 | Project Decision(使用者 2026-11-24「全部照 2001 年官方」) | 官方 Q&A,見 `docs/pending-decisions.md` M 節;取代先前 H3、H4、H5、I8、I11、F6、D5 的做法 |
| 必殺維持自動生效(官方是可以不用) | Project Decision(使用者 2026-11-24) | 使用者決定;必殺改成加算之後,第 1 彈的必殺自動生效都不會吃虧 |
| メッチー / アバドン 對有同屬性結界的仲魔仍然不被反擊 | Project Decision(使用者 2026-11-24,照 2001 年) | 2001 年的裁定;2002 年的新規則才改成結界使必殺整個無效 |
| 一個傷害標示 = 10 點傷害 | Project Decision(使用者 2026-11-17) | 說明書沒有定義;卡面攻擊力、HP 與降魔傷害都是 10 的倍數 |
| 對沒有傷害的仲魔使用ディア是非法指令(`spell.no_effect`) | Project Decision(使用者 2026-11-17) | 使用者選擇禁止對沒有效果的目標使用 |
| 「好きな仲魔」可以選雙方的交戰區或備戰區仲魔 | Inferred | 效果文沒有限定 |
| 可以對有同屬性結界的仲魔使用傷害降魔:照付費用、進墓地,傷害被無效 | Inferred | 結界效果文「熱の攻撃、魔法、ダメージを無効にする」把無效寫成結果;攻擊有結界的仲魔也可以宣告。這和ディア「沒有東西可取下」不同,是由目標的能力決定的 |
| 降魔傷害的屬性看效果文寫的屬性 | Inferred | 效果文明寫「熱のダメージ」;左下圖示是卡片本身的屬性,目前實作的卡兩者一致 |
| 降魔在效果結算後才進墓地 | Inferred | 說明書「用完進墓地」;目前的卡看不出順序,但之後與墓地有關的效果會受影響 |
| 魔法的屬性是使用魔法的仲魔的屬性 | Confirmed | 規則整理稿「闇屬性仲魔用的魔法就是闇屬性魔法」 |
| X 屬性仲魔的魔法以【結界X】的仲魔為目標時整個無效(傷害、回復、改變狀態皆是) | Project Decision(使用者 2026-11-18) | 使用者選擇照字面:結界效果文「X の攻撃、魔法、ダメージを無効にする」 |
| 降魔的非傷害效果不受結界影響 | Inferred | 結界擋的是「攻撃、魔法、ダメージ」,降魔不是魔法 |
| 效果抽牌時牌堆不足:抽到空為止,不判負;牌堆空時仍可使用 | Project Decision(使用者 2026-11-18) | 說明書只在回合開始的抽牌規定抽不到就輸 |
| 改變狀態的效果對已經是該狀態的目標是非法指令(`spell.no_effect`) | Inferred | 沿用ディア「沒有作用的目標不能選」 |
| 使直立(縦にする)可以用在任何橫置的仲魔,包括剛用過魔法的仲魔 | Project Decision(使用者 2026-11-18) | 使用者確認 |
| 使直立對沉睡的仲魔:直接恢復直立 | Project Decision(使用者 2026-11-18) | 沉睡是「逆位」,效果文「縦にする」沒有說明;使用者決定視為恢復正位 |
| 使橫置(横にする)對沉睡的仲魔:變成橫置(下一個控制者回合開始即恢復直立) | Project Decision(使用者 2026-11-18) | 效果文沒有限制;使用者確認 |
| 使沉睡對橫置的仲魔:變成沉睡 | Inferred | 沉睡比橫置更久,效果文沒有限制 |
| 「破壊する」(裁きの勾玉)視為送進所有者的墓地 | Project Decision(使用者 2026-11-19) | 說明書沒有定義「破壊」;同批的勾玉都寫「トラッシュに送る」 |
| 指定魔源時上、下魔力場都可以選,雙方皆可 | Project Decision(使用者 2026-11-19) | 效果文「好きな魔源」沒有限定 |
| 仲魔回手牌時,疊放的每張卡回各自所有者的手牌,魔裝送墓地,傷害清除,不給得點 | Project Decision(使用者 2026-11-19) | 效果文只寫「カード所有者の手札に戻す」;魔裝不是那隻仲魔的卡 |
| ムドラ「闇のダメージで気絶させる」:【結界闇】使其無效;氣絕時得點給使用者 | Project Decision(使用者 2026-11-19) | 效果以闇屬性傷害表現;卡上沒有「得点にはならない」 |
| 沒有東西可以作用時不能使用(`spell.no_effect`):手牌為 0 的玩家、沒有魔裝、沒有符合的魔源、場上沒有仲魔 | Project Decision(使用者 2026-11-19) | 比照ディア |
| サークルストーン 只能用在交戰區與備戰區都有仲魔的一方;備戰區有兩隻時由使用者選 | Project Decision(使用者 2026-11-19) | 使用者決定 |
| ローアタック / カオスブレイク 要有能攻擊的仲魔與攻擊對象才能使用,使用後先進墓地再進入戰鬥,結算後回合結束 | Project Decision(使用者 2026-11-19、11-20) | 使用者決定 |
| ローアタック 的攻擊者是自己交戰區直立的仲魔,被攻擊的仲魔照常反擊 | Inferred | 效果文只放寬攻擊對象 |
| カオスブレイク 的攻擊對象依一般攻擊規則決定 | Inferred | 效果文只改變攻擊者 |
| 全體傷害先全部造成傷害,再一起判定氣絕 | Inferred | 「全部の仲魔に…与える」是同一個效果;逐隻判定會讓順序影響結果 |
| 魔裝離場使仲魔氣絕時,得點給使用者 | Inferred | 沿用「效果使仲魔在戰鬥以外氣絕時,由使用的玩家得到得點」 |
| 61 張新卡的解讀(擲骰、交涉、合體、加減值、手牌 / 墓地 / 傷害標示的選擇、魔裝的持續效果、必殺、封魔) | Pending Confirmation(agent 2026-11-21 判斷,待使用者統一確認) | 逐項見 `docs/pending-decisions.md` 的 C–I 節 |
| ゼブル的魔法也會把剛為它付費的魔源送墓地 | Inferred | 「自分を含め全部の魔源」;付費在結算之前 |
| 得到魔力的魔法(FC-006 とけいウサギ〔藍〕、FC-007 バハン〔紅〕)進魔力池,不是多一張魔源 | Verified(官方 Q&A 2001–2002) | 規則見 game-engine design |
| オニ的必殺由控制者決定放幾個(0 = 不使用),一次問完;是「必殺一律自動生效」的例外 | Confirmed(使用者 2026-12-10) | 卡面「１つのターンに何度でも使える」;次數是控制者的決定而且有代價 |
| オニ:只有自己回合攻擊時能用;加成到戰鬥結束;放到自己氣絕時在攻擊之前氣絕、沒有人得點 | Verified(卡面;官方 Q&A) | 原文在 change `add-fc-cards` 的 design.md |
| オニ:最多放到氣絕為止;放的標示沒有屬性,結界擋不了 | Inferred(agent 2026-12-09) | 卡面是「ダメージカウンターを乗せて」 |
| セイレーン:橫置或沉睡時也擲骰;不能用封魔回應 | Verified(官方 Q&A) | 「『セイレーン』や『アンクー』の特殊能力は発動する」 |
| セイレーン:沒有傷害標示時也擲骰;成功時至少取 1 個,有 2 個以上時由控制者選 1 或 2 | Inferred(agent 2026-12-09;使用者 2026-12-10 看過) | 與アンクー、ウオッチャー一致 |
| マジックの御香:由裝著它的仲魔的控制者使用(裝在對手的仲魔上時是對手用);和仲魔自己的魔法擇一;當作魔法(對手在魔法的時機回應) | Verified(卡面;官方 Q&A;FAQ 2003) | 「魔装で仲魔を横にして特殊能力を発揮するものは全て魔法として扱います」 |
| マジックの御香打結界只看卡面寫的水傷害,不看使用的仲魔的屬性 | Confirmed(使用者 2026-12-10) | 卡面寫明「水のダメージ」;官方沒有說這類效果的屬性算誰的 |
| マジックの御香:魔裝在回應中離開仲魔時不結算 | Inferred(agent 2026-12-09) | 與使用魔法的仲魔在回應中離場一致 |
| ジバク:不是傷害,結界擋不了;送自己的仲魔是效果的一部分(結算時才送、才選),被マカフージ無效時雙方的仲魔都留著;雙方都沒有得點 | Verified(卡面;官方 Q&A) | 「『ジバク』には『ダメージ』との記述がありません」 |
| ジバク:送進墓地的和要氣絕的不能是同一隻;自己沒有另一隻仲魔時不能使用 | Confirmed(使用者 2026-12-10) | 卡面是兩個「１体」 |
| ジバク:結算時已經沒有可以送的仲魔,整張不結算 | Inferred(agent 2026-12-09) | 前半做不到,後半不發生 |
| マハンマ:選一位魔力戰士(可以選自己),該玩家沒有仲魔時不能使用 | Inferred(沿用ムドオン) | 卡面「好きなマスター１人の仲魔全部」 |
| 捨牌堆的效果指定牌堆是空的魔力戰士時不能使用(`spell.no_effect`) | Confirmed(使用者 2026-12-19) | 與「沒有東西可作用」的既有做法一致 |
| ジゴクノゴウセツ、緊急突撃至少捨 1 張 | Confirmed(使用者 2026-12-19) | 0 張沒有作用 |
| あなたも一緒に来ない？的「2点以下」看仲魔目前的得點,調和的看合計 | Confirmed(使用者 2026-12-19) | 得點以場上的數值為準 |
| 合体事故不限費用;擲骰成功後可以放棄 | Confirmed(使用者 2026-12-19) | 卡面沒寫費用限制;放棄比照アヤシイ館的官方 Q&A |
| 雪のカンザシ、フロスト人形、吹雪のオーラ由裝著它的仲魔的控制者使用 | Confirmed(使用者 2026-12-19) | 比照マジックの御香 |
| ラグナロク的 20 點是「獲得」,不是設成 20 | Confirmed(使用者 2026-12-19) | 卡面用語 |
| 吹雪のオーラ「手札を見ないで選べる」由伺服器隨機決定,不做選擇畫面 | Inferred(agent 2026-12-19) | 從蓋著的手牌選,和隨機等價 |
| ラセツ、ラセツオー、ビビサナ只在召喚或調和時抽;アスモデウス、ダイアナ的多抽會累加;ガネーシャ手牌是空的或被魔除けのお札擋下時不能用;ユグドラシル、ヴァンオー翻到魔源一定要拿;看牌堆可以指定自己 | Verified(官方 Q&A 2001–2002) | 原文出處見歸檔的 change `maohfuin-batch-b` design |
| ルシファーフロスト可以一邊看一邊捨,不用先宣告張數 | Verified(官方 Q&A) | 取代第一批的「先選張數」 |
| ガネーシャ由當時的控制者決定、捨控制者的手牌,卡回所有者的手牌;調和的只有最上面那張回去 | Confirmed(使用者 2026-12-19) | 卡面把「自分」和「所有者」分開寫 |
| 「めくって見る」只有使用者看到內容 | Confirmed(使用者 2026-12-19) | 要公開時卡面會寫「全部のマスターに見せる」 |
| 看或翻牌堆:牌堆是空的時不能使用;不到 3 張時看剩下的全部 | Confirmed(使用者 2026-12-19) | 與「沒有東西可作用」一致 |
| 不受封魔傷害與ホーリーバリア只擋寫著「ダメージ」的效果;デビゲノム只能送走還蓋著的封魔;アシッドレイン由翻開的玩家選魔源;噴火、マーブルランド翻開時就抽牌;封魔打倒的仲魔照常得點,寫明不得點的除外 | Verified(官方 Q&A 2001–2002) | 出處見歸檔的 change `maohfuin-batch-c` design 的 Q4–Q17 |
| 「攻撃した / 攻撃された時」的 7 張與キングライザー只在攻擊宣告之後能翻;クイックバスター在反擊前與回合結束前不能翻 | Confirmed(使用者 2026-12-19) | 受到傷害之後才翻不符合「攻撃された時」;クイックバスター在那兩個時機沒有作用 |
| ホーリーバリア不擋移動傷害標示與オニ自己放的標示 | Confirmed(使用者 2026-12-19) | 沒有寫「ダメージ」 |
| 魔力探知機、デビゲノム可以送走自己的,也可以送走蓋著但不是封魔的卡 | Confirmed(使用者 2026-12-19) | 翻開前沒有人知道是不是封魔 |
| 調和的仲魔放回牌堆時維持疊放的順序 | Confirmed(使用者 2026-12-19) | 能調和的是同名卡,順序幾乎沒有影響 |

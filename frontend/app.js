/* Devil Children TCG:本機雙方對戰畫面。
 * 規則判斷一律在伺服器:可做的動作只取自快照的 legal(見 battle-ui spec)。
 */
"use strict";

const SESSION_KEY = "dc-local-room";
/* 列舉的顯示文字(term.<group>.<key>):字典載入後由 loadTerms() 填入,沒有的 key 不放(查不到時各處自行退回原值)。 */
const TERM_KEYS = {
  attr: ["holy", "dark", "heat", "wind", "water"],
  zone: ["battle", "bench", "mana_up", "mana_down", "trash", "play", "seal"],
  status: ["ready", "tapped", "asleep"],
  state: ["ready", "tapped", "asleep"],
  type: ["demon", "spell", "equip", "seal", "source"],
  win_reason: ["score", "deck_out", "forfeit", "absent"],
  trash_reason: ["fusion", "seal", "necroma", "temp", "sacrifice", "rank_up"],
  color: ["red", "blue", "white", "coin"],
  trigger: ["source", "summon", "equip", "spell", "magic", "set_seal", "end_turn", "attack", "counter", "dice"],
  play_action: ["summon", "harmonize", "rank_up", "equip", "necroma", "spell"],
};
let ATTR = {}, ZONE = {}, STATUS = {}, STATE_NAME = {}, TYPE = {}, WIN_REASON = {}, TRASH_REASON = {}, MANA_COLOR = {},
  TRIGGER = {}, PLAY_ACTION = {};
function loadTerms() {
  const m = (g) => Object.fromEntries(TERM_KEYS[g].filter((k) => hasText(`term.${g}.${k}`)).map((k) => [k, t(`term.${g}.${k}`)]));
  [ATTR, ZONE, STATUS, STATE_NAME, TYPE, WIN_REASON, TRASH_REASON, MANA_COLOR, TRIGGER, PLAY_ACTION] =
    ["attr", "zone", "status", "state", "type", "win_reason", "trash_reason", "color", "trigger", "play_action"].map(m);
}
// 等待中的選擇的說明(prompt.reason.<reason>);沒有時用 fallback 的 key
const promptText = (reason, fallback) => (hasText(`prompt.reason.${reason}`) ? t(`prompt.reason.${reason}`) : t(fallback));
const SOURCE_CHIP = { "FD-162": "red", "FD-163": "blue", "FD-161": "coin" };     // 金手指加魔源的按鈕:卡號 → 顏色
const listText = (items) => items.join(t("ui.list_sep"));
// 預組名:字典有 deck.<id> 時用它,否則用預組檔裡的名稱
const presetName = (d) => (hasText(`deck.${d.id}`) ? t(`deck.${d.id}`) : d.name);

let CARDS = {};          // 卡號 → 卡片定義
let PRESETS = [];        // 預組 [{id, name, count, cards}]
let SESSION = null;      // {code, tokens, mode, seat}:本機房兩個 token(索引 = 玩家);NPC 房與線上房只有自己的一個,seat 是自己的座位
let WS = null;           // 線上房的推送連線(見 openOnline)
let SEQ = 0;             // 已經處理到的事件序號(線上房重連時從這裡接續)
let QUEUE = Promise.resolve();   // 線上房的更新依序演出
let S = null;            // 目前快照
const UIDS = {};         // uid → 卡號(累積自每次快照,行動記錄用)
let selected = null;     // 目前選取的 uid
let picking = null;      // 選擇對象中:{label, cmds, step}(見 startPicking)

const $ = (sel) => document.querySelector(sel);
const online = () => !!SESSION && SESSION.mode === "online";
const ME = () => (online() ? SESSION.seat : 0);        // 畫面下方的座位
const P = (i) => (S && S.npc === i && !S.tutorial ? t("ui.npc") : online() || (S && S.tutorial) ? (i === ME() ? t("ui.you") : t("ui.opponent")) : t("ui.player_n", { n: i + 1 }));
const tokenFor = (player) => (SESSION.tokens.length > 1 ? SESSION.tokens[player] : SESSION.tokens[0]);

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

// ------------------------------------------------------------------ API

async function api(method, path, body, token) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers["X-Player-Token"] = token;
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.message || `HTTP ${res.status}`);
    err.code = data.code || (Array.isArray(data.detail) ? "request.invalid" : `http.${res.status}`);
    err.reason = data.reason || null;
    err.params = data.params || {};
    throw err;
  }
  return data;
}

function anyToken() { return SESSION.tokens[0]; }

/* 錯誤的說明:依 error.<code>.<reason>、error.<code> 查字典(以 params 代換),都沒有時用伺服器的 message。 */
function errorMessage(err) {
  const params = { ...(err.params || {}) };
  if (err.code === "deck.invalid" && Array.isArray(params.problems)) params.problems = params.problems.map(deckProblemText).join(t("ui.problem_sep"));
  if (err.code === "card.wrong_type" && TYPE[params.expected]) params.expected = TYPE[params.expected];
  if (err.code === "equip.attribute" && ATTR[params.attribute]) params.attribute = ATTR[params.attribute];
  if (err.code === "rank_up.name") params.name = nameByJa(params.name);
  const key = [err.reason && `error.${err.code}.${err.reason}`, `error.${err.code}`].find((k) => k && hasText(k));
  return key ? t(key, params) : err.message || err.code;
}
function errorText(err) { return t("ui.error_with_code", { message: errorMessage(err), code: err.code }); }

// ------------------------------------------------------------------ 卡名與 uid

function cardOf(uid) { return CARDS[UIDS[uid]]; }
function cardText(def) { return CARD_TEXT[def.id] || {}; }
function cardName(def) { return cardText(def).name || def.name_ja; }     // 顯示用:目前語言的卡名
function magicText(nameJa) {     // 魔法名(卡面日文)→ 目前語言的魔法名;沒有譯名時用日文
  const def = nameJa ? Object.values(CARDS).find((d) => d.ability && d.ability.name === nameJa) : null;
  return (def && cardText(def).magic) || nameJa || "";
}
function cardTitle(def) {     // 卡片的滑鼠提示:目前語言的卡名(與日文原名不同時附上原名)
  const name = cardName(def);
  return name === def.name_ja ? name : t("ui.card_title", { name, ja: def.name_ja });
}
function nameOfCard(id) { return CARDS[id] ? cardName(CARDS[id]) : id; }
function nameByJa(ja) {     // 日文卡名(規則用的識別)→ 目前語言的卡名
  const def = Object.values(CARDS).find((d) => d.name_ja === ja);
  return def ? cardName(def) : ja;
}
function nameOf(uid) { const c = cardOf(uid); return c ? cardName(c) : `#${uid}`; }

function rememberUids(state) {
  const add = (c) => { if (c && c.uid !== undefined && c.card) UIDS[c.uid] = c.card; };
  for (const p of state.players) {
    if (Array.isArray(p.hand)) p.hand.forEach(add);
    [p.trash, p.mana_up, p.mana_down].forEach((l) => l.forEach(add));
    add(p.seal);
    (state.playing || []).forEach(add);
    for (const d of [p.battle, ...p.bench]) {
      if (!d) continue;
      UIDS[d.uid] = d.cards[0];
      d.equips.forEach(add);
    }
  }
}

// 事件與等待中的選擇附的卡號(看到的手牌、牌堆的卡不在快照裡)
function rememberShown(items) {
  for (const it of items) if (it && it.cards && it.card_ids) it.cards.forEach((uid, i) => { UIDS[uid] = it.card_ids[i]; });
}

function demonByUid(uid) {
  for (let p = 0; p < 2; p++) {
    const ps = S.players[p];
    if (ps.battle && ps.battle.uid === uid) return { player: p, zone: "battle", demon: ps.battle };
    const d = ps.bench.find((x) => x.uid === uid);
    if (d) return { player: p, zone: "bench", demon: d };
  }
  return null;
}

/* 場上的仲魔以最上面(最後疊上)那張的卡面為準:屬性、種族、費用、特殊能力只看那一張(game-engine「調和」)。
 * 不是場上的仲魔時就是那張卡自己。 */
function faceOf(uid) {
  const found = S && demonByUid(uid);
  return found ? CARDS[found.demon.cards[found.demon.cards.length - 1]] : cardOf(uid);
}

// ------------------------------------------------------------------ 行動記錄

/* 每種事件一個句型 log.<type>(有變化時 log.<type>.<variant>);句中可有可無的片段也是 key(log.frag.*)。 */
const poolOf = (p) => ({ red: p.red, blue: p.blue, white: p.white });
function describe(e) {
  const pl = e.player !== undefined && e.player !== null ? P(e.player) : "";
  const L = (key, params = {}) => t(key, { player: pl, ...params });
  const attr = (a) => ATTR[a] || a;
  const toCard = (uid) => (uid !== null && uid !== undefined ? t("log.frag.on_card", { card: nameOf(uid) }) : "");
  switch (e.type) {
    case "first_player_decided": return L(e.reason === "random" ? "log.first_player_decided.random" : "log.first_player_decided.given");
    case "turn_started": return { text: L("log.turn_started", { turn: e.turn }), cls: "turn" };
    case "turn_ended": return null;
    case "mana_returned": return L("log.mana_returned", { count: e.sources.length });
    case "demon_status": {
      if (e.by === undefined) return L(e.status === "ready" ? "log.demon_status.ready" : "log.demon_status.woke", { demon: nameOf(e.demon) });
      if (e.by === e.demon) return null;                       // 使用魔法後橫置:已由 magic_used 說明
      return L("log.demon_status.by", { demon: nameOf(e.demon), by: nameOf(e.by), state: STATE_NAME[e.status] });
    }
    case "magic_used": {
      const target = (e.target !== null && e.target !== undefined && e.target !== e.demon ? toCard(e.target) : "")
        + (e.target_player !== undefined ? t("log.frag.on_player", { target: P(e.target_player) }) : "");
      return e.equip !== undefined ? L("log.magic_used.equip", { demon: nameOf(e.demon), equip: nameOf(e.equip), target })
        : L("log.magic_used", { demon: nameOf(e.demon), magic: magicText(e.magic), target });
    }
    case "magic_nullified": return L("log.magic_nullified", { demon: nameOf(e.demon), barrier: attr(e.barrier), by: nameOf(e.by) });
    case "card_drawn": return e.card !== undefined ? L("log.card_drawn", { card: nameOf(e.card) }) : L("log.card_drawn.hidden");
    case "first_turn_no_source": return L("log.first_turn_no_source");
    case "source_placed": return L("log.source_placed", { card: nameOf(e.card) });
    case "mana_paid": return L("log.mana_paid", { sources: listText(e.sources.map(nameOf)) });
    case "extra_source_allowed": return L("log.extra_source_allowed", { by: nameOf(e.by), count: e.count });
    case "demon_salvaged": return L("log.demon_salvaged", { card: nameOf(e.card), owner: P(e.owner) });
    case "deck_peeked": return e.cards ? L("log.deck_peeked.cards", { to: P(e.to), count: e.cards.length, cards: listText(e.cards.map(nameOf)) })
      : L("log.deck_peeked", { to: P(e.to) });
    case "deck_reordered": return L("log.deck_reordered", { by: nameOf(e.by), count: e.count });
    case "deck_revealed": return L(e.taken ? "log.deck_revealed.taken" : "log.deck_revealed", { by: nameOf(e.by), cards: listText(e.cards.map(nameOf)) });
    case "mana_gained": if (e.color === "white") return L("log.mana_gained.drawn", { card: nameOf(e.by), amount: e.amount, ...poolOf(e) });
      return L("log.mana_gained", { color: MANA_COLOR[e.color], ...poolOf(e) });
    case "mana_pool_cleared": return L(e.reason === "cost" ? "log.mana_pool_cleared.cost" : "log.mana_pool_cleared", poolOf(e));
    case "demon_summoned": {
      const p = { by: e.by !== undefined ? nameOf(e.by) : "", card: nameOf(e.card), zone: ZONE[e.zone] };
      if (e.temp) return L("log.demon_summoned.temp", p);
      if (e.from_zone === "trash") return L("log.demon_summoned.trash", p);
      if (e.by !== undefined) return L("log.demon_summoned.fusion", p);
      return L("log.demon_summoned", p);
    }
    case "dice_rolled": return { text: L(e.reroll ? "log.dice_rolled.reroll" : "log.dice_rolled", { value: e.value, by: nameOf(e.by) }), cls: "dice" };
    case "demon_trashed": return L("log.demon_trashed", { demon: nameOf(e.demon), reason: TRASH_REASON[e.reason] || e.reason });
    case "demon_taken": return L("log.demon_taken", { by: nameOf(e.by), from: P(e.from_player), demon: nameOf(e.demon), zone: ZONE[e.zone] });
    case "stat_modified": {
      const f = (v) => (v > 0 ? `+${v}` : `${v}`);
      const parts = listText([e.attack ? t("log.frag.attack", { value: f(e.attack) }) : "", e.hp ? t("log.frag.hp", { value: f(e.hp) }) : ""].filter(Boolean));
      return e.by === e.demon ? L("log.stat_modified.finisher", { demon: nameOf(e.demon), parts })
        : L("log.stat_modified", { demon: nameOf(e.demon), parts, by: nameOf(e.by) });
    }
    case "attack_set": return L("log.attack_set", { demon: nameOf(e.demon), attack: e.attack });
    case "land_set": return L("log.land_set", { by: nameOf(e.by), attr: ATTR[e.attribute] });
    case "effects_expired": return L("log.effects_expired");
    case "hand_revealed": return e.cards ? L("log.hand_revealed.cards", { to: P(e.to), cards: listText(e.cards.map(nameOf)) || t("log.frag.empty") })
      : L("log.hand_revealed", { to: P(e.to) });
    case "cards_retrieved": return L("log.cards_retrieved", { cards: listText(e.cards.map(nameOf)) });
    case "counters_moved": return L("log.counters_moved", { source: nameOf(e.source), count: e.amount / 10, demon: nameOf(e.demon) });
    case "effect_fizzled": return L("log.effect_fizzled", { source: nameOf(e.source) });
    case "seal_flipped": return { text: L("log.seal_flipped", { card: nameOf(e.card), target: e.target !== undefined ? toCard(e.target) : "" }), cls: "seal" };
    case "spell_nullified": return L("log.spell_nullified", { by: nameOf(e.by), card: nameOf(e.card) });
    case "battle_nullified": return L(e.undone ? "log.battle_nullified.undone" : "log.battle_nullified", { by: nameOf(e.by) });
    case "card_played": return e.action === "summon" ? null
      : L("log.card_played", { action: PLAY_ACTION[e.action] || t("log.frag.use"), card: nameOf(e.card) });
    case "mulligan": return L("log.mulligan");
    case "tutorial_retry": return { text: L("log.tutorial_retry", { missing: 20 - e.score }), cls: "turn" };
    case "effect_retargeted": return L("log.effect_retargeted", { source: nameOf(e.source), target: e.target !== undefined ? nameOf(e.target) : P(e.target_player) });
    case "battle_cancelled": return L("log.battle_cancelled");
    case "attack_stopped": return L("log.attack_stopped", { demon: nameOf(e.demon), state: STATE_NAME[e.status] });
    case "finisher_used": return { text: L("log.finisher_used", { demon: nameOf(e.demon) }), cls: "seal" };
    case "demon_harmonized": return L("log.demon_harmonized", { card: nameOf(e.card), demon: nameOf(e.demon), count: e.count });
    case "demon_equipped": return L("log.demon_equipped", { card: nameOf(e.card), controller: P(e.controller), demon: nameOf(e.demon) });
    case "seal_set": return e.replaced ? L("log.seal_set.replaced", { sacrifice: nameOf(e.sacrifice), replaced: nameOf(e.replaced) })
      : L("log.seal_set", { sacrifice: nameOf(e.sacrifice) });
    case "demon_moved": return e.swapped ? L("log.demon_moved.swapped", { demon: nameOf(e.demon), zone: ZONE[e.zone], swapped: nameOf(e.swapped) })
      : L("log.demon_moved", { demon: nameOf(e.demon), zone: ZONE[e.zone] });
    case "attack_declared": return e.target ? L("log.attack_declared", { attacker: nameOf(e.attacker), target: nameOf(e.target) })
      : L("log.attack_declared.direct", { attacker: nameOf(e.attacker) });
    case "damage_dealt": return L("log.damage_dealt", { player: P(e.player), demon: nameOf(e.demon), amount: e.amount, attr: ATTR[e.attribute] || "", total: e.total });
    case "spell_cast": {
      if (e.target !== null && e.target !== undefined) return L("log.spell_cast.card", { target: nameOf(e.target), card: nameOf(e.card) });
      if (e.target_player !== undefined) return L("log.spell_cast.player", { target: P(e.target_player), card: nameOf(e.card) });
      return L("log.spell_cast", { card: nameOf(e.card) });
    }
    case "card_trashed": {
      const p = { player: P(e.player), card: nameOf(e.card) };
      if (e.zone === "play") return L("log.card_trashed.play", p);
      if (e.zone === "equip" || e.zone === "stack") return L("log.card_trashed.equip", { ...p, demon: nameOf(e.demon) });
      return L("log.card_trashed", { ...p, zone: ZONE[e.zone] });
    }
    case "hand_discarded": return L("log.hand_discarded", { count: e.cards.length, cards: listText(e.cards.map(nameOf)) });
    case "deck_discarded": return L("log.deck_discarded", { count: e.cards.length, cards: listText(e.cards.map(nameOf)), by: nameOf(e.by) });
    case "scores_reset": return L("log.scores_reset", { by: nameOf(e.by) });
    case "demon_returned": return e.trashed.length ? L("log.demon_returned.trashed", { demon: nameOf(e.demon), cards: listText(e.trashed.map(nameOf)) })
      : L("log.demon_returned", { demon: nameOf(e.demon) });
    case "demon_to_deck": return e.trashed.length ? L("log.demon_to_deck.trashed", { demon: nameOf(e.demon), cards: listText(e.trashed.map(nameOf)) })
      : L("log.demon_to_deck", { demon: nameOf(e.demon) });
    case "demon_granted": return L(`log.demon_granted.${e.what}`, { demon: nameOf(e.demon), by: nameOf(e.by) });
    case "equip_returned": return L("log.equip_returned", { card: nameOf(e.card), demon: nameOf(e.demon), owner: P(e.owner) });
    case "effect_faint": return L("log.effect_faint", { demon: nameOf(e.demon), by: nameOf(e.by), attr: ATTR[e.attribute] || "" });
    case "damage_nullified": if (e.reason) return L(`log.damage_nullified.${e.reason}`, { demon: nameOf(e.demon), by: nameOf(e.by) });
      return L("log.damage_nullified", { demon: nameOf(e.demon), barrier: attr(e.barrier), by: nameOf(e.by) });
    case "damage_removed": return L("log.damage_removed", { player: P(e.player), demon: nameOf(e.demon), amount: e.amount, total: e.total });
    case "counterattack": return L(e.first ? "log.counterattack.first" : "log.counterattack", { attacker: nameOf(e.attacker) });
    case "attack_nullified": return L("log.attack_nullified", { demon: nameOf(e.demon), barrier: attr(e.barrier), by: nameOf(e.by) });
    case "demon_fainted": return L("log.demon_fainted", { demon: nameOf(e.demon) });
    case "score_gained": return L("log.score_gained", { amount: e.amount, total: e.total });
    case "battle_ended": return null;
    case "game_over": return { text: L("log.game_over", { winner: P(e.winner), reason: WIN_REASON[e.reason] || e.reason }), cls: "turn" };
    case "timed_out": return { text: L("log.timed_out"), cls: "debug" };
    case "debug_edit": return { text: L("log.debug_edit", { text: describeDebug(e) }), cls: "debug" };
    default: return `${e.type} ${JSON.stringify(e)}`;
  }
}

function describeDebug(e) {
  const p = { player: P(e.player) };
  switch (e.op) {
    case "add_to_hand": return t("log.debug.add_to_hand", { ...p, card: nameOfCard(e.card_id) });
    case "add_mana": return t("log.debug.add_mana", { ...p, card: nameOfCard(e.card_id) });
    case "set_score": return t("log.debug.set_score", { ...p, score: e.score });
    case "set_damage": return t("log.debug.set_damage", { ...p, demon: nameOf(e.demon), damage: e.damage });
    case "set_dice": return t("log.debug.set_dice", { values: listText(e.values) });
    default: return e.op;
  }
}

// 連續的 card_trashed(全體送墓)每位魔力戰士合成一行,其餘事件一條一行
function summarizeTrashed(run) {
  const lines = [];
  for (const p of [...new Set(run.map((e) => e.player))]) {
    const mine = run.filter((e) => e.player === p);
    const counts = new Map();
    for (const e of mine) counts.set(nameOf(e.card), (counts.get(nameOf(e.card)) || 0) + 1);
    const kind = mine.every((e) => e.zone === "equip") ? TYPE.equip : mine.every((e) => e.zone !== "equip") ? TYPE.source : t("log.frag.card");
    const detail = listText([...counts].map(([n, k]) => (k > 1 ? t("log.frag.times", { name: n, count: k }) : n)));
    lines.push({ type: "_summary", text: t("log.trashed_summary", { player: P(p), count: mine.length, kind, detail }) });
  }
  return lines;
}

function appendLog(events) {
  const log = $("#log");
  const merged = [];
  for (let i = 0; i < events.length; i++) {
    let j = i;
    while (events[i].type === "card_trashed" && j + 1 < events.length && events[j + 1].type === "card_trashed") j++;
    if (j > i) { merged.push(...summarizeTrashed(events.slice(i, j + 1))); i = j; } else merged.push(events[i]);
  }
  for (const e of merged) {
    const d = e.type === "_summary" ? e.text : describe(e);
    if (!d) continue;
    const item = typeof d === "string" ? { text: d } : d;
    log.append(el("li", { class: item.cls || "" }, item.text));
  }
  log.scrollTop = log.scrollHeight;
}

// ------------------------------------------------------------------ 合法動作

function cmdLabel(c) {
  const target = c.target !== undefined ? demonByUid(c.target) : null;
  switch (c.type) {
    case "place_source": return t("ui.cmd.place_source");
    case "summon": return t("ui.cmd.summon", { zone: ZONE[c.zone] });
    case "harmonize": return t("ui.cmd.harmonize", { target: nameOf(c.target), zone: ZONE[target.zone] });
    case "draw_mana": return t("ui.cmd.draw_mana", { n: cardOf(c.source).source_gain.white });
    case "equip": return target ? t("ui.cmd.equip", { player: P(target.player), target: nameOf(c.target) })
      : t("ui.cmd.equip_trash", { target: nameOf(c.target), zone: ZONE[c.zone] });
    case "set_seal": return t(c.bluff ? "ui.cmd.set_seal_bluff" : "ui.cmd.set_seal");
    case "cast_spell": return target ? t("ui.cmd.use_on", { player: P(target.player), zone: ZONE[target.zone], target: nameOf(c.target) }) : t("ui.cmd.use");
    case "use_magic": {
      const def = faceOf(c.demon);
      const name = c.equip !== undefined ? t("ui.cmd.equip_effect", { equip: nameOf(c.equip) })
        : t("ui.cmd.magic", { magic: magicText(def && def.ability ? def.ability.name : "") });
      if (!target) return name;
      if (c.target === c.demon) return t("ui.cmd.magic_self", { name });
      return t("ui.cmd.magic_on", { name, use: t("ui.cmd.use_on", { player: P(target.player), zone: ZONE[target.zone], target: nameOf(c.target) }) });
    }
    case "swap": {
      if (target.zone === "battle") return t("ui.cmd.to_bench");
      return S.players[target.player].battle ? t("ui.cmd.swap", { demon: nameOf(S.players[target.player].battle.uid) }) : t("ui.cmd.to_battle");
    }
    case "attack": {
      if (c.target !== undefined) return t("ui.cmd.attack_bench", { target: nameOf(c.target) });
      const opp = S.players[1 - S.turn_player];
      return opp.battle ? t("ui.cmd.attack", { target: nameOf(opp.battle.uid) }) : t("ui.cmd.attack_direct");
    }
    default: return c.type;
  }
}

function actionsFor(uid) {
  const own = S.players[S.turn_player];
  if (S.pending) return [];
  const acts = S.legal.filter((c) => {
    if (c.type === "end_turn") return false;
    if (c.type === "use_magic") return c.demon === uid;
    if (c.card === uid || c.source === uid) return true;
    if (c.type === "swap") return c.target === uid;
    if (c.type === "attack") return own.battle && own.battle.uid === uid;
    return false;
  });
  // 不是封魔的手牌也可以蓋在封魔區(虛張聲勢;伺服器的 legal 只列封魔)
  const inHand = Array.isArray(own.hand) && own.hand.some((c) => c.uid === uid);
  if (inHand && S.legal.length && !S.must_place_source && own.mana_up.length + own.mana_down.length
      && !acts.some((c) => c.type === "set_seal")) {
    acts.push({ type: "set_seal", card: uid, player: S.turn_player, bluff: true });
  }
  return acts;
}

function sealSacrificeMenu(cmd, x, y) {
  const own = S.players[S.turn_player];
  const items = [...own.mana_up, ...own.mana_down].map((s) => ({
    label: t(own.mana_up.includes(s) ? "ui.sacrifice.up" : "ui.sacrifice.down", { card: nameOfCard(s.card) }),
    fn: () => { const { bluff, ...rest } = cmd; send({ ...rest, sacrifice: s.uid }); },
  }));
  openMenu(x, y, t("ui.sacrifice.title"), items);
}

// ---- 支付預覽與換支付方式(battle-ui「支付預覽與換支付方式」)。支付方式由伺服器算(快照的 payments,
// 與 legal 一一對應,第一種是預設);這裡只顯示與記住選了哪一種,送出時一律帶 payment。
const PAY_PICK = new Map();     // 支付方式清單(JSON)→ 選的第幾種
const PAY_OPEN = new Set();     // 展開了選項的清單
function clearPayChoice() { PAY_PICK.clear(); PAY_OPEN.clear(); }

function paymentsOf(c) {
  const i = S.legal.indexOf(c);
  return i >= 0 && S.payments ? S.payments[i] : null;
}
const payIndex = (opts) => (opts ? PAY_PICK.get(JSON.stringify(opts)) || 0 : 0);
function withPayment(c, payment) {
  const opts = paymentsOf(c);
  const pay = payment !== undefined ? payment : opts ? opts[payIndex(opts)] : null;
  return pay ? { ...c, payment: pay } : c;
}

// 付完的去處:寶石到下魔力場(down)、天然石(白 2)回手牌(hand)、金幣與水晶進墓地(trash);與引擎的 payment.py 一致
function paidTo(uid) {
  const g = CARDS[UIDS[uid]] && CARDS[UIDS[uid]].source_gain;
  if (!g || !g.white) return "down";
  return g.white === 2 && !g.red && !g.blue ? "hand" : "trash";
}
function sourcesText(uids) {
  const counts = new Map();
  // 固定紅、藍、金幣、其他的順序(不跟著 uid 的順序)
  const rank = (u) => { const g = (CARDS[UIDS[u]] && CARDS[UIDS[u]].source_gain) || {}; return (g.red ? 0 : g.blue ? 1 : 2) + (g.white && g.white < 3 ? 3 : 0); };
  for (const u of [...uids].sort((a, b) => rank(a) - rank(b))) counts.set(UIDS[u], (counts.get(UIDS[u]) || 0) + 1);
  return [...counts].map(([id, n]) => t("ui.pay.count", { card: nameOfCard(id), n })).join(t("ui.pay.sep"));
}
function payText(option) {
  const left = S.players[S.turn_player].mana_up.map((c) => c.uid).filter((u) => !option.includes(u));
  return t("ui.pay.preview", { paid: sourcesText(option), left: left.length ? sourcesText(left) : t("ui.pay.none_left") })
    + ["trash", "hand"].map((to) => [to, option.filter((u) => paidTo(u) === to)]).filter(([, us]) => us.length)
      .map(([to, us]) => t(`ui.pay.to_${to}`, { cards: listText([...new Set(us.map(nameOf))]) })).join("");
}

// 費用全由魔法得到的魔力支付(快照的 payments 是 null,但這個動作本來要付費)
function paidByPool(c) {
  const pool = S.players[S.turn_player].pool;
  if (!pool || !(pool.red || pool.blue || pool.white)) return false;
  const total = (m) => (m ? m.red + m.blue + m.white : 0);
  if (c.type === "harmonize") return true;
  if (["summon", "equip", "cast_spell"].includes(c.type)) return total(CARDS[UIDS[c.card]] && CARDS[UIDS[c.card]].cost) > 0;
  if (c.type === "use_magic" && c.equip === undefined) { const f = faceOf(c.demon); return total(f && f.ability && f.ability.cost) > 0; }
  return false;
}

function payNode(opts, refresh) {
  const key = JSON.stringify(opts), cur = payIndex(opts);
  const node = el("div", { class: "pay", onclick: (e) => e.stopPropagation() }, el("span", {}, payText(opts[cur])));
  if (opts.length < 2) return node;
  const toggle = () => { if (PAY_OPEN.has(key)) PAY_OPEN.delete(key); else PAY_OPEN.add(key); refresh(); };
  node.append(" ", el("button", { class: "pay-change", onclick: (e) => { e.stopPropagation(); toggle(); } }, t("ui.pay.change")));
  if (PAY_OPEN.has(key)) {
    node.append(el("div", { class: "pay-options" }, opts.map((o, i) => el("button", {
      class: i === cur ? "current" : "",
      onclick: (e) => { e.stopPropagation(); PAY_PICK.set(key, i); PAY_OPEN.delete(key); refresh(); },
    }, `${i === cur ? "●" : "○"} ${payText(o)}`))));
  }
  return node;
}

// 費用相同(支付方式清單相同)的動作共用一行預覽,放在最後一個後面
function withPayPreviews(items, refresh) {
  const keyOf = (it) => {
    if (!it.pay) return null;
    const opts = paymentsOf(it.pay);
    return opts ? JSON.stringify(opts) : paidByPool(it.pay) ? "pool" : null;
  };
  const keys = items.map(keyOf);
  const out = [];
  items.forEach((it, i) => {
    out.push(it);
    if (keys[i] === null || keys.indexOf(keys[i], i + 1) !== -1) return;
    out.push({ node: keys[i] === "pool" ? el("div", { class: "pay" }, t("ui.pay.pool")) : payNode(paymentsOf(it.pay), refresh) });
  });
  return out;
}

// 有對象的魔法與降魔:選單只列一項,選了之後到畫面上點對象(使用者要求)。
// 對象欄位依序比對:target(仲魔 / 魔源 / 魔裝)或 target_player(魔力戰士),再來 attack_target。
const PICK_TYPES = new Set(["use_magic", "cast_spell", "rank_up"]);
const PICK_KEYS = ["target", "target_player", "attack_target"];
const pickKeys = (c) => PICK_KEYS.filter((k) => c[k] !== undefined);

function pickLabel(c) {
  if (c.type === "choose") return S.pending.kind === "seal" ? t("ui.pick.flip_seal", { card: nameOf(S.pending.seal) }) : promptText(S.pending.reason, "ui.pick.choose");
  if (c.type === "use_magic") {
    const def = faceOf(c.demon);
    if (c.equip !== undefined) return t("ui.pick.equip_effect", { equip: nameOf(c.equip) });
    return t("ui.pick.magic", { magic: magicText(def && def.ability ? def.ability.name : "") });
  }
  return t(c.type === "rank_up" ? "ui.cmd.rank_up" : "ui.cmd.use");
}

function menuItems(acts, x, y, refresh) {
  const items = [];
  const groups = new Map();
  const necroma = acts.filter((c) => c.type === "equip" && c.zone !== undefined);
  if (necroma.length) items.push({ label: t("ui.cmd.necroma"), fn: () => necromaMenu(necroma.map((c) => withPayment(c))), pay: necroma[0] });
  for (const c of acts) {
    if (necroma.includes(c)) continue;
    if (PICK_TYPES.has(c.type) && pickKeys(c).length) {
      const key = `${c.type}:${c.demon ?? c.card}:${c.equip ?? ""}`;
      if (!groups.has(key)) {
        const g = { label: pickLabel(c), cmds: [], step: 0 };
        groups.set(key, g);
        items.push({ label: g.label, fn: () => { g.payIndex = payIndex(paymentsOf(c)); startPicking(g); }, pay: c });
      }
      groups.get(key).cmds.push(c);
    } else {
      items.push({ label: cmdLabel(c), fn: () => (c.type === "set_seal" ? sealSacrificeMenu(c, x, y) : send(withPayment(c))),
        extra: c.type === "attack" ? forecastNode(c) : null, pay: c });
    }
  }
  return withPayPreviews(items, refresh);
}

// ------------------------------------------------------------------ 操作提示(快照的 blocked 與 forecasts)

const BLOCKED_LABEL = {
  place_source: "ui.cmd.place_source", summon: "ui.blocked.summon", harmonize: "ui.blocked.harmonize", rank_up: "ui.blocked.rank_up", equip: "ui.blocked.equip",
  cast_spell: "ui.cmd.use", set_seal: "ui.cmd.set_seal", attack: "ui.blocked.attack",
};

// 這張卡現在不能做的動作:選單裡灰色的項目
function blockedItems(uid) {
  return S.blocked.filter((b) => b.card === uid || b.demon === uid).map((b) => {
    const label = b.action !== "use_magic" ? t(BLOCKED_LABEL[b.action])
      : b.equip !== undefined ? t("ui.pick.equip_effect", { equip: nameOf(b.equip) })
        : t("ui.pick.magic", { magic: magicText(faceOf(uid).ability.name) });
    return { label, why: b.code === "payment.insufficient" ? t("ui.blocked.no_mana") : errorMessage(b) };
  });
}

// 一次攻擊的預測:[文字, 樣式]
function forecastLines(f) {
  const span = ([lo, hi]) => (lo === hi ? `${lo}` : `${lo}–${hi}`);
  const lines = [];
  const damage = (key, range, barrier) => lines.push([barrier
    ? t(`${key}_barrier`, { n: span(range), attr: ATTR[barrier] }) : t(key, { n: span(range) }), ""]);
  if (f.defender === null) lines.push([t("ui.forecast.direct", { n: span(f.gain) }), "good"]);
  else {
    damage("ui.forecast.damage", f.damage, f.barrier);
    if (f.faints !== "no") lines.push([t(f.faints === "yes" ? "ui.forecast.faint" : "ui.forecast.faint_maybe", { n: f.gain[1] }), "good"]);
    if (f.counter === "no") lines.push([t("ui.forecast.no_counter"), ""]);
    else damage("ui.forecast.counter", f.counter_damage, f.counter_barrier);
    if (f.own_faints !== "no") lines.push([t(f.own_faints === "yes" ? "ui.forecast.own_faint" : "ui.forecast.own_faint_maybe", { n: f.loss[1] }), "bad"]);
  }
  if (f.win !== "no") lines.push([t(f.win === "yes" ? "ui.forecast.win" : "ui.forecast.win_maybe"), "good strong"]);
  if (f.lose !== "no") lines.push([t(f.lose === "yes" ? "ui.forecast.lose" : "ui.forecast.lose_maybe"), "bad strong"]);
  if (f.dice) lines.push([t("ui.forecast.note_dice"), "note"]);
  if (f.choice) lines.push([t("ui.forecast.note_choice"), "note"]);
  if (f.seal) lines.push([t("ui.forecast.note_seal"), "note"]);
  return lines;
}

function forecastNode(cmd) {
  const f = S.forecasts.find((x) => x.target === (cmd.target ?? null));
  return f ? el("div", { class: "forecast" }, forecastLines(f).map(([text, cls]) => el("div", { class: cls }, text))) : null;
}

function startPicking(group) {
  closeMenu();
  picking = group;
  render();
}

function endPicking() {
  if (!picking) return;
  picking = null;
  render();
}

// 目前這一步要比對的欄位(同一組指令的欄位結構相同)
function pickingKey() {
  return picking ? pickKeys(picking.cmds[0])[picking.step] : null;
}

// 對象是封魔區的降魔(魔力探知機、デビゲノム):點封魔區,不是點魔力戰士
function pickingSeal() {
  const c = picking.cmds[0];
  return pickingKey() === "target_player" && c.type === "cast_spell" && !!cardOf(c.card).targets_seal;
}

// 選擇對象的提示條(battle-ui「選擇對象的提示」):來源 + 要選的種類;等待中的選擇標明被問的玩家、不能取消
function pickWhat() {
  const key = pickingKey();
  if (key === "target_player") return pickingSeal() ? "seal" : "player";
  if (key === "attack_target") return "attack";
  const kinds = new Set(picking.cmds.map((c) => {
    const v = c[key];
    if (demonByUid(v)) return "demon";
    if (S.players.some((ps) => [...ps.mana_up, ...ps.mana_down].some((m) => m.uid === v))) return "source";
    return "equip";
  }));
  return kinds.size === 1 ? [...kinds][0] : "any";
}

function pickSource() {
  const c = picking.cmds[0];
  if (c.type === "cast_spell" || c.type === "rank_up") return nameOf(c.card);
  if (c.type === "use_magic") {
    if (c.equip !== undefined) return nameOf(c.equip);
    const def = faceOf(c.demon);
    return magicText(def && def.ability ? def.ability.name : "");
  }
  return picking.label;
}

function renderPickBanner() {
  const banner = $("#pick-banner");
  const on = !!(S && picking && pickingKey() && S.phase !== "game_over");
  $("#board").classList.toggle("picking", on);
  banner.hidden = !on;
  if (!on) return;
  const args = { source: pickSource(), what: t(`ui.pick.one.${pickWhat()}`) };
  const text = S.pending ? t("ui.pick.banner_wait", { ...args, player: P(S.pending.player) }) : t("ui.pick.banner", args);
  banner.replaceChildren(el("strong", {}, text),
    ...(S.pending ? [] : [el("span", { class: "cancel-hint" }, t("ui.pick.cancel_hint")),
      el("button", { onclick: (e) => { e.stopPropagation(); endPicking(); } }, t("ui.cancel"))]));
  placePickBanner();
}

// 放在頂列(與教學面板,如果釘在上方)的下面
function placePickBanner() {
  const banner = $("#pick-banner");
  if (banner.hidden) return;
  let top = $("#topbar").getBoundingClientRect().bottom;
  const tut = $("#tutorial");
  if (!tut.hidden) {                               // 窄畫面的教學面板釘在頂列下、橫跨畫面中央時排在它下面(寬畫面在右側欄,不用)
    const r = tut.getBoundingClientRect(), mid = window.innerWidth / 2;
    if (r.top <= top + 16 && r.bottom > top && r.left < mid && r.right > mid) top = r.bottom;
  }
  banner.style.top = `${Math.round(top + 6)}px`;
}

// 點了一個對象:縮小候選,只剩一個指令時送出
function pickValue(value) {
  const key = pickingKey();
  const left = picking.cmds.filter((c) => c[key] === value);
  if (!left.length) { if (!S.pending) endPicking(); return; }
  if (left.length === 1) {
    const opts = paymentsOf(left[0]);
    const payment = opts ? opts[Math.min(picking.payIndex || 0, opts.length - 1)] : null;
    endPicking(); send(withPayment(left[0], payment)); return;
  }
  picking = { ...picking, cmds: left, step: picking.step + 1 };
  render();
}

function markTargets() {
  const key = pickingKey();
  if (!key) return;
  for (const c of picking.cmds) {
    const v = c[key];
    const node = key === "target_player" ? document.querySelector(pickingSeal() ? `#side-${v} .seal .slot-frame` : `#side-${v} .mat-info`)
      : document.querySelector(`#board .demon[data-uid="${v}"], #board .card[data-uid="${v}"]`);
    if (node) node.classList.add("targetable");
  }
}

function onCardClick(uid, ev) {
  ev.stopPropagation();
  if (picking) {                                   // 選擇對象中:點對象就縮小候選,點其他地方取消
    const sealOf = S.players.findIndex((ps) => ps.seal && ps.seal.uid === uid);
    if (pickingKey() !== "target_player") pickValue(uid);
    else if (pickingSeal() && sealOf >= 0) pickValue(sealOf);
    else endPicking();
    return;
  }
  selected = uid;
  showDetail(uid);
  renderBoard();
  if (!$("#debug").hidden) renderDebug();
  // 指令處理中(BUSY)盤面還是舊的快照,選單的動作與支付預覽會過時:只看資料,不開選單
  if (BUSY) { closeMenu(); return; }
  const acts = actionsFor(uid);
  const { clientX: x, clientY: y } = ev;
  clearPayChoice();
  // 面板在盤面下方時(手機)右側的資料看不到:沒有動作就直接放大,有動作就在選單加「查看卡片」
  const face = panelBelow() ? faceOf(uid) : null;
  const build = () => {
    const items = [...menuItems(acts, x, y, show), ...blockedItems(uid)];
    if (face && items.length) items.push({ label: t("ui.view_card"), fn: () => { closeMenu(); zoomCard(face.id); } });
    return items;
  };
  const show = () => openMenu(x, y, nameOf(uid), build());   // 換支付方式後重畫選單
  const items = build();
  if (face && !items.length) { closeMenu(); zoomCard(face.id); return; }
  if (!items.length) { closeMenu(); return; }
  show();
}

/* 指令送出後到盤面更新完為止是 BUSY,期間不再送其他指令:對 NPC 時伺服器會連 NPC 的回合一起算完才回應,
 * 這時多送的「結束回合」會排隊到自己的下一個回合才執行。線上房只鎖到回應為止,而且不擋 choose(推送可能先到)。 */
let BUSY = false;
let END_TURN_READY = 0;               // 這個時間(performance.now)之前「結束回合」不可按
const END_TURN_DELAY_MS = 1000;       // 新回合開始後的緩衝,避免連點跳過演出時誤按

function refreshEndTurn() {
  if (!S) return;
  const wait = END_TURN_READY - performance.now();
  $("#end-turn").disabled = BUSY || wait > 0 || !S.legal.some((c) => c.type === "end_turn");
  if (wait > 0) setTimeout(refreshEndTurn, wait + 10);
}

function setBusy(on) {
  BUSY = on;
  refreshEndTurn();
  if (on) setTimeout(() => { if (BUSY) $("#hint").textContent = t("ui.hint.busy"); }, 300);
  else if (S) renderHint();
  renderTutorial();
}

async function send(cmd) {
  if (BUSY && !(online() && cmd.type === "choose")) return;
  if (!tutorialAllows(cmd)) return;
  closeMenu();
  const { player, ...command } = cmd;
  setBusy(true);
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/commands`, { command }, tokenFor(player));
    if (online()) {                                   // 線上房的更新由推送連線送來;連線斷著時才直接用回應
      if (!WS || WS.readyState !== WebSocket.OPEN) onPush({ type: "update", ...data });
      return;
    }
    // 一個回應可能含好幾段(自己的指令,加上 NPC 接著做的每個行動):逐段演出並更新盤面
    for (const step of data.steps || [data]) await applyUpdate(step.state, step.events, true);
    noteTutorialRetry((data.steps || [data]).flatMap((step) => step.events));
  } catch (err) {
    toast(errorText(err));
  } finally {
    setBusy(false);
  }
}

// ------------------------------------------------------------------ 等待中的選擇(pending)

let chosen = new Set();     // 「選卡」時已勾選的 uid

function choose(fields) {
  return send({ type: "choose", player: S.pending.player, ...fields });
}

// 選擇面板上「看到的牌堆的卡」:點了看資料,或做指定的事
function shownCard(uid, onclick = () => (panelBelow() ? zoomCard(UIDS[uid]) : showDetail(uid))) {
  const n = cardImg(UIDS[uid]);
  n.dataset.choice = uid;
  n.addEventListener("click", (e) => { e.stopPropagation(); onclick(); });
  return n;
}

/* 依 pending 的種類在盤面下方顯示選擇面板(見 battle-ui design「等待中的選擇」)。
 * 選仲魔 / 封魔的對象沿用盤面上的點選(picking);其他種類在面板上選。 */
function renderPrompt() {
  const box = $("#prompt");
  const p = S.pending;
  if (!p || S.phase === "game_over" || p.kind === "wait") {
    box.hidden = true;
    if (p && p.kind === "wait") { box.hidden = false; box.replaceChildren(el("span", {}, t("prompt.wait", { player: P(p.player) }))); }
    return;
  }
  const who = el("span", { class: "who" }, P(p.player));
  const btn = (label, fn, cls = "") => el("button", { class: cls, onclick: (e) => { e.stopPropagation(); fn(); } }, label);
  const parts = [who];
  const targeted = S.legal.filter((c) => c.target !== undefined);
  const pick = () => startPicking({ label: pickLabel(S.legal[0]), cmds: targeted, step: 0 });
  if (p.kind === "seal") {
    const needTarget = p.selections.some((s) => s.target !== undefined);
    const info = p.info || {};
    const when = p.trigger === "dice" ? t("prompt.when.dice", { player: P(info.player), value: info.value, by: nameOf(info.by) })
      : info.after_battle ? t("prompt.when.after_battle")
      : info.card !== undefined && PLAY_ACTION[info.action] ? t("prompt.when.played", { action: PLAY_ACTION[info.action], card: nameOf(info.card) })
      : TRIGGER[p.trigger] || p.trigger;
    const seal = el("b", {}, nameOf(p.seal));
    if (!p.selections.length) {       // 這個時機不能翻開(線上房照樣詢問,對手看不出來):只能回答不翻開
      parts.push(el("span", {}, tNodes("prompt.seal_locked", { when, card: seal })),
        btn(t("prompt.no_flip"), () => choose({ use: false }), "primary"), el("span", { class: "auto-pass-count" }, autoPassText()));
    } else {
      parts.push(el("span", {}, tNodes("prompt.seal_ask", { when, card: seal })),
        btn(t(needTarget ? "prompt.flip_target" : "prompt.flip"), () => (needTarget ? pick() : choose({ use: true })), "primary"),
        btn(t("prompt.no_flip"), () => choose({ use: false })));
    }
  } else if (p.kind === "retarget") {
    parts.push(el("span", {}, tNodes("prompt.retarget", { source: el("b", {}, nameOf(p.source)), text: promptText(p.reason, "prompt.retarget_default") })),
      btn(t("prompt.pick_new_target"), pick, "primary"), btn(t("prompt.give_up"), () => choose({ use: false })));
  } else if (p.kind === "option" && p.reason === "peek_trash") {
    parts.push(el("span", {}, t("prompt.peek_trash", { player: P(p.deck) })), el("div", { class: "prompt-cards" }, p.cards.map((uid) => shownCard(uid))),
      btn(t("prompt.peek_keep"), () => choose({ option: "keep" }), "primary"),
      btn(t("prompt.peek_discard"), () => choose({ option: "trash" })));
  } else if (p.kind === "order") {
    const order = [...chosen];        // 點選的順序就是從上到下的順序
    const toggle = (uid) => { if (!chosen.delete(uid)) chosen.add(uid); showDetail(uid); renderPrompt(); };
    parts.push(el("span", {}, t("prompt.order", { player: P(p.deck) })),
      el("div", { class: "prompt-cards order" }, p.cards.map((uid) => {
        const n = shownCard(uid, () => toggle(uid)), i = order.indexOf(uid);
        if (i >= 0) { n.classList.add("selected"); n.append(el("span", { class: "order-no" }, i ? String(i + 1) : t("prompt.order_top"))); }
        return n;
      })),
      el("button", { class: "primary", disabled: order.length === p.cards.length ? null : "",
        onclick: (e) => { e.stopPropagation(); choose({ order }); } }, t("prompt.confirm")),
      btn(t("prompt.order_keep"), () => choose({ order: [...p.cards] })));
  } else if (p.kind === "option") {
    parts.push(el("span", {}, t("prompt.mulligan")),
      btn(t("prompt.redraw"), () => choose({ option: "redraw" }), "primary"), btn(t("prompt.keep"), () => choose({ option: "keep" })));
  } else if (p.kind === "player") {
    parts.push(el("span", {}, promptText(p.reason, "prompt.default.player")),
      p.candidates.map((t) => btn(P(t), () => choose({ target_player: t }))));
  } else if (p.kind === "count") {
    const text = p.reason === "mill_more" ? t("prompt.reason.mill_more", { total: p.total }) : promptText(p.reason, "prompt.default.count");
    parts.push(el("span", {}, p.demon ? t("prompt.count_demon", { text, demon: nameOf(p.demon) }) : text));
    for (let n = p.min; n <= p.max; n++) parts.push(btn(String(n), () => choose({ count: n })));
  } else if (p.kind === "zone") {
    parts.push(el("span", {}, promptText(p.reason, "prompt.default.zone")), p.options.map((z) => btn(ZONE[z], () => choose({ zone: z }))));
  } else if (p.kind === "demon") {
    parts.push(el("span", {}, promptText(p.reason, "prompt.default.demon")), btn(t("prompt.pick_on_board"), pick, "primary"));
  } else {      // cards
    const range = p.min === p.max ? t("prompt.range_one", { n: p.min }) : t("prompt.range", { min: p.min, max: p.max });
    const key = (list) => [...list].sort((a, b) => a - b).join(",");
    const ok = chosen.size >= p.min && chosen.size <= p.max
      && (!p.combos || p.combos.some((c) => key(c) === key(chosen)));     // 合體:只有叫得出仲魔的組合可以選
    const hint = p.reason === "fusion_materials" && p.min === 0 ? t("prompt.no_fusion_hint") : "";
    const text = p.reason === "salvage" ? t("prompt.reason.salvage", { card: nameOf(p.card) }) : promptText(p.reason, "prompt.default.cards");
    parts.push(el("span", {}, t("prompt.cards", { text, range, count: chosen.size, hint })),
      el("div", { class: "prompt-cards" }, p.candidates.map((uid) => {
        const n = cardImg(UIDS[uid], chosen.has(uid) ? "selected" : "");
        n.dataset.choice = uid;
        n.addEventListener("click", (e) => {
          e.stopPropagation();
          if (chosen.has(uid)) chosen.delete(uid);
          else { if (p.max === 1) chosen.clear(); chosen.add(uid); }
          showDetail(uid);
          renderPrompt();
        });
        return n;
      })),
      el("button", { class: "primary", disabled: ok ? null : "", onclick: (e) => { e.stopPropagation(); choose({ cards: [...chosen] }); } }, t("prompt.confirm")),
      p.reason === "salvage" ? btn(t("prompt.no_salvage"), () => choose({ cards: [] })) : []);
  }
  box.hidden = false;
  box.replaceChildren(...parts.flat());
}

/* 自動 pass(battle-ui「封魔的自動 pass」):蓋著的卡在這個時機不能翻開時(pending.kind 為 seal、selections 是空的),
 * 倒數 3 秒自動回答不翻開。開關記在瀏覽器,預設開;render 在演出播完後才呼叫,所以倒數從演出結束開始。
 * 對話框(卡片詳情、放大、墓地)或選單開著時歸零,關閉後重新倒數。 */
const AUTO_PASS_KEY = "dc-seal-auto-pass";
const AUTO_PASS_MS = 3000;
let AUTO_PASS = null;       // { pending, elapsed, timer }:pending 是倒數所屬的那一次詢問(同一個物件才算同一次)
let AUTO_PASSED = null;     // 已經自動回答過的那一次詢問:更新還沒回來之前不重複送出

function autoPassOn() {
  try { return localStorage.getItem(AUTO_PASS_KEY) !== "off"; } catch (_) { return true; }
}

function autoPassTarget() {
  const p = S && S.phase !== "game_over" ? S.pending : null;
  return p && p.kind === "seal" && !p.selections.length && online() && p.player === ME() ? p : null;
}

function autoPassText() {
  if (!AUTO_PASS || AUTO_PASS.pending !== S.pending) return "";
  return t("prompt.auto_pass", { n: Math.max(1, Math.ceil((AUTO_PASS_MS - AUTO_PASS.elapsed) / 1000)) });
}

function cancelAutoPass() {
  if (AUTO_PASS) clearInterval(AUTO_PASS.timer);
  AUTO_PASS = null;
}

function scheduleAutoPass() {
  const target = autoPassOn() ? autoPassTarget() : null;
  if (!target || target === AUTO_PASSED) { cancelAutoPass(); return; }
  if (AUTO_PASS && AUTO_PASS.pending === target) return;        // 同一次詢問:倒數照舊
  cancelAutoPass();
  const state = { pending: target, elapsed: 0, timer: null };
  AUTO_PASS = state;
  state.timer = setInterval(() => {
    if (AUTO_PASS !== state) { clearInterval(state.timer); return; }
    if (autoPassTarget() !== state.pending || !autoPassOn()) { cancelAutoPass(); return; }
    if (!$("#modal").hidden || !$("#menu").hidden) state.elapsed = 0;     // 查看卡片時暫停,關閉後重新倒數
    else state.elapsed += 100;
    const label = document.querySelector("#prompt .auto-pass-count");
    if (label) label.textContent = autoPassText();
    if (state.elapsed < AUTO_PASS_MS) return;
    cancelAutoPass();
    AUTO_PASSED = state.pending;
    choose({ use: false });
  }, 100);
}

// ネクロマ:從墓地選一隻仲魔與要放的區域
function necromaMenu(cmds) {
  closeMenu();
  const targets = [...new Set(cmds.map((c) => c.target))];
  openModal(el("h3", {}, t("ui.necroma.title")),
    el("div", { class: "grid" }, targets.map((uid) => {
      const n = cardImg(UIDS[uid]);
      n.addEventListener("click", () => {
        const mine = cmds.filter((c) => c.target === uid);
        openModal(el("h3", {}, t("ui.necroma.where", { card: nameOf(uid) })),
          el("p", {}, mine.map((c) => el("button", { class: "primary", onclick: () => { closeModal(); send(c); } }, ZONE[c.zone])), " ",
            el("button", { onclick: closeModal }, t("ui.cancel"))));
      });
      return n;
    })),
    el("p", {}, el("button", { onclick: closeModal }, t("ui.cancel"))));
}

// ------------------------------------------------------------------ 浮動選單、提示、對話框

function openMenu(x, y, title, items) {
  const menu = $("#menu");
  menu.replaceChildren(el("div", { class: "title" }, title),
    ...items.flatMap((it) => (it.node ? [it.node] : it.why
      ? [el("div", { class: "blocked", "aria-disabled": "true", onclick: (e) => e.stopPropagation() }, it.label, el("span", { class: "why" }, it.why))]
      : [el("button", { onclick: (e) => { e.stopPropagation(); it.fn(); } }, it.label), it.extra].filter(Boolean))));
  menu.hidden = false;
  const w = menu.offsetWidth, h = menu.offsetHeight;
  menu.style.left = `${Math.min(x, window.innerWidth - w - 8)}px`;
  menu.style.top = `${Math.min(y, window.innerHeight - h - 8)}px`;
}
function closeMenu() { $("#menu").hidden = true; clearPayChoice(); }

let toastTimer = null;
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 3500);
}

function openModal(...content) {
  $("#modal-body").replaceChildren(...content.filter((c) => c !== null && c !== undefined));
  $("#modal").classList.remove("zoom");
  $("#modal").hidden = false;
}
function closeModal() { $("#modal").hidden = true; $("#modal").classList.remove("zoom"); }

// ------------------------------------------------------------------ 卡片元件

function cardImg(cardId, extraClass = "") {
  const def = CARDS[cardId];
  const node = el("div", { class: `card ${extraClass}`, title: def ? cardTitle(def) : cardId });
  const img = el("img", { src: `/assets/cards/${cardId}.webp`, alt: def ? cardName(def) : cardId, loading: "lazy" });
  img.addEventListener("error", () => img.replaceWith(el("div", { class: "fallback" }, def ? cardName(def) : cardId)));
  node.append(img);
  return node;
}

function cardNode(c) {
  const node = cardImg(c.card);
  node.dataset.uid = c.uid;
  if (actionsFor(c.uid).length) node.classList.add("playable");
  if (selected === c.uid) node.classList.add("selected");
  node.addEventListener("click", (ev) => onCardClick(c.uid, ev));
  return node;
}

// 看得到內容的封魔:蓋著,所以顯示卡背,角落以小圓圖提示是哪一張
function sealNode(c) {
  const back = el("div", { class: `card back${selected === c.uid ? " selected" : ""}`, title: cardTitle(CARDS[c.card]), "data-uid": c.uid,
    onclick: (ev) => onCardClick(c.uid, ev) });
  return [back, cardImg(c.card, "mini-card seal-hint")];
}

function demonNode(d) {
  const node = cardImg(d.cards[d.cards.length - 1]);      // 最上面那張
  if (actionsFor(d.uid).length) node.classList.add("playable");
  if (selected === d.uid) node.classList.add("selected");
  node.addEventListener("click", (ev) => onCardClick(d.uid, ev));
  const badges = [];
  if (d.cards.length > 1) badges.push(el("span", { class: "badge" }, t("ui.badge.harmonize", { n: d.cards.length })));
  if (STATUS[d.status]) badges.push(el("span", { class: "badge status" }, STATUS[d.status]));
  for (const a of d.barriers) badges.push(el("span", { class: "badge" }, t("ui.badge.barrier", { attr: ATTR[a] })));
  if (d.finisher) badges.push(el("span", { class: "badge" }, t("ui.badge.finisher")));
  if (d.guard) badges.push(el("span", { class: "badge guard" }, t("ui.badge.guard")));
  if (d.temp) badges.push(el("span", { class: "badge status" }, t("ui.badge.temp")));
  const holder = demonByUid(d.uid);
  if (holder && d.owner !== holder.player) badges.push(el("span", { class: "badge status" }, t("ui.badge.owner", { player: P(d.owner) })));
  // 固定大小的格:左邊卡圖(旋轉時也放得下)與傷害標示,右邊預留魔裝欄
  return el("div", { class: `demon ${d.status}`, "data-uid": d.uid },
    el("div", { class: "art" }, node, damageTokens(d.damage)),
    el("div", { class: "equips" }, d.equips.map(equipNode)),
    el("div", { class: "stats" }, statsNodes(d, d.damage)),
    el("div", { class: "badges" }, badges));
}

// 攻擊力 / HP 一行:受傷時 HP 寫「剩餘/上限」,剩餘值標紅(anim.js 的 patchStats 也用)
function statsNodes(d, damage) {
  const mark = "\u0001";
  const [before, after] = t("ui.stats", { attack: d.attack, hp: mark }).split(mark);
  const hp = damage ? [el("span", { class: "dmg" }, String(d.hp - damage)), t("ui.stats_hp_max", { max: d.hp })] : [String(d.hp)];
  return [before, ...hp, after ?? "", t("ui.stats_score", { n: d.score })];
}

// 傷害標示:一個 = 10 點(card-effects 的 Project Decision);不是 10 的倍數時(只有金手指會)無條件進位
const TOKEN_MAX = 6;
function damageTokens(damage) {
  const n = Math.ceil(damage / 10);
  const box = el("div", { class: "dmg-tokens", title: n ? t("ui.tokens_title", { n, damage }) : null });
  if (n > TOKEN_MAX) box.append(el("span", { class: "token" }), el("span", { class: "token-count" }, `×${n}`));
  else for (let i = 0; i < n; i++) box.append(el("span", { class: "token" }));
  return box;
}


function modText(def) {
  const f = (v) => (v > 0 ? `+${v}` : `${v}`);
  const parts = [];
  if (def.attack_mod) parts.push(t("ui.mod.attack", { v: f(def.attack_mod) }));
  if (def.hp_mod) parts.push(t("ui.mod.hp", { v: f(def.hp_mod) }));
  return parts.join("\n");
}

// 魔裝:仲魔下方的小卡圖,標出加減值;點選看詳細
function equipNode(e) {
  const node = cardNode(e);
  node.classList.add("mini-card");
  const def = CARDS[e.card];
  const mods = def ? modText(def) : "";
  node.title = `${def ? cardName(def) : e.card}${mods ? t("ui.paren", { text: mods }) : ""}`;
  return el("div", { class: "equip-item" }, node, mods ? el("span", { class: "mod" }, mods) : null);
}

// 魔力場的魔源:小卡圖;點選看詳細
function sourceChip(c) {
  const node = cardNode(c);
  node.classList.add("mini-card");
  return node;
}

// ------------------------------------------------------------------ 盤面

// 場地墊(見 battle-ui design「盤面配置」):玩家 1 的墊在下,玩家 2 的墊旋轉 180° 在上。
// 旋轉只靠 CSS 的 grid-template-areas 對調與卡圖倒置,DOM 結構兩邊相同。
function renderSide(p) {
  const ps = S.players[p];
  const mat = $(`#side-${p}`);
  mat.classList.toggle("active", S.phase !== "game_over" && S.turn_player === p);

  const info = el("div", { class: "mat-info", onclick: (ev) => onPlayerClick(p, ev) },
    el("span", { class: "name" }, P(p), S.first_player === p ? t("ui.first_mark") : ""),
    el("span", { class: "score", "data-anchor": `score-${p}` }, t("ui.score", { score: ps.score })));

  let sealCard = null;
  if (ps.seal) sealCard = ps.seal.hidden ? el("div", { class: "card back", title: t("ui.mat.seal_hidden") }) : sealNode(ps.seal);
  const seal = el("div", { class: "area seal" },
    el("div", { class: "slot-frame landscape", "data-anchor": `seal-${p}`, onclick: (ev) => onSealClick(p, ev) }, sealCard || el("span", { class: "mat-label" }, t("ui.mat.seal"))));

  const battle = el("div", { class: "area battle" },
    el("div", { class: "slot" }, ps.battle ? demonNode(ps.battle) : el("span", { class: "mat-label" }, t("ui.mat.battle"))));
  const bench = el("div", { class: "area bench" },
    el("div", { class: "bench-slots" }, Array.from({ length: Math.max(2, ps.bench.length) }, (_, i) => i).map((i) => el("div", { class: "slot" }, ps.bench[i] ? demonNode(ps.bench[i]) : null))),
    el("span", { class: "mat-label caption" }, t("ui.mat.bench")));

  const manaZone = (key, label, list) => el("div", { class: `area mana ${key}` },
    el("div", { class: "mana-frame" },
      el("div", { class: "mat-label" }, label),
      el("div", { class: "mana-cards", "data-anchor": `${key}-${p}` }, list.map(sourceChip))));
  const pool = (ps.pool && (ps.pool.red || ps.pool.blue || ps.pool.white) ? t("ui.mat.pool", poolOf(ps.pool)) : "")
    + (ps.extra_sources ? t("ui.mat.extra_sources", { n: ps.extra_sources }) : "");
  const up = manaZone("mana-up", t("ui.mat.mana_up", { summary: manaSummary(ps.mana_up), pool }), ps.mana_up);
  const down = manaZone("mana-down", t("ui.mat.mana_down", { n: ps.mana_down.length }), ps.mana_down);
  down.append(el("span", { class: "cycle", title: t("ui.mat.cycle") }, "⟲"));

  // 看得到牌組表(自己的,或本機房的雙方)時牌堆可以點開
  const deckTitle = t(ps.deck_list ? "ui.mat.deck_view_title" : "ui.mat.deck_title", { n: ps.deck_count });
  const deck = el("div", { class: "area deck" },
    el("div", ps.deck_list ? { class: "slot-frame viewable", title: deckTitle, onclick: () => showDeckList(p) } : { class: "slot-frame" },
      ps.deck_count ? el("div", { class: "card back deck-pile", "data-anchor": `deck-${p}`, title: deckTitle })
        : el("div", { class: "deck-pile empty", "data-anchor": `deck-${p}` })),
    el("span", { class: "mat-label caption" }, t("ui.mat.deck", { n: ps.deck_count })));
  const top = ps.trash[ps.trash.length - 1];
  const trashTop = top ? cardImg(top.card) : null;
  const trash = el("div", { class: "area trash" },
    el("div", { class: "slot-frame", "data-anchor": `trash-${p}`, title: t("ui.mat.trash_title"), onclick: () => showTrash(p) }, trashTop),
    el("span", { class: "mat-label caption" }, t("ui.mat.trash", { n: ps.trash.length })));

  mat.replaceChildren(info, seal, battle, bench, up, down, deck, trash);

  const handCards = Array.isArray(ps.hand) ? ps.hand.map(cardNode)
    : Array.from({ length: ps.hand.count }, () => el("div", { class: "card back" }));
  $(`#hand-row-${p}`).replaceChildren(
    el("span", { class: "hand-label" }, t("ui.mat.hand", { player: P(p), n: handCards.length })),
    el("div", { class: "hand-cards", "data-anchor": `hand-${p}` }, handCards));
}

// 點墊上的得點區:選擇魔力戰士為對象時使用
function onPlayerClick(p, ev) {
  if (!picking) return;
  ev.stopPropagation();
  if (pickingKey() === "target_player" && !pickingSeal()) pickValue(p);
  else endPicking();
}

// 點封魔區(看不到內容的卡背):選擇封魔為對象時使用
function onSealClick(p, ev) {
  if (!picking || !pickingSeal()) return;
  ev.stopPropagation();
  pickValue(p);
}

/* 盤面依視窗縮放:整個 #board 等比縮放(CSS zoom)。量到的位置(getBoundingClientRect)是縮放後畫面上的;
 * 寫回盤面內的樣式時要除以 BOARD_ZOOM(見 positionRing、anim.js)。
 * 橫式:放不下時縮小,0.75–1。直式(高 > 寬,墊改成三欄,見 style.css):放大或縮小到剛好放進可用空間,下限 0.6;
 * 盤面旁放得下右側面板(PANEL_MIN_W)就放在右側(#game.side-panel),否則面板在盤面下方。
 * 面板不在盤面旁時(#game.narrow,含橫式 1000px 以下)點卡改開放大檢視,頂列的次要按鈕收進「⋯」。 */
const BOARD_ZOOM_MIN = 0.75, BOARD_ZOOM_MIN_PORTRAIT = 0.6, PANEL_MIN_W = 280;
let BOARD_ZOOM = 1;

const isPortrait = () => window.innerHeight > window.innerWidth;
const panelBelow = () => $("#game").classList.contains("narrow");

function fitBoard() {
  const game = $("#game"), board = $("#board"), table = $(".table");
  if (!board || !table || game.hidden) return;
  const portrait = isPortrait();
  const layout = $("#layout"), px = (v) => parseFloat(v) || 0;
  const measure = () => {
    const rect = board.getBoundingClientRect(), cs = getComputedStyle(layout);
    return {
      rect, cs,
      naturalH: rect.height / BOARD_ZOOM, naturalW: table.getBoundingClientRect().width / BOARD_ZOOM,
      availH: window.innerHeight - (rect.top + window.scrollY) - px(cs.paddingBottom),
      // 可用寬度從外層算(不用 #board 自己的寬度:窄視窗直排時它只有內容那麼寬,會讓比例卡住回不來)
      fullW: Math.min(layout.clientWidth, layout.parentElement.clientWidth) - px(cs.paddingLeft) - px(cs.paddingRight),
    };
  };
  let m = measure();
  if (!m.rect.height) return;
  let side;
  if (portrait) {
    side = m.naturalW * Math.max(BOARD_ZOOM_MIN_PORTRAIT, m.availH / m.naturalH) + PANEL_MIN_W + px(m.cs.columnGap) <= m.fullW;
  } else {
    side = window.innerWidth > 1000;
  }
  const changed = game.classList.contains("side-panel") !== (portrait && side) || game.classList.contains("narrow") !== !side;
  game.classList.toggle("side-panel", portrait && side);
  game.classList.toggle("narrow", !side);
  if (changed) m = measure();          // 頂列與面板的位置變了,重量
  let availW = m.fullW;
  if (getComputedStyle(layout).flexDirection === "row") availW -= portrait ? PANEL_MIN_W + px(m.cs.columnGap) : $("#panel").offsetWidth + px(m.cs.columnGap);
  const fit = Math.min(m.availH / m.naturalH, availW / m.naturalW);
  const zoom = portrait ? Math.max(BOARD_ZOOM_MIN_PORTRAIT, fit) : Math.max(BOARD_ZOOM_MIN, Math.min(1, fit));
  if (Math.abs(zoom - BOARD_ZOOM) < 0.004) return;
  BOARD_ZOOM = zoom;
  board.style.zoom = zoom === 1 ? "" : String(zoom);
}

// 交戰圈:圍住雙方的交戰區,圓心在兩格之間
function positionRing() {
  const table = document.querySelector("#board .table");
  const ring = table && table.querySelector(".ring");
  const a = $(".mat.top .area.battle .slot"), b = $(".mat.bottom .area.battle .slot");
  if (!ring || !a || !b) return;
  const t = table.getBoundingClientRect(), ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
  const z = BOARD_ZOOM;
  const cx = (rb.left + rb.width / 2 - t.left) / z, cy = ((ra.top + rb.bottom) / 2 - t.top) / z;
  const d = Math.hypot(rb.bottom - ra.top, rb.width) / z + 12;
  Object.assign(ring.style, { top: `${cy - d / 2}px`, left: `${cx - d / 2}px`, width: `${d}px`, height: `${d}px` });
}

function manaSummary(list) {
  const n = { red: 0, blue: 0, white: 0 };
  for (const c of list) {
    const g = CARDS[c.card] && CARDS[c.card].source_gain;
    if (g) { n.red += g.red; n.blue += g.blue; n.white += g.white; }
  }
  return t("ui.mat.mana_summary", n);
}

function renderBoard() {
  renderSide(0);
  renderSide(1);
  fitBoard();
  positionRing();
  markTargets();
  markTutorial();
}

function renderHint() {
  $("#hint").textContent = S.phase === "game_over" || picking ? ""
    : BUSY ? t("ui.hint.busy")
    : S.pending ? t("ui.hint.waiting", { player: P(S.pending.player) })
    : S.must_place_source ? t("ui.hint.place_source") : "";
}

function render() {
  renderBoard();
  const over = S.phase === "game_over";
  $("#turn-info").textContent = over ? t("ui.turn.over", { player: P(S.winner) }) : t("ui.turn.info", { turn: S.turn, player: P(S.turn_player) })
    + (S.lands.length ? t("ui.turn.lands", { lands: listText(S.lands.map((a) => t("term.land", { attr: ATTR[a] }))) }) : "");
  renderHint();
  renderPickBanner();
  scheduleAutoPass();
  renderPrompt();
  refreshEndTurn();
  renderTutorial();
  $("#toggle-debug").hidden = S.mode !== "local";
  $("#forfeit").hidden = S.mode === "local" || !!S.tutorial || over;
  const away = !over && S.connected && !S.connected[1 - ME()];
  const absent = !over && !!S.unresponsive && S.unresponsive[1 - ME()];      // 對手被判定沒有回應:由自己決定
  const flagged = !over && !!S.unresponsive && S.unresponsive[ME()];
  $("#presence").textContent = t(absent ? "ui.presence.absent" : flagged ? "ui.presence.flagged" : away ? "ui.presence.away" : "ui.empty");
  $("#absence").hidden = !absent;
  renderTimer();
  $("#auto-pass").hidden = !online();                  // 只有線上房會在不能翻開的時機詢問
  $("#auto-pass-box").checked = autoPassOn();
  if (S.mode !== "local") $("#debug").hidden = true;
  if (over && !S.tutorial) {         // 教學的結尾在教學面板
    const loser = P(1 - S.winner);
    openModal(el("div", { class: "gameover" }, t("ui.gameover.winner", { player: P(S.winner) })),
      el("p", {}, S.win_reason === "forfeit" ? t("ui.gameover.forfeit", { player: loser })
        : S.win_reason === "absent" ? t("ui.gameover.absent", { player: loser }) : t("ui.gameover.reason", { reason: WIN_REASON[S.win_reason] || S.win_reason })),
      el("button", { onclick: closeModal }, t("ui.gameover.view_board")), " ",
      el("button", { class: "primary", onclick: leave }, t("ui.home")));
  }
  if (!$("#debug").hidden) renderDebug();
}

/* 計時房的倒數:伺服器給「還剩幾秒」(time_left),收到時換算成本機的到期時刻(見 onPush),每 250ms 重畫。
 * 只是顯示;逾時由伺服器判定並代打。 */
function renderTimer() {
  const node = $("#timer");
  const running = !!S && S.phase !== "game_over" && S.deadline_at !== undefined && S.deadline_at !== null;
  node.hidden = !running;
  if (!running) return;
  const left = Math.max(0, Math.ceil((S.deadline_at - performance.now()) / 1000));
  const awaited = S.pending ? S.pending.player : S.turn_player;
  const mine = awaited === ME();
  node.textContent = t("ui.timer", { player: P(awaited), n: left });
  node.classList.toggle("mine", mine);
  node.classList.toggle("urgent", mine && left <= 10);
}
setInterval(() => { if (S && online() && !$("#game").hidden) renderTimer(); }, 250);

/* animate 為 true 時經動畫管線(見 anim.js):動畫播完才把 S 換成新快照並重繪。
 * 重新整理接回、開局與金手指不播動畫。 */
let ATTACKED = null;                  // 宣告了攻擊、回合還沒結束的玩家

// 自己攻擊後回合自動結束時提示;新回合開始時給「結束回合」緩衝。攻擊與回合結束之間可能隔著封魔的詢問
function noteTurnChange(events) {
  for (const e of events) {
    if (e.type === "attack_declared") ATTACKED = e.player;
    else if (e.type === "turn_started") END_TURN_READY = performance.now() + END_TURN_DELAY_MS;
    else if (e.type === "turn_ended") {
      const mine = S && (online() ? e.player === ME() : e.player !== S.npc);
      if (ATTACKED === e.player && mine) toast(t("ui.toast.attack_ended_turn"));
      ATTACKED = null;
    }
  }
}

function applyUpdate(state, events, animate = false) {
  rememberUids(state);
  rememberShown([...events, state.pending]);
  picking = null;
  chosen = new Set();
  closeMenu();                        // 選單依舊快照組成(動作、支付預覽),快照換了就失效
  if (!animate || !S || Anim.mode() === "off") {
    S = state;
    noteTurnChange(events);
    appendLog(events);
    render();
    showPeeked(events);
    return Promise.resolve();
  }
  return Anim.play(events, S, state, { log: appendLog, render: () => { S = state; noteTurnChange(events); render(); showPeeked(events); } });
}

// 看了牌堆、不用再選什麼的時候(イシスのピラミッド、只剩 1 張)把看到的卡列出來;要重排或決定捨留時由選擇面板顯示
function showPeeked(events) {
  const e = events.find((x) => x.type === "deck_peeked" && x.card_ids);
  if (!e || S.phase === "game_over" || (S.pending && S.pending.card_ids)) return;
  openModal(el("h3", {}, t("ui.peek.title", { player: P(e.player), n: e.cards.length })),
    el("p", { class: "muted" }, t("ui.peek.order")),
    el("div", { class: "grid" }, e.card_ids.map((id) => {
      const n = cardImg(id);
      n.addEventListener("click", (ev) => { ev.stopPropagation(); zoomCard(id); });
      return n;
    })),
    el("p", {}, el("button", { onclick: closeModal }, t("ui.close"))));
}

function showTrash(p) {
  const list = S.players[p].trash;
  openModal(el("h3", {}, t("ui.trash.title", { player: P(p), n: list.length })),
    el("div", { class: "grid" }, list.length ? list.map((c) => {
      const n = cardImg(c.card);
      n.addEventListener("click", (ev) => {
        if (!panelBelow()) { showDetail(c.uid); return; }
        ev.stopPropagation();          // 不冒泡到 #modal,否則放大檢視會立刻被關掉
        zoomCard(c.card);
      });
      return n;
    }) : el("span", { class: "muted" }, t("ui.trash.empty"))),
    el("p", {}, el("button", { onclick: closeModal }, t("ui.close"))));
}

// 牌組表:每種卡的「牌堆剩餘 / 帶入」張數,依類型分組(同牌組構築頁),牌堆裡沒有的淡化;不透露牌堆的順序
function showDeckList(p) {
  const list = S.players[p].deck_list;
  if (!list) return;
  const sum = (key) => list.reduce((n, e) => n + e[key], 0);
  const typeOf = (e) => (CARDS[e.card] || {}).type;
  const groups = TYPE_ORDER.map((ty) => list.filter((e) => typeOf(e) === ty))
    .concat([list.filter((e) => !TYPE_ORDER.includes(typeOf(e)))])
    .filter((g) => g.length);
  openModal(el("h3", {}, t("ui.decklist.title", { player: P(p), total: sum("total"), left: sum("left") })),
    ...groups.map((g) => el("div", { class: "decklist-group" },
      el("div", { class: "muted" }, t("ui.builder.group", { type: TYPE[typeOf(g[0])] || "", n: g.reduce((n, e) => n + e.total, 0) })),
      el("div", { class: "grid" }, g.map((e) => {
        const n = cardImg(e.card, e.left ? "" : "gone");
        n.append(el("span", { class: "decklist-count", title: t("ui.decklist.count", { left: e.left, total: e.total }) }, `${e.left} / ${e.total}`));
        // 不讓這次點擊冒泡到 #modal,否則剛開的放大檢視會被當成「點外面」關掉
        n.addEventListener("click", (ev) => { ev.stopPropagation(); zoomCard(e.card); });
        return n;
      })))),
    el("p", {}, el("button", { onclick: closeModal }, t("ui.close"))));
}

// ------------------------------------------------------------------ 卡片詳細

function costText(m) {
  const parts = [];
  for (const color of ["white", "red", "blue"]) if (m[color]) parts.push(t("ui.cost_part", { color: MANA_COLOR[color], n: m[color] }));
  return parts.join(" + ") || "0";
}

/* 卡片的文字資料(右側面板與放大檢視共用):名稱與卡號、數值表、中譯、卡面原文。
 * extra 插在數值表與效果文之間(右側面板放調和的疊放清單)。 */
function cardInfo(def, extra = null) {
  const text = cardText(def);
  const rows = [[t("ui.info.type"), TYPE[def.type]]];
  if (def.attribute) rows.push([t("ui.info.attribute"), ATTR[def.attribute]]);
  if (def.race) rows.push([t("ui.info.race"), text.race || def.race]);
  if (def.type !== "source" && def.type !== "seal") rows.push([t("ui.info.cost"), costText(def.cost)]);
  if (def.type === "demon") rows.push([t("ui.info.demon_stats"), `${def.attack} / ${def.hp} / ${def.score}`]);
  if (def.type === "equip") rows.push([t("ui.info.mods"), t("ui.stats", { attack: def.attack_mod ?? "—", hp: def.hp_mod ?? "—" })]);
  if (def.ability) {
    const a = def.ability;
    rows.push([t("ui.info.ability"), a.kind === "barrier" ? t("ui.badge.barrier", { attr: ATTR[a.barrier_attribute] })
      : t(a.kind === "magic" ? "ui.info.magic" : "ui.info.finisher", { name: a.kind === "magic" ? magicText(a.name) : a.name || "" })]);
  }
  if (def.source_gain) rows.push([t("ui.info.mana"), costText(def.source_gain)]);
  return {
    head: el("div", { class: "detail-info" },
      el("div", { class: "name" }, cardName(def), cardName(def) === def.name_ja ? null : [" ", el("span", { class: "zh" }, def.name_ja)]),
      el("div", { class: "muted" }, def.id, def.verified ? "" : t("ui.info.unverified")),
      el("table", {}, rows.map(([k, v]) => el("tr", {}, el("td", { class: "muted" }, k), el("td", {}, v))))),
    body: [
      extra,
      text.effect && text.effect !== def.effect_ja ? el("div", { class: "effect" }, text.effect) : null,   // 日文介面的卡片文字就是原文,不重複
      def.effect_ja ? el("div", { class: "effect ja", title: t("ui.info.original") }, def.effect_ja) : null,
      !def.implemented ? el("p", { class: "muted" }, t("ui.info.unsupported")) : null].filter(Boolean),
  };
}

function showDetail(uid) {
  const def = faceOf(uid);
  if (!def) return;
  const art = cardImg(def.id, "detail-art");
  art.title = t("ui.detail.zoom");
  art.addEventListener("click", () => zoomCard(def.id));
  // 調和的仲魔:列出疊放的每一張(底下在前,最後一張是最上面,能力看它),點選放大
  const found = S && demonByUid(uid);
  const stack = found && found.demon.cards.length > 1
    ? el("div", { class: "detail-stack" }, el("span", { class: "muted" }, t("ui.detail.stack")),
      found.demon.cards.map((id) => {
        const n = cardImg(id, "mini-card");
        n.addEventListener("click", () => zoomCard(id));
        return n;
      }))
    : null;
  const info = cardInfo(def, stack);
  $("#detail").replaceChildren(el("div", { class: "detail-head" }, art, info.head), ...info.body);
}

// 放大檢視:原尺寸卡圖,旁邊列出卡片的資料與效果文(卡圖的小字看不清楚);點卡圖或外面關閉
function zoomCard(cardId) {
  const def = CARDS[cardId];
  const img = el("img", { class: "zoom-img", src: `/assets/cards/${cardId}.webp`, alt: def ? cardName(def) : cardId });
  img.addEventListener("error", () => img.replaceWith(el("div", { class: "card" }, def ? cardName(def) : cardId)));
  const info = def ? cardInfo(def) : null;
  // 點資料區不關閉(可以選取文字、觸控時可以捲動);點卡圖或外面才關
  const panel = info ? el("div", { class: "zoom-info card-info", onclick: (e) => e.stopPropagation() }, info.head, ...info.body) : null;
  openModal(el("div", { class: "zoom-view" }, img, panel));
  $("#modal").classList.add("zoom");
}

// ------------------------------------------------------------------ 金手指

let debugPlayer = 0;

function renderDebug() {
  const box = $("#debug");
  const playerSel = el("select", { onchange: (e) => { debugPlayer = Number(e.target.value); renderDebug(); } },
    [0, 1].map((p) => el("option", { value: p, selected: p === debugPlayer ? "" : null }, P(p))));
  const list = el("datalist", { id: "debug-cards" },
    Object.values(CARDS).map((c) => el("option", { value: `${c.id} ${cardName(c)}`, label: c.name_ja })));
  const search = el("input", { class: "search", list: "debug-cards", placeholder: t("ui.debug.search") });
  const pickId = () => {
    const v = search.value.trim();
    const hit = Object.values(CARDS).find((c) => v.startsWith(c.id) || c.name_ja === v || cardName(c) === v);
    if (!hit) { toast(t("ui.debug.not_found")); return null; }
    return hit.id;
  };
  const sourceButtons = Object.entries(SOURCE_CHIP).map(([id, color]) =>
    el("button", { onclick: () => debug({ op: "add_mana", player: debugPlayer, card: id }) }, `+${MANA_COLOR[color]}`));
  const score = el("input", { type: "number", min: 0, max: 19, value: S.players[debugPlayer].score });
  const demon = selected !== null ? demonByUid(selected) : null;
  const damage = el("input", { type: "number", min: 0, value: demon ? demon.demon.damage : 0 });
  const dice = el("input", { class: "search", placeholder: t("ui.debug.dice_placeholder") });
  box.replaceChildren(
    el("h3", {}, t("ui.debug.title")),
    el("div", { class: "row" }, t("ui.debug.player"), playerSel),
    el("div", { class: "row" }, search, list,
      el("button", { onclick: () => { const id = pickId(); if (id) debug({ op: "add_to_hand", player: debugPlayer, card: id }); } }, t("ui.debug.add_to_hand"))),
    el("div", { class: "row" }, t("ui.debug.mana_up"), sourceButtons),
    el("div", { class: "row" }, t("ui.debug.score"), score,
      el("button", { onclick: () => debug({ op: "set_score", player: debugPlayer, score: Number(score.value) }) }, t("ui.debug.set"))),
    el("div", { class: "row" }, t("ui.debug.dice"), dice,
      el("button", { onclick: () => {
        const values = dice.value.split(/[^1-6]+/).filter(Boolean).map(Number);
        if (values.length) debug({ op: "set_dice", values });
      } }, t("ui.debug.set_dice"))),
    demon
      ? el("div", { class: "row" }, t("ui.debug.damage", { demon: nameOf(demon.demon.uid) }), damage,
        el("button", { onclick: () => debug({ op: "set_damage", demon: demon.demon.uid, damage: Number(damage.value) }) }, t("ui.debug.set")))
      : el("div", { class: "row muted" }, t("ui.debug.damage_hint")));
}

async function debug(op) {
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/debug`, op, anyToken());
    applyUpdate(data.state, data.events);
  } catch (err) {
    toast(errorText(err));
  }
}

// ------------------------------------------------------------------ 首頁與進出對局

function show(section, { quiet = false } = {}) {
  $("#home").hidden = section !== "home";
  $("#waiting").hidden = section !== "waiting";
  $("#game").hidden = section !== "game";
  $("#builder").hidden = section !== "builder";
  if (section !== "home") closeReleases();
  else if (!quiet) popUpReleases();
}

const RANDOM_DECK = "random";
const GENERATE_DECK = "generate";     // 隨機生成:開始時才向伺服器要一副(見 deck-builder「隨機生成牌組」)
let npcDeck = RANDOM_DECK;            // 對 NPC 時第二個選單的選擇(切到其他模式再回來時還原)

/* 首頁的牌組選單:隨機生成 + 預組 + 存在瀏覽器裡、合乎構築規則的自訂牌組。選項的值是 generate、preset:<id> 或 saved:<id>;
 * NPC 的牌組另有 random(預設),開始時才從預組抽一副。 */
function refreshDeckSelects() {
  const saved = DeckStore.list().filter((d) => validateDeckCards(d.cards).length === 0);
  ["#deck-0", "#deck-1"].forEach((sel, i) => {
    const npc = i === 1 && $("#mode").value === "npc";
    const before = npc ? npcDeck : $(sel).value;
    $(sel).replaceChildren(
      ...(npc ? [el("option", { value: RANDOM_DECK }, t("ui.deck_option_random"))] : []),
      el("option", { value: GENERATE_DECK }, t("ui.deck_option_generate")),
      ...PRESETS.map((d) => el("option", { value: `preset:${d.id}` }, t("ui.deck_option", { name: presetName(d), count: d.count }))),
      ...saved.map((d) => el("option", { value: `saved:${d.id}` }, t("ui.deck_option_saved", { name: d.name, count: deckTotal(d.cards) }))));
    const values = [...$(sel).options].map((o) => o.value);
    $(sel).value = values.includes(before) ? before : values.find((v) => v !== GENERATE_DECK);   // 隨機生成不當預設
  });
}

async function generateDeck() {
  const data = await api("GET", "/api/random-deck");
  return { name: t("ui.deck_generated_name"), cards: data.cards };
}

async function deckSpec(value) {
  if (value === GENERATE_DECK) return generateDeck();
  if (value === RANDOM_DECK) return PRESETS[Math.floor(Math.random() * PRESETS.length)].id;
  if (value.startsWith("saved:")) {
    const d = DeckStore.get(value.slice(6));
    return { name: d.name, cards: d.cards };
  }
  return value.slice(7);
}

function refreshModeLabels() {
  refreshDeckSelects();
  const mode = $("#mode").value;
  $("#deck-label-0").textContent = mode === "local" ? t("ui.home.deck_of", { player: t("ui.player_n", { n: 1 }) }) : t("ui.home.your_deck");
  $("#deck-label-1").textContent = t("ui.home.deck_of", { player: mode === "npc" ? t("ui.npc") : t("ui.player_n", { n: 2 }) });
  for (const node of document.querySelectorAll(".not-online")) node.hidden = mode === "online";
  for (const node of document.querySelectorAll(".only-online")) node.hidden = mode !== "online";
}

function saveSession() {
  try { localStorage.setItem(SESSION_KEY, JSON.stringify(SESSION)); } catch (_) { /* 只在本次有效 */ }
}
function loadSession() {
  try { return JSON.parse(localStorage.getItem(SESSION_KEY) || "null"); } catch (_) { return null; }
}
function clearSession() {
  try { localStorage.removeItem(SESSION_KEY); } catch (_) { /* 忽略 */ }
}

// 依自己的座位擺放:自己的墊與手牌在下方(本機房與 NPC 房固定玩家 1 在下)
function seatLayout() {
  const me = ME();
  $(".mat.bottom").id = `side-${me}`;
  $(".mat.top").id = `side-${1 - me}`;
  $(".hand-row.bottom").id = `hand-row-${me}`;
  $(".hand-row.top").id = `hand-row-${1 - me}`;
}

async function startGame() {
  const firstPlayer = $("#first").value;
  try {
    const body = { mode: $("#mode").value, decks: [await deckSpec($("#deck-0").value), await deckSpec($("#deck-1").value)] };
    if (firstPlayer !== "") body.first_player = Number(firstPlayer);
    const data = await api("POST", "/api/rooms", body);
    SESSION = { code: data.code, tokens: data.player_tokens, mode: data.mode, seat: 0 };
    saveSession();
    const [first, ...rest] = data.steps || [data];
    enterGame(first.state, first.events);
    for (const step of rest) await applyUpdate(step.state, step.events, true);      // NPC 先攻的第一個回合
  } catch (err) {
    $("#home-error").textContent = errorText(err);
  }
}

// ------------------------------------------------------------------ 線上房

async function hostOnline() {
  try {
    const timer = $("#timer-choice").value;
    const data = await api("POST", "/api/rooms", { mode: "online", decks: [await deckSpec($("#deck-0").value)],
      timer_seconds: timer === "" ? null : Number(timer) });
    SESSION = { code: data.code, tokens: data.player_tokens, mode: "online", seat: data.seat };
    saveSession();
    openOnline();
  } catch (err) {
    $("#home-error").textContent = errorText(err);
  }
}

async function joinOnline() {
  const code = $("#room-code").value.trim().toUpperCase();
  if (!code) { $("#home-error").textContent = t("ui.home.need_code"); return; }
  try {
    const data = await api("POST", `/api/rooms/${code}/join`, { deck: await deckSpec($("#deck-0").value) });
    SESSION = { code: data.code, tokens: data.player_tokens, mode: "online", seat: data.seat };
    saveSession();
    history.replaceState(null, "", location.pathname);          // 用過的加入連結不留在網址列
    openOnline();
  } catch (err) {
    $("#home-error").textContent = errorText(err);
  }
}

function joinLink() { return `${location.origin}${location.pathname}?room=${SESSION.code}`; }

function showWaiting(text) {
  $("#waiting-code").textContent = SESSION.code;
  $("#waiting-link").value = joinLink();
  $("#waiting-status").textContent = text;
  show("waiting");
}

/* 線上房:畫面的更新全部來自推送連線。連上時伺服器先送 welcome(快照 + 還沒看過的事件),之後每批事件送 update。
 * 斷線時自動重連,從已處理的序號接續。 */
function openOnline() {
  closeOnline();
  SEQ = 0;
  QUEUE = Promise.resolve();
  S = null;
  showWaiting(t("ui.online.connecting"));
  connectOnline();
}

function connectOnline() {
  const session = SESSION;
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/api/rooms/${session.code}/ws?token=${session.tokens[0]}&since=${SEQ}`);
  WS = ws;
  ws.onmessage = (ev) => { if (WS === ws) onPush(JSON.parse(ev.data)); };
  ws.onclose = (ev) => {
    if (WS !== ws) return;                              // 已經離開或換了連線
    WS = null;
    if (ev.code === 4401 || ev.code === 4404) {         // 房間已不存在 / 雙方都沒有回應,房間被關閉
      clearSession(); SESSION = null;
      closeModal(); closeMenu();
      show("home"); $("#resume").hidden = true;
      $("#home-error").textContent = t(ev.code === 4404 ? "ui.online.closed" : "ui.online.gone");
      return;
    }
    if (!$("#game").hidden) $("#presence").textContent = t("ui.online.reconnecting");
    setTimeout(() => { if (SESSION === session && WS === null) connectOnline(); }, 1500);
  };
}

function closeOnline() {
  const ws = WS;
  WS = null;
  if (ws) ws.close();
}

function onPush(msg) {
  const st = msg.state;
  if (st && st.time_left !== undefined && st.time_left !== null) st.deadline_at = performance.now() + st.time_left * 1000;
  QUEUE = QUEUE.then(() => handlePush(msg)).catch((err) => console.error(err));
}

async function handlePush(msg) {
  if (!online()) return;
  const { state, events, seq } = msg;
  if (state.waiting) { showWaiting(t("ui.online.waiting")); return; }
  if ($("#game").hidden) {                              // 開局,或重新整理後接回
    SEQ = seq;
    enterGame(state, events);
    return;
  }
  if (seq <= SEQ && events.length) return;              // 已經處理過(回應與推送重複)
  const fresh = events.slice(Math.max(0, events.length - (seq - SEQ)));
  SEQ = Math.max(SEQ, seq);
  const sameTurn = S && JSON.stringify([S.pending, S.legal, S.awaited]) === JSON.stringify([state.pending, state.legal, state.awaited]);
  if (!fresh.length && S && !sameTurn) {                // 沒有事件但輪到的人變了(例:不翻開封魔之後沒有東西要結算)
    S = null;                                           // 不播動畫,直接換成新的快照
    await applyUpdate(state, []);
    return;
  }
  if (!fresh.length) {                                  // 只有連線狀態或沒有回應的判定改變:不打斷正在進行的選擇
    if (S) {
      S.connected = state.connected;
      S.unresponsive = state.unresponsive;
      S.deadline_at = state.deadline_at;
      render();
    }
    return;
  }
  await applyUpdate(state, fresh, msg.type === "update");
}

async function forfeit() {
  if (!window.confirm(t("ui.forfeit_confirm"))) return;
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/forfeit`, undefined, SESSION.tokens[0]);
    if (!online() || !WS || WS.readyState !== WebSocket.OPEN) {
      if (online()) onPush({ type: "update", ...data }); else await applyUpdate(data.state, data.events, true);
    }
  } catch (err) {
    toast(errorText(err));
  }
}

// 對手被判定沒有回應時的選擇:end 結束對局(自己獲勝)、wait 繼續等
async function answerAbsence(action) {
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/absence`, { action }, SESSION.tokens[0]);
    if (!WS || WS.readyState !== WebSocket.OPEN) onPush({ type: "update", ...data });
  } catch (err) {
    toast(errorText(err));
  }
}

async function resumeGame(saved) {
  SESSION = saved;
  if (online()) { openOnline(); return true; }
  try {
    const [state, events] = await Promise.all([
      api("GET", `/api/rooms/${saved.code}/state`, undefined, saved.tokens[0]),
      api("GET", `/api/rooms/${saved.code}/events`, undefined, saved.tokens[0]),
    ]);
    enterGame(state, events);
    return true;
  } catch (_) {
    clearSession();
    SESSION = null;
    return false;
  }
}

function enterGame(state, events) {
  $("#log").replaceChildren();
  S = null;
  selected = null;
  // 右側詳細清回空白:上一局(例如教學)最後點的卡不屬於這一局
  $("#detail").replaceChildren(el("p", { class: "muted", "data-i18n": "ui.detail.empty" }, t("ui.detail.empty")));
  closeModal();
  seatLayout();
  show("game");
  applyUpdate(state, events);
}

function leave() {
  cancelAutoPass();
  closeModal();
  closeMenu();
  closeOnline();
  show("home");
  $("#resume").hidden = !loadSession();
}

// 取消等待中的線上房:房間留給伺服器回收
function cancelWaiting() {
  closeOnline();
  clearSession();
  SESSION = null;
  show("home");
  $("#resume").hidden = true;
}

// ------------------------------------------------------------------ 規則頁

let RULES = null;              // 目前語言的規則內容;第一次開啟時才載入
let rulesOpener = null;        // 開啟規則頁的按鈕,關閉後把焦點還給它

// 圖例的構成;說明文字是規則內容檔的 items,依序對應
const RULE_FIGURES = {
  types: ["FD-053", "FC-025", "FC-036", "FC-041", "FD-162"],
  // 標示框 [left, top, width, height] 是卡圖的百分比;換這張卡圖時要重新確認位置
  anatomy: { card: "FD-038", boxes: [
    [5, 3.5, 60, 7],
    [70.8, 7, 13.5, 4],
    [87, 2.5, 9, 6.5],
    [5.5, 10.5, 7, 9],
    [7, 74.5, 13, 6.8],
    [7, 81.6, 13, 7],
    [8.5, 88.8, 9.5, 8],
    [21.5, 77, 74, 18.5],
  ], right: [2, 7] },              // 編號放右上角的框(放左邊會蓋住字或費用的圓點)
  field: ["up", "down", "seal", "battle", "bench", "deck", "trash", "score"],
  sources: ["FD-162", "FD-163", "FD-161"],
  states: { card: "FD-038", classes: ["ready", "tapped", "asleep"] },
  harmonize: { card: "FD-053", stacks: [1, 1, 2], signs: ["", "+", "="] },
};

function rulesFigure({ figure, items }) {
  const spec = RULE_FIGURES[figure];
  const cap = (s) => el("figcaption", {}, s);
  const box = (...children) => el("div", { class: `rule-figure ${figure}` }, ...children);
  if (figure === "field") return box(items.map((s, i) => el("div", { class: `zone ${spec[i]}` }, s)));
  if (figure === "anatomy") {
    const marks = spec.boxes.map(([x, y, w, h], i) =>
      el("span", { class: "mark", style: `left:${x}%;top:${y}%;width:${w}%;height:${h}%`, "aria-hidden": "true" },
        el("b", { class: spec.right.includes(i) ? "right" : null }, i + 1)));
    return box(el("div", { class: "art" }, cardImg(spec.card), marks), el("ol", {}, items.map((s) => el("li", {}, s))));
  }
  if (figure === "states") return box(items.map((s, i) => el("figure", {}, el("div", { class: `art ${spec.classes[i]}` }, cardImg(spec.card)), cap(s))));
  if (figure === "harmonize") {
    return box(items.map((s, i) => [
      spec.signs[i] && el("span", { class: "sign" }, spec.signs[i]),
      el("figure", {}, el("div", { class: `art stack-${spec.stacks[i]}` }, Array.from({ length: spec.stacks[i] }, () => cardImg(spec.card))), cap(s)),
    ]).flat());
  }
  return box(items.map((s, i) => el("figure", {}, cardImg(spec[i]), cap(s))));        // types、sources
}

function rulesBlock(block) {
  if (block.figure) return rulesFigure(block);
  if (block.list) return el("ul", {}, block.list.map((s) => el("li", {}, s)));
  if (block.table) {
    return el("table", {},
      el("thead", {}, el("tr", {}, block.table.head.map((s) => el("th", { scope: "col" }, s)))),
      el("tbody", {}, block.table.rows.map((row) => el("tr", {}, row.map((s) => el("td", {}, s))))));
  }
  if (block.note) return el("p", { class: "note" }, el("strong", {}, RULES.note_label), " ", block.note);
  return el("p", {}, block.p);
}

function buildRules() {
  $("#rules-title").textContent = RULES.title;
  $("#rules-close").textContent = RULES.close;
  $("#rules-toc").setAttribute("aria-label", RULES.toc);
  const sections = RULES.sections.map((s) => el("section", {}, el("h3", {}, s.title), s.blocks.map(rulesBlock)));
  $("#rules-body").replaceChildren(...sections);
  $("#rules-toc").replaceChildren(...RULES.sections.map((s, i) =>
    el("button", { onclick: () => scrollToRule(sections[i]) }, s.title)));
}

function scrollToRule(section) {
  const body = $("#rules-body");
  body.scrollTop += section.getBoundingClientRect().top - body.getBoundingClientRect().top;
}

async function openRules(ev) {
  rulesOpener = ev.currentTarget;
  $("#rules").hidden = false;
  if (!RULES) {
    $("#rules-title").textContent = t("ui.rules");
    $("#rules-close").textContent = t("ui.close");
    $("#rules-toc").replaceChildren();
    $("#rules-body").replaceChildren();
    try {
      RULES = await fetchJson(`/i18n/rules.${LANG}.json`);
      buildRules();
    } catch (_) {              // 下次開啟時再試一次
      RULES = null;
      $("#rules-body").replaceChildren(el("p", { class: "error" }, t("ui.rules.load_failed")));
    }
  }
  if (!$("#rules").hidden) $("#rules-body").focus();
}

function closeRules() {
  $("#rules").hidden = true;
  if (rulesOpener) rulesOpener.focus();
}

// ------------------------------------------------------------------ 更新內容

const RELEASE_SEEN_KEY = "dc-release-seen";        // 按過「確認」的最新版本
const RELEASE_KIND = { new: "ui.release.kind.new", change: "ui.release.kind.change", fix: "ui.release.kind.fix" };
let RELEASES = [];             // 最新的在前;載入失敗時是空的
let releasesPopped = false;    // 這次載入已經跳出過
let releasesOpener = null;

async function loadReleases() {
  const load = (lang) => fetchJson(`/i18n/releases.${lang}.json`);
  try { RELEASES = (await load(LANG).catch(() => load("zh-TW"))).releases; } catch (_) { RELEASES = []; }
  $("#home-releases").hidden = !RELEASES.length;
}

function releaseBlock(r) {
  return el("section", { class: "release" },
    el("h3", {}, el("span", {}, r.title ? `${r.version} ${r.title}` : r.version), el("time", { datetime: r.date }, r.date)),
    r.images && el("div", { class: "release-images" }, r.images.map((i) =>
      el("figure", {}, el("img", { src: i.src, alt: "", onerror: (e) => e.target.remove() }), el("figcaption", {}, i.alt)))),
    r.items.length > 0 && el("ul", {}, r.items.map((i) =>
      el("li", {}, el("span", { class: "kind" }, t(RELEASE_KIND[i.kind])), el("span", {}, i.text)))));
}

function openReleases(title, releases, confirm) {
  releasesOpener = document.activeElement;
  $("#releases-title").textContent = title;
  $("#releases-body").replaceChildren(...releases.map(releaseBlock));
  $("#releases-dialog > footer").hidden = !confirm;
  $("#releases").hidden = false;
  $("#releases-body").scrollTop = 0;
  $("#releases-body").focus();
}

function closeReleases() {
  if ($("#releases").hidden) return;
  $("#releases").hidden = true;
  if (releasesOpener) releasesOpener.focus();
}

function markReleasesSeen() {
  try { localStorage.setItem(RELEASE_SEEN_KEY, RELEASES[0].version); } catch (_) { /* 無法儲存時本來就不跳出 */ }
}

// "v1.2.0" → 可以比大小的數字;看不懂時 NaN
function versionNumber(v) {
  const m = /^v(\d+)\.(\d+)\.(\d+)$/.exec(v);
  return m ? m[1] * 1e6 + m[2] * 1e3 + Number(m[3]) : NaN;
}

/* 進入首頁時跳出還沒確認過的版本。沒有確認紀錄時:有本站其他紀錄的是來過的玩家,只跳最新一版;
 * 什麼都沒有的是新訪客,不跳並記為已確認。瀏覽器不能儲存時不跳(否則每次載入都會跳)。 */
function popUpReleases() {
  if (!RELEASES.length || releasesPopped) return;
  let seen, visited;
  try {
    seen = localStorage.getItem(RELEASE_SEEN_KEY);
    visited = Object.keys(localStorage).some((k) => k.startsWith("dc-"));
  } catch (_) { return; }
  if (!visited) { markReleasesSeen(); return; }
  const last = seen === null ? NaN : versionNumber(seen);
  const unseen = Number.isNaN(last) ? RELEASES.slice(0, 1) : RELEASES.filter((r) => versionNumber(r.version) > last);
  if (!unseen.length) return;
  releasesPopped = true;
  openReleases(t("ui.release.unseen"), unseen, true);
}

// 首頁的版本號(/api/meta);取得失敗時留空,不影響其他功能
async function showVersion() {
  try {
    const { version } = await api("GET", "/api/meta");
    if (version) $("#home-version").textContent = t("ui.home.version", { version });
  } catch (_) { /* 留空 */ }
}

async function init() {
  const [cards, decks] = await Promise.all([api("GET", "/api/cards"), api("GET", "/api/decks"), loadLanguage()]);
  loadTerms();
  await loadReleases();
  $("#home-lang").append(langSelect());
  showVersion();
  for (const c of cards) CARDS[c.id] = c;
  PRESETS = decks;
  refreshModeLabels();
  $("#mode").addEventListener("change", refreshModeLabels);
  $("#deck-1").addEventListener("change", (e) => { if ($("#mode").value === "npc") npcDeck = e.target.value; });
  $("#open-builder").addEventListener("click", () => Builder.open(null));
  $("#home-rules").addEventListener("click", openRules);
  $("#game-rules").addEventListener("click", openRules);
  // 窄畫面:規則、演出、金手指、投降收進「⋯」;選單項目按的是頂列上原本的按鈕(隱藏的不列)
  $("#more").addEventListener("click", (ev) => {
    ev.stopPropagation();
    const items = ["#game-rules", "#motion", "#toggle-debug", "#forfeit"].map((id) => $(id)).filter((b) => !b.hidden)
      .map((b) => ({ label: b.textContent, fn: () => { closeMenu(); b.click(); } }));
    const r = ev.currentTarget.getBoundingClientRect();
    openMenu(r.right, r.bottom + 4, t("ui.more"), items);
  });
  $("#rules-close").addEventListener("click", closeRules);
  $("#rules").addEventListener("click", (e) => { if (e.target.id === "rules") closeRules(); });
  $("#home-releases").addEventListener("click", () => openReleases(t("ui.release.open"), RELEASES, false));
  $("#releases-close").addEventListener("click", closeReleases);
  $("#releases-confirm").addEventListener("click", () => { markReleasesSeen(); closeReleases(); });
  $("#releases").addEventListener("click", (e) => { if (e.target.id === "releases") closeReleases(); });
  $("#start").addEventListener("click", startGame);
  $("#home-tutorial").addEventListener("click", startTutorial);
  refreshTutorialButton();
  $("#host").addEventListener("click", hostOnline);
  $("#join").addEventListener("click", joinOnline);
  $("#room-code").addEventListener("keydown", (e) => { if (e.key === "Enter") joinOnline(); });
  $("#waiting-cancel").addEventListener("click", cancelWaiting);
  $("#waiting-copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(joinLink()); toast(t("ui.online.copied")); } catch (_) { $("#waiting-link").select(); }
  });
  $("#forfeit").addEventListener("click", forfeit);
  $("#auto-pass-box").addEventListener("change", (e) => {
    try { localStorage.setItem(AUTO_PASS_KEY, e.target.checked ? "on" : "off"); } catch (_) { /* 只在本次有效 */ }
    if (S) { scheduleAutoPass(); renderPrompt(); }
  });
  $("#absence-end").addEventListener("click", () => answerAbsence("end"));
  $("#absence-wait").addEventListener("click", () => answerAbsence("wait"));
  $("#resume").addEventListener("click", async () => {
    if (!(await resumeGame(loadSession()))) { $("#resume").hidden = true; $("#home-error").textContent = t("ui.online.gone"); }
  });
  $("#end-turn").addEventListener("click", () => send({ type: "end_turn", player: S.awaited }));
  $("#leave").addEventListener("click", leave);
  const motionBtn = $("#motion");
  const MOTION_LABEL = (mode) => t(`ui.motion.${mode}`);
  motionBtn.textContent = MOTION_LABEL(Anim.mode());
  motionBtn.addEventListener("click", () => {
    const order = ["normal", "fast", "off"];
    Anim.setMode(order[(order.indexOf(Anim.mode()) + 1) % order.length]);
    motionBtn.textContent = MOTION_LABEL(Anim.mode());
  });
  $("#toggle-debug").addEventListener("click", () => { $("#debug").hidden = !$("#debug").hidden; if (!$("#debug").hidden) renderDebug(); });
  window.addEventListener("resize", () => { fitBoard(); positionRing(); placePickBanner(); });
  window.addEventListener("scroll", placePickBanner, { passive: true });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal" || $("#modal").classList.contains("zoom")) closeModal(); });
  document.addEventListener("click", (e) => { if (!$("#menu").contains(e.target)) { closeMenu(); endPicking(); } });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!$("#rules").hidden) { closeRules(); return; }        // 只關最上層的規則頁
    if (!$("#releases").hidden) { closeReleases(); return; }
    closeMenu(); closeModal(); endPicking();
  });

  const invited = new URLSearchParams(location.search).get("room");
  if (invited) {                                        // 加入連結:帶到首頁的線上模式,房號先填好
    $("#mode").value = "online";
    $("#room-code").value = invited.toUpperCase();
    refreshModeLabels();
    $("#resume").hidden = !loadSession();
    show("home", { quiet: true });                      // 正要加入房間,不跳出更新內容
    return;
  }
  const saved = loadSession();
  if (saved && (await resumeGame(saved))) return;
  show("home");
}

init().catch((err) => {
  document.body.prepend(el("p", { class: "error" }, hasText("ui.load_failed") ? t("ui.load_failed", { message: err.message }) : `Failed to load: ${err.message}`));
});

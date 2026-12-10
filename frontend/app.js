/* Devil Children TCG:本機雙方對戰畫面。
 * 規則判斷一律在伺服器:可做的動作只取自快照的 legal(見 battle-ui spec)。
 */
"use strict";

const SESSION_KEY = "dc-local-room";
const ATTR = { holy: "聖", dark: "闇", heat: "熱", wind: "風", water: "水" };
const ZONE = { battle: "交戰區", bench: "備戰區", mana_up: "上魔力場", mana_down: "下魔力場", trash: "送進墓地", play: "打出" };
const STATUS = { ready: "", tapped: "橫置", asleep: "沉睡" };
const STATE_NAME = { ready: "直立", tapped: "橫置", asleep: "沉睡" };
const TYPE = { demon: "仲魔", spell: "降魔", equip: "魔裝", seal: "封魔", source: "魔源" };
const WIN_REASON = { score: "得點達到 20", deck_out: "對手牌堆抽完", forfeit: "棄權", absent: "對手沒有回應" };
const TRASH_REASON = { fusion: "合體", seal: "封魔", necroma: "ネクロマ被取下", temp: "應戰的仲魔回合結束", sacrifice: "效果的代價" };
const MANA_COLOR = { red: "紅", blue: "藍" };
const TRIGGER = {
  source: "對手放置了魔源", summon: "對手叫出了仲魔", equip: "對手使用了魔裝", spell: "對手使用了降魔",
  magic: "對手使用了魔法", set_seal: "對手放置了封魔", end_turn: "對手要結束回合", attack: "對手宣告攻擊",
  counter: "反擊之前",
};
const PLAY_ACTION = { summon: "召喚", harmonize: "調和", equip: "使用魔裝", necroma: "使用魔裝", spell: "使用降魔" };
const PROMPT = {
  discard: "選擇要捨掉的手牌", forced_discard: "選擇 1 張手牌捨掉", retrieve: "從墓地選擇要加入手牌的卡",
  fusion_materials: "選擇要合體的仲魔(送進墓地)", fusion_summon: "選擇要叫出的仲魔", intercept: "選擇要應戰的仲魔",
  remove_counters: "要取下幾個傷害標示?", move_counters: "要移動幾個傷害標示?", move_counters_to: "選擇接收傷害標示的仲魔",
  negotiate_zone: "搶來的仲魔要放在哪裡?", summon_zone: "要放在哪裡?",
  effect_target: "擲骰成功:選擇對象", target_lost: "對象已經不在場上:改選對象", equip_lost: "要裝的仲魔已經不在場上:改裝到別的仲魔",
  harmonize_lost: "要調和的仲魔已經不在場上:改成召喚,或送進墓地",
  finisher_counters: "必殺:要放幾個傷害標示?每個攻擊力 +10(0 = 不使用;放到 HP 歸零會在攻擊前氣絕)",
  sacrifice: "選擇要送進墓地的自己的仲魔",
};
const SOURCE_CHIP = { "FD-162": ["紅", "red"], "FD-163": ["藍", "blue"], "FD-161": ["金", "coin"] };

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
const P = (i) => (S && S.npc === i ? "NPC" : online() ? (i === ME() ? "你" : "對手") : `玩家 ${i + 1}`);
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
    throw err;
  }
  return data;
}

function anyToken() { return SESSION.tokens[0]; }

// ------------------------------------------------------------------ 卡名與 uid

function cardOf(uid) { return CARDS[UIDS[uid]]; }
function cardName(def) { return def.name_zh || def.name_ja; }     // 顯示用:台灣代理版卡名
function nameOfCard(id) { return CARDS[id] ? cardName(CARDS[id]) : id; }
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

function describe(e) {
  const pl = e.player !== undefined && e.player !== null ? P(e.player) : "";
  switch (e.type) {
    case "first_player_decided": return `${pl}先攻(${e.reason === "random" ? "隨機決定" : "指定"})`;
    case "turn_started": return { text: `第 ${e.turn} 回合:${pl}`, cls: "turn" };
    case "turn_ended": return null;
    case "mana_returned": return `${pl}下魔力場的 ${e.sources.length} 張魔源回到上魔力場`;
    case "demon_status": {
      if (e.by === undefined) return `${pl}的 ${nameOf(e.demon)} ${e.status === "ready" ? "回復" : "從沉睡變為橫置"}`;
      if (e.by === e.demon) return null;                       // 使用魔法後橫置:已由 magic_used 說明
      return `${pl}的 ${nameOf(e.demon)} 因 ${nameOf(e.by)} 變成${STATE_NAME[e.status]}`;
    }
    case "magic_used": return `${pl}的 ${nameOf(e.demon)} 使用${e.equip !== undefined ? `魔裝 ${nameOf(e.equip)} 的效果` : `魔法 ${e.magic}`}`
      + (e.target !== null && e.target !== undefined && e.target !== e.demon ? `(對 ${nameOf(e.target)})` : "")
      + (e.target_player !== undefined ? `(對${P(e.target_player)})` : "") + ",變成橫置";
    case "magic_nullified": return `${nameOf(e.demon)} 的結界(${ATTR[e.barrier] || e.barrier})使 ${nameOf(e.by)} 的魔法無效`;
    case "card_drawn": return `${pl}抽了 ${e.card !== undefined ? nameOf(e.card) : "一張卡"}`;
    case "first_turn_no_source": return `${pl}手牌沒有魔源,首回合直接結束`;
    case "source_placed": return `${pl}放置魔源 ${nameOf(e.card)}`;
    case "mana_paid": return `${pl}支付:${e.sources.map(nameOf).join("、")}`;
    case "mana_gained": return `${pl}得到魔力〔${MANA_COLOR[e.color]}〕(現有 紅 ${e.red}・藍 ${e.blue};用在下一次付費,回合結束時消失)`;
    case "mana_pool_cleared": return `${pl}以魔法得到的魔力(紅 ${e.red}・藍 ${e.blue})${e.reason === "cost" ? "已用掉或作廢" : "在回合結束時消失"}`;
    case "demon_summoned": {
      if (e.temp) return `${pl}以 ${nameOf(e.by)} 叫出 ${nameOf(e.card)} 應戰(HP +30,回合結束時送進墓地)`;
      if (e.from_zone === "trash") return `${pl}以 ${nameOf(e.by)} 把墓地的 ${nameOf(e.card)} 放到${ZONE[e.zone]}`;
      if (e.by !== undefined) return `${pl}以 ${nameOf(e.by)} 合體,叫出 ${nameOf(e.card)} 到${ZONE[e.zone]}`;
      return `${pl}召喚 ${nameOf(e.card)} 到${ZONE[e.zone]}`;
    }
    case "dice_rolled": return { text: `${pl}擲骰:${e.value}(${nameOf(e.by)})`, cls: "dice" };
    case "demon_trashed": return `${pl}的 ${nameOf(e.demon)} 被送進墓地(${TRASH_REASON[e.reason] || e.reason},沒有得點)`;
    case "demon_taken": return `${pl}以 ${nameOf(e.by)} 交涉成功:${P(e.from_player)}的 ${nameOf(e.demon)} 移到${pl}的${ZONE[e.zone]}`;
    case "stat_modified": {
      const f = (v) => (v > 0 ? `+${v}` : `${v}`);
      const parts = [e.attack ? `攻擊力 ${f(e.attack)}` : "", e.hp ? `HP ${f(e.hp)}` : ""].filter(Boolean).join("、");
      return `${pl}的 ${nameOf(e.demon)} ${parts}(${e.by === e.demon ? "必殺,這場戰鬥中" : `${nameOf(e.by)},到回合結束`})`;
    }
    case "attack_set": return `${pl}的 ${nameOf(e.demon)} 這場戰鬥的攻擊力變成 ${e.attack}`;
    case "land_set": return `${nameOf(e.by)}:到回合結束,${ATTR[e.attribute]}屬性仲魔攻擊力 +20,【結界${ATTR[e.attribute]}】無效`;
    case "effects_expired": return "本回合的效果消失";
    case "hand_revealed": return `${P(e.to)}看了${pl}的手牌` + (e.cards ? `:${e.cards.map(nameOf).join("、") || "(空)"}` : "");
    case "cards_retrieved": return `${pl}從墓地把 ${e.cards.map(nameOf).join("、")} 加入手牌`;
    case "counters_moved": return `${nameOf(e.source)} 的 ${e.amount / 10} 個傷害標示移到 ${nameOf(e.demon)}`;
    case "effect_fizzled": return `${nameOf(e.source)} 的效果已經沒有可以作用的對象,沒有結算`;
    case "seal_flipped": return { text: `${pl}翻開封魔 ${nameOf(e.card)}`
      + (e.target !== undefined ? `(對 ${nameOf(e.target)})` : ""), cls: "seal" };
    case "spell_nullified": return `${nameOf(e.by)} 使降魔 ${nameOf(e.card)} 無效`;
    case "battle_nullified": return `${nameOf(e.by)}:這場戰鬥的傷害、得點、必殺全部無效`
      + (e.undone ? "(盤面回到戰鬥之前,被打倒的仲魔回到場上)" : "");
    case "card_played": return e.action === "summon" ? null
      : `${pl}${PLAY_ACTION[e.action] || "使用"} ${nameOf(e.card)}`;
    case "mulligan": return `${pl}起手沒有魔源,把手牌洗回牌堆重抽 7 張`;
    case "effect_retargeted": return `${pl}把 ${nameOf(e.source)} 的對象改成 ${e.target !== undefined ? nameOf(e.target) : P(e.target_player)}`;
    case "battle_cancelled": return "攻擊方或攻擊對象已經不在場上,這場戰鬥沒有結算";
    case "attack_stopped": return `${pl}的 ${nameOf(e.demon)} 變成${STATE_NAME[e.status]},不能攻擊(對手仍可反擊)`;
    case "finisher_used": return { text: `${pl}的 ${nameOf(e.demon)} 使用必殺`, cls: "seal" };
    case "demon_harmonized": return `${pl}將 ${nameOf(e.card)} 調和到 ${nameOf(e.demon)}(共 ${e.count} 張)`;
    case "demon_equipped": return `${pl}把 ${nameOf(e.card)} 裝備到${P(e.controller)}的 ${nameOf(e.demon)}`;
    case "seal_set": return `${pl}放置封魔(${nameOf(e.sacrifice)} 送進墓地${e.replaced ? `,換下 ${nameOf(e.replaced)}` : ""})`;
    case "demon_moved": return `${pl}的 ${nameOf(e.demon)} 移到${ZONE[e.zone]}${e.swapped ? `(與 ${nameOf(e.swapped)} 交換)` : ""}`;
    case "attack_declared": return `${pl}的 ${nameOf(e.attacker)} 攻擊${e.target ? ` ${nameOf(e.target)}` : "(對手場上沒有仲魔)"}`;
    case "damage_dealt": return `${P(e.player)}的 ${nameOf(e.demon)} 受到 ${e.amount} 點${ATTR[e.attribute] || ""}傷害(累積 ${e.total})`;
    case "spell_cast": {
      const to = e.target !== null && e.target !== undefined ? `對 ${nameOf(e.target)} `
        : e.target_player !== undefined ? `對${P(e.target_player)}` : "";
      return `${pl}${to}使用降魔 ${nameOf(e.card)}`;
    }
    case "card_trashed": if (e.zone === "play") return `${P(e.player)}打出的 ${nameOf(e.card)} 沒有出場,送進墓地`;
      return `${P(e.player)}${e.zone === "equip" || e.zone === "stack" ? `的 ${nameOf(e.demon)} 身上` : ZONE[e.zone]}的 ${nameOf(e.card)} 被送進墓地`;
    case "hand_discarded": return `${pl}捨掉 ${e.cards.length} 張手牌(${e.cards.map(nameOf).join("、")})`;
    case "demon_returned": return `${pl}的 ${nameOf(e.demon)} 回到手牌`
      + (e.trashed.length ? `,魔裝 ${e.trashed.map(nameOf).join("、")} 送進墓地` : "");
    case "equip_returned": return `${nameOf(e.card)} 從 ${nameOf(e.demon)} 身上回到${P(e.owner)}的手牌`;
    case "effect_faint": return `${nameOf(e.demon)} 因 ${nameOf(e.by)} 的${ATTR[e.attribute] || ""}傷害氣絕`;
    case "damage_nullified": return `${nameOf(e.demon)} 的結界(${ATTR[e.barrier] || e.barrier})使 ${nameOf(e.by)} 的傷害無效`;
    case "damage_removed": return `${P(e.player)}的 ${nameOf(e.demon)} 取下 ${e.amount} 點傷害(累積 ${e.total})`;
    case "counterattack": return `${pl}的 ${nameOf(e.attacker)} 反擊`;
    case "attack_nullified": return `${nameOf(e.demon)} 的結界(${ATTR[e.barrier] || e.barrier})使 ${nameOf(e.by)} 的攻擊無效`;
    case "demon_fainted": return `${pl}的 ${nameOf(e.demon)} 氣絕`;
    case "score_gained": return `${pl}得到 ${e.amount} 點(合計 ${e.total})`;
    case "battle_ended": return null;
    case "game_over": return { text: `${P(e.winner)}勝利(${WIN_REASON[e.reason] || e.reason})`, cls: "turn" };
    case "timed_out": return { text: `${pl}逾時,由系統代為操作`, cls: "debug" };
    case "debug_edit": return { text: `[金手指] ${describeDebug(e)}`, cls: "debug" };
    default: return `${e.type} ${JSON.stringify(e)}`;
  }
}

function describeDebug(e) {
  switch (e.op) {
    case "add_to_hand": return `${P(e.player)}手牌加入 ${nameOfCard(e.card_id)}`;
    case "add_mana": return `${P(e.player)}上魔力場加入 ${nameOfCard(e.card_id)}`;
    case "set_score": return `${P(e.player)}得點設為 ${e.score}`;
    case "set_damage": return `${P(e.player)}的 ${nameOf(e.demon)} 傷害設為 ${e.damage}`;
    case "set_dice": return `接下來的骰子:${e.values.join("、")}`;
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
    const kind = mine.every((e) => e.zone === "equip") ? "魔裝" : mine.every((e) => e.zone !== "equip") ? "魔源" : "卡";
    const detail = [...counts].map(([n, k]) => (k > 1 ? `${n} ×${k}` : n)).join("、");
    lines.push({ type: "_summary", text: `${P(p)}的 ${mine.length} 張${kind}被送進墓地(${detail})` });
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
    case "place_source": return "放置魔源";
    case "summon": return `召喚到${ZONE[c.zone]}`;
    case "harmonize": return `調和到 ${nameOf(c.target)}(${ZONE[target.zone]})`;
    case "equip": return target ? `裝備到${P(target.player)}的 ${nameOf(c.target)}` : `讓墓地的 ${nameOf(c.target)} 回到${ZONE[c.zone]}`;
    case "set_seal": return c.bluff ? "蓋在封魔區(不是封魔,不能翻開)…" : "放置封魔…";
    case "cast_spell": return target ? `對${P(target.player)}${ZONE[target.zone]}的 ${nameOf(c.target)} 使用` : "使用";
    case "use_magic": {
      const def = faceOf(c.demon);
      const name = c.equip !== undefined ? `魔裝 ${nameOf(c.equip)} 的效果(橫置這隻仲魔)` : `魔法 ${def && def.ability ? def.ability.name : ""}`;
      if (!target) return name;
      if (c.target === c.demon) return `${name}:對自己使用`;
      return `${name}:對${P(target.player)}${ZONE[target.zone]}的 ${nameOf(c.target)} 使用`;
    }
    case "swap": {
      if (target.zone === "battle") return "移到備戰區";
      return S.players[target.player].battle ? `與交戰區的 ${nameOf(S.players[target.player].battle.uid)} 交換` : "移到交戰區";
    }
    case "attack": {
      if (c.target !== undefined) return `攻擊備戰區的 ${nameOf(c.target)}`;
      const opp = S.players[1 - S.turn_player];
      return opp.battle ? `攻擊 ${nameOf(opp.battle.uid)}` : "攻擊(對手場上沒有仲魔,直接得點)";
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
    if (c.card === uid) return true;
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
    label: `${nameOfCard(s.card)}(${own.mana_up.includes(s) ? "上" : "下"}魔力場)`,
    fn: () => { const { bluff, ...rest } = cmd; send({ ...rest, sacrifice: s.uid }); },
  }));
  openMenu(x, y, "選擇送進墓地的魔源", items);
}

// 有對象的魔法與降魔:選單只列一項,選了之後到畫面上點對象(使用者要求)。
// 對象欄位依序比對:target(仲魔 / 魔源 / 魔裝)或 target_player(魔力戰士),再來 attack_target。
const PICK_TYPES = new Set(["use_magic", "cast_spell"]);
const PICK_KEYS = ["target", "target_player", "attack_target"];
const pickKeys = (c) => PICK_KEYS.filter((k) => c[k] !== undefined);

function pickLabel(c) {
  if (c.type === "choose") return S.pending.kind === "seal" ? `翻開封魔 ${nameOf(S.pending.seal)}` : PROMPT[S.pending.reason] || "選擇";
  if (c.type === "use_magic") {
    const def = faceOf(c.demon);
    if (c.equip !== undefined) return `使用魔裝 ${nameOf(c.equip)} 的效果(橫置這隻仲魔)`;
    return `使用魔法 ${def && def.ability ? def.ability.name : ""}`;
  }
  return "使用";
}

function menuItems(acts, x, y) {
  const items = [];
  const groups = new Map();
  const necroma = acts.filter((c) => c.type === "equip" && c.zone !== undefined);
  if (necroma.length) items.push({ label: "裝備到墓地的仲魔…", fn: () => necromaMenu(necroma) });
  for (const c of acts) {
    if (necroma.includes(c)) continue;
    if (PICK_TYPES.has(c.type) && pickKeys(c).length) {
      const key = `${c.type}:${c.demon ?? c.card}:${c.equip ?? ""}`;
      if (!groups.has(key)) {
        const g = { label: pickLabel(c), cmds: [], step: 0 };
        groups.set(key, g);
        items.push({ label: g.label, fn: () => startPicking(g) });
      }
      groups.get(key).cmds.push(c);
    } else {
      items.push({ label: cmdLabel(c), fn: () => (c.type === "set_seal" ? sealSacrificeMenu(c, x, y) : send(c)) });
    }
  }
  return items;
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

function pickHint() {
  const key = pickingKey();
  if (S.pending && S.pending.kind === "demon") return `${P(S.pending.player)}:${picking.label},請點選發光的仲魔`;
  const what = key === "target_player" ? "發光的魔力戰士得點區" : key === "attack_target" ? "發光的攻擊對象" : "發光的對象";
  return `${picking.label}:請點選${what}(Esc 或點其他地方取消)`;
}

// 點了一個對象:縮小候選,只剩一個指令時送出
function pickValue(value) {
  const key = pickingKey();
  const left = picking.cmds.filter((c) => c[key] === value);
  if (!left.length) { if (!S.pending) endPicking(); return; }
  if (left.length === 1) { endPicking(); send(left[0]); return; }
  picking = { ...picking, cmds: left, step: picking.step + 1 };
  render();
}

function markTargets() {
  const key = pickingKey();
  if (!key) return;
  for (const c of picking.cmds) {
    const v = c[key];
    const node = key === "target_player" ? document.querySelector(`#side-${v} .mat-info`)
      : document.querySelector(`#board .demon[data-uid="${v}"], #board .card[data-uid="${v}"]`);
    if (node) node.classList.add("targetable");
  }
}

function onCardClick(uid, ev) {
  ev.stopPropagation();
  if (picking) {                                   // 選擇對象中:點對象就縮小候選,點其他地方取消
    if (pickingKey() === "target_player") endPicking();
    else pickValue(uid);
    return;
  }
  selected = uid;
  showDetail(uid);
  renderBoard();
  if (!$("#debug").hidden) renderDebug();
  const acts = actionsFor(uid);
  if (!acts.length) { closeMenu(); return; }
  const { clientX: x, clientY: y } = ev;
  openMenu(x, y, nameOf(uid), menuItems(acts, x, y));
}

async function send(cmd) {
  closeMenu();
  const { player, ...command } = cmd;
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/commands`, { command }, tokenFor(player));
    if (online()) {                                   // 線上房的更新由推送連線送來;連線斷著時才直接用回應
      if (!WS || WS.readyState !== WebSocket.OPEN) onPush({ type: "update", ...data });
      return;
    }
    // 一個回應可能含好幾段(自己的指令,加上 NPC 接著做的每個行動):逐段演出並更新盤面
    for (const step of data.steps || [data]) await applyUpdate(step.state, step.events, true);
  } catch (err) {
    toast(`${err.message}(${err.code})`);
  }
}

// ------------------------------------------------------------------ 等待中的選擇(pending)

let chosen = new Set();     // 「選卡」時已勾選的 uid

function choose(fields) {
  return send({ type: "choose", player: S.pending.player, ...fields });
}

/* 依 pending 的種類在盤面下方顯示選擇面板(見 battle-ui design「等待中的選擇」)。
 * 選仲魔 / 封魔的對象沿用盤面上的點選(picking);其他種類在面板上選。 */
function renderPrompt() {
  const box = $("#prompt");
  const p = S.pending;
  if (!p || S.phase === "game_over" || p.kind === "wait") {
    box.hidden = true;
    if (p && p.kind === "wait") { box.hidden = false; box.replaceChildren(el("span", {}, `等待${P(p.player)}選擇…`)); }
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
    const when = info.after_battle ? "戰鬥結束,回合結束之前"
      : info.card !== undefined && PLAY_ACTION[info.action] ? `對手${PLAY_ACTION[info.action]} ${nameOf(info.card)}`
      : TRIGGER[p.trigger] || p.trigger;
    if (!p.selections.length) {       // 這個時機不能翻開(線上房照樣詢問,對手看不出來):只能回答不翻開
      parts.push(el("span", {}, `${when}:蓋著的 `, el("b", {}, nameOf(p.seal)), " 這個時機不能翻開"),
        btn("不翻開", () => choose({ use: false }), "primary"), el("span", { class: "auto-pass-count" }, autoPassText()));
    } else {
      parts.push(el("span", {}, `${when}:要翻開封魔 `, el("b", {}, nameOf(p.seal)), " 嗎?"),
        btn(needTarget ? "翻開(選對象)" : "翻開", () => (needTarget ? pick() : choose({ use: true })), "primary"),
        btn("不翻開", () => choose({ use: false })));
    }
  } else if (p.kind === "retarget") {
    parts.push(el("span", {}, el("b", {}, nameOf(p.source)), `:${PROMPT[p.reason] || "改選對象"}`),
      btn("在盤面上點選新的對象", pick, "primary"), btn("放棄(不使用效果)", () => choose({ use: false })));
  } else if (p.kind === "option") {
    parts.push(el("span", {}, "起手 7 張沒有魔源:要把手牌洗回牌堆、重抽 7 張嗎?(只能重抽一次)"),
      btn("重抽", () => choose({ option: "redraw" }), "primary"), btn("保留", () => choose({ option: "keep" })));
  } else if (p.kind === "player") {
    parts.push(el("span", {}, PROMPT[p.reason] || "選擇魔力戰士"),
      p.candidates.map((t) => btn(P(t), () => choose({ target_player: t }))));
  } else if (p.kind === "count") {
    parts.push(el("span", {}, `${PROMPT[p.reason] || "選擇數量"}${p.demon ? `(${nameOf(p.demon)})` : ""}`));
    for (let n = p.min; n <= p.max; n++) parts.push(btn(String(n), () => choose({ count: n })));
  } else if (p.kind === "zone") {
    parts.push(el("span", {}, PROMPT[p.reason] || "選擇區域"), p.options.map((z) => btn(ZONE[z], () => choose({ zone: z }))));
  } else if (p.kind === "demon") {
    parts.push(el("span", {}, PROMPT[p.reason] || "選擇仲魔"), btn("在盤面上點選", pick, "primary"));
  } else {      // cards
    const range = p.min === p.max ? `${p.min} 張` : `${p.min}–${p.max} 張`;
    const key = (list) => [...list].sort((a, b) => a - b).join(",");
    const ok = chosen.size >= p.min && chosen.size <= p.max
      && (!p.combos || p.combos.some((c) => key(c) === key(chosen)));     // 合體:只有叫得出仲魔的組合可以選
    const hint = p.reason === "fusion_materials" && p.min === 0 ? ";不選就是不合體" : "";
    parts.push(el("span", {}, `${PROMPT[p.reason] || "選擇卡片"}(${range},已選 ${chosen.size}${hint})`),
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
      el("button", { class: "primary", disabled: ok ? null : "", onclick: (e) => { e.stopPropagation(); choose({ cards: [...chosen] }); } }, "確定"));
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
  return `${Math.max(1, Math.ceil((AUTO_PASS_MS - AUTO_PASS.elapsed) / 1000))} 秒後自動 pass`;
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
  openModal(el("h3", {}, "選擇墓地中要裝上ネクロマ的仲魔"),
    el("div", { class: "grid" }, targets.map((uid) => {
      const n = cardImg(UIDS[uid]);
      n.addEventListener("click", () => {
        const mine = cmds.filter((c) => c.target === uid);
        openModal(el("h3", {}, `${nameOf(uid)} 要放在哪裡?`),
          el("p", {}, mine.map((c) => el("button", { class: "primary", onclick: () => { closeModal(); send(c); } }, ZONE[c.zone])), " ",
            el("button", { onclick: closeModal }, "取消")));
      });
      return n;
    })),
    el("p", {}, el("button", { onclick: closeModal }, "取消")));
}

// ------------------------------------------------------------------ 浮動選單、提示、對話框

function openMenu(x, y, title, items) {
  const menu = $("#menu");
  menu.replaceChildren(el("div", { class: "title" }, title),
    ...items.map((it) => el("button", { onclick: (e) => { e.stopPropagation(); it.fn(); } }, it.label)));
  menu.hidden = false;
  const w = menu.offsetWidth, h = menu.offsetHeight;
  menu.style.left = `${Math.min(x, window.innerWidth - w - 8)}px`;
  menu.style.top = `${Math.min(y, window.innerHeight - h - 8)}px`;
}
function closeMenu() { $("#menu").hidden = true; }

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
  const node = el("div", { class: `card ${extraClass}`, title: def ? `${def.name_zh}(${def.name_ja})` : cardId });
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

function demonNode(d) {
  const node = cardImg(d.cards[d.cards.length - 1]);      // 最上面那張
  if (actionsFor(d.uid).length) node.classList.add("playable");
  if (selected === d.uid) node.classList.add("selected");
  node.addEventListener("click", (ev) => onCardClick(d.uid, ev));
  const left = d.hp - d.damage;
  const badges = [];
  if (d.cards.length > 1) badges.push(el("span", { class: "badge" }, `調和 ×${d.cards.length}`));
  if (STATUS[d.status]) badges.push(el("span", { class: "badge status" }, STATUS[d.status]));
  if (d.barrier) badges.push(el("span", { class: "badge" }, `結界${ATTR[d.barrier]}`));
  if (d.finisher) badges.push(el("span", { class: "badge" }, "必殺"));
  if (d.temp) badges.push(el("span", { class: "badge status" }, "應戰"));
  const holder = demonByUid(d.uid);
  if (holder && d.owner !== holder.player) badges.push(el("span", { class: "badge status" }, `${P(d.owner)}的卡`));
  // 固定大小的格:左邊卡圖(旋轉時也放得下)與傷害標示,右邊預留魔裝欄
  return el("div", { class: `demon ${d.status}`, "data-uid": d.uid },
    el("div", { class: "art" }, node, damageTokens(d.damage)),
    el("div", { class: "equips" }, d.equips.map(equipNode)),
    el("div", { class: "stats" }, `攻 ${d.attack} / HP ${left}`, d.damage ? el("span", { class: "dmg" }, `(傷 ${d.damage})`) : "", ` ・${d.score} 點`),
    el("div", { class: "badges" }, badges));
}

// 傷害標示:一個 = 10 點(card-effects 的 Project Decision);不是 10 的倍數時(只有金手指會)無條件進位
const TOKEN_MAX = 6;
function damageTokens(damage) {
  const n = Math.ceil(damage / 10);
  const box = el("div", { class: "dmg-tokens", title: n ? `傷害標示 ${n} 個(${damage} 點)` : null });
  if (n > TOKEN_MAX) box.append(el("span", { class: "token" }), el("span", { class: "token-count" }, `×${n}`));
  else for (let i = 0; i < n; i++) box.append(el("span", { class: "token" }));
  return box;
}


function modText(def) {
  const f = (v) => (v > 0 ? `+${v}` : `${v}`);
  const parts = [];
  if (def.attack_mod) parts.push(`攻${f(def.attack_mod)}`);
  if (def.hp_mod) parts.push(`HP${f(def.hp_mod)}`);
  return parts.join("\n");
}

// 魔裝:仲魔下方的小卡圖,標出加減值;點選看詳細
function equipNode(e) {
  const node = cardNode(e);
  node.classList.add("mini-card");
  const def = CARDS[e.card];
  const mods = def ? modText(def) : "";
  node.title = `${def ? cardName(def) : e.card}${mods ? `(${mods})` : ""}`;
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
    el("span", { class: "name" }, P(p), S.first_player === p ? "(先攻)" : ""),
    el("span", { class: "score", "data-anchor": `score-${p}` }, `得點 ${ps.score} / 20`));

  let sealCard = null;
  if (ps.seal) sealCard = ps.seal.hidden ? el("div", { class: "card back", title: "封魔(蓋著)" }) : cardNode(ps.seal);
  const seal = el("div", { class: "area seal" },
    el("div", { class: "slot-frame landscape", "data-anchor": `seal-${p}` }, sealCard || el("span", { class: "mat-label" }, "封魔")));

  const battle = el("div", { class: "area battle" },
    el("div", { class: "slot" }, ps.battle ? demonNode(ps.battle) : el("span", { class: "mat-label" }, "仲魔交戰區")));
  const bench = el("div", { class: "area bench" },
    el("div", { class: "bench-slots" }, Array.from({ length: Math.max(2, ps.bench.length) }, (_, i) => i).map((i) => el("div", { class: "slot" }, ps.bench[i] ? demonNode(ps.bench[i]) : null))),
    el("span", { class: "mat-label caption" }, "仲魔備戰區"));

  const manaZone = (key, label, list) => el("div", { class: `area mana ${key}` },
    el("div", { class: "mana-frame" },
      el("div", { class: "mat-label" }, label),
      el("div", { class: "mana-cards", "data-anchor": `${key}-${p}` }, list.map(sourceChip))));
  const pool = ps.pool && (ps.pool.red || ps.pool.blue) ? ` +魔法的魔力(紅 ${ps.pool.red}・藍 ${ps.pool.blue})` : "";
  const up = manaZone("mana-up", `上魔力場 ${manaSummary(ps.mana_up)}${pool}`, ps.mana_up);
  const down = manaZone("mana-down", `下魔力場 ${ps.mana_down.length} 張`, ps.mana_down);
  down.append(el("span", { class: "cycle", title: "回合開始時,下魔力場的魔源回到上魔力場" }, "⟲"));

  const deck = el("div", { class: "area deck" },
    el("div", { class: "slot-frame" },
      ps.deck_count ? el("div", { class: "card back deck-pile", "data-anchor": `deck-${p}`, title: `牌堆 ${ps.deck_count} 張` })
        : el("div", { class: "deck-pile empty", "data-anchor": `deck-${p}` })),
    el("span", { class: "mat-label caption" }, `牌堆 ${ps.deck_count}`));
  const top = ps.trash[ps.trash.length - 1];
  const trashTop = top ? cardImg(top.card) : null;
  const trash = el("div", { class: "area trash" },
    el("div", { class: "slot-frame", "data-anchor": `trash-${p}`, title: "點選查看墓地", onclick: () => showTrash(p) }, trashTop),
    el("span", { class: "mat-label caption" }, `墓地 ${ps.trash.length}`));

  mat.replaceChildren(info, seal, battle, bench, up, down, deck, trash);

  const handCards = Array.isArray(ps.hand) ? ps.hand.map(cardNode)
    : Array.from({ length: ps.hand.count }, () => el("div", { class: "card back" }));
  $(`#hand-row-${p}`).replaceChildren(
    el("span", { class: "hand-label" }, `${P(p)} 手牌 ${handCards.length}`),
    el("div", { class: "hand-cards", "data-anchor": `hand-${p}` }, handCards));
}

// 點墊上的得點區:選擇魔力戰士為對象時使用
function onPlayerClick(p, ev) {
  if (!picking) return;
  ev.stopPropagation();
  if (pickingKey() === "target_player") pickValue(p);
  else endPicking();
}

// 交戰圈:圍住雙方的交戰區,圓心在兩格之間
/* 盤面依視窗縮放:放不下時整個 #board 等比縮小(CSS zoom),高度與寬度都算,下限 BOARD_ZOOM_MIN。
 * 量到的位置(getBoundingClientRect)是縮放後畫面上的;寫回盤面內的樣式時要除以 BOARD_ZOOM(見 positionRing、anim.js)。 */
const BOARD_ZOOM_MIN = 0.75;
let BOARD_ZOOM = 1;

function fitBoard() {
  const board = $("#board"), table = $(".table");
  if (!board || !table || $("#game").hidden) return;
  const rect = board.getBoundingClientRect();
  if (!rect.height) return;
  const naturalH = rect.height / BOARD_ZOOM, naturalW = table.getBoundingClientRect().width / BOARD_ZOOM;
  const layout = $("#layout"), cs = getComputedStyle(layout), px = (v) => parseFloat(v) || 0;
  const availH = window.innerHeight - (rect.top + window.scrollY) - px(cs.paddingBottom);
  // 可用寬度從外層算(不用 #board 自己的寬度:窄視窗直排時它只有內容那麼寬,會讓比例卡住回不來)
  let availW = layout.clientWidth - px(cs.paddingLeft) - px(cs.paddingRight);
  if (cs.flexDirection === "row") availW -= $("#panel").offsetWidth + px(cs.columnGap);
  const zoom = Math.max(BOARD_ZOOM_MIN, Math.min(1, availH / naturalH, availW / naturalW));
  if (Math.abs(zoom - BOARD_ZOOM) < 0.004) return;
  BOARD_ZOOM = zoom;
  board.style.zoom = zoom === 1 ? "" : String(zoom);
}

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
  return `(紅 ${n.red}・藍 ${n.blue}・白 ${n.white})`;
}

function renderBoard() {
  renderSide(0);
  renderSide(1);
  fitBoard();
  positionRing();
  markTargets();
}

function render() {
  renderBoard();
  const over = S.phase === "game_over";
  $("#turn-info").textContent = over ? `對局結束:${P(S.winner)}勝利` : `第 ${S.turn} 回合 ・ ${P(S.turn_player)}的回合`
    + (S.lands.length ? ` ・ 本回合:${S.lands.map((a) => `${ATTR[a]}ランド`).join("、")}` : "");
  $("#hint").textContent = over ? "" : picking ? pickHint()
    : S.pending ? `等待${P(S.pending.player)}選擇`
    : S.must_place_source ? "先攻首回合:請先放置魔源" : "";
  scheduleAutoPass();
  renderPrompt();
  $("#end-turn").disabled = !S.legal.some((c) => c.type === "end_turn");
  $("#toggle-debug").hidden = S.mode !== "local";
  $("#forfeit").hidden = S.mode === "local" || over;
  const away = !over && S.connected && !S.connected[1 - ME()];
  const absent = !over && !!S.unresponsive && S.unresponsive[1 - ME()];      // 對手被判定沒有回應:由自己決定
  const flagged = !over && !!S.unresponsive && S.unresponsive[ME()];
  $("#presence").textContent = absent ? "對手沒有回應" : flagged ? "你已連續逾時,對手可以結束對局"
    : away ? "對手目前沒有連線" : "";
  $("#absence").hidden = !absent;
  renderTimer();
  $("#auto-pass").hidden = !online();                  // 只有線上房會在不能翻開的時機詢問
  $("#auto-pass-box").checked = autoPassOn();
  if (S.mode !== "local") $("#debug").hidden = true;
  if (over) {
    openModal(el("div", { class: "gameover" }, `${P(S.winner)}勝利`),
      el("p", {}, S.win_reason === "forfeit" ? `${P(1 - S.winner)}棄權`
        : S.win_reason === "absent" ? `${P(1 - S.winner)}沒有回應,對局結束` : `勝因:${WIN_REASON[S.win_reason] || S.win_reason}`),
      el("button", { onclick: closeModal }, "查看盤面"), " ",
      el("button", { class: "primary", onclick: leave }, "回首頁"));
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
  node.textContent = `${P(awaited)}剩 ${left} 秒`;
  node.classList.toggle("mine", mine);
  node.classList.toggle("urgent", mine && left <= 10);
}
setInterval(() => { if (S && online() && !$("#game").hidden) renderTimer(); }, 250);

/* animate 為 true 時經動畫管線(見 anim.js):動畫播完才把 S 換成新快照並重繪。
 * 重新整理接回、開局與金手指不播動畫。 */
function applyUpdate(state, events, animate = false) {
  rememberUids(state);
  picking = null;
  chosen = new Set();
  if (!animate || !S || Anim.mode() === "off") {
    S = state;
    appendLog(events);
    render();
    return Promise.resolve();
  }
  return Anim.play(events, S, state, { log: appendLog, render: () => { S = state; render(); } });
}

function showTrash(p) {
  const list = S.players[p].trash;
  openModal(el("h3", {}, `${P(p)}的墓地(${list.length})`),
    el("div", { class: "grid" }, list.length ? list.map((c) => {
      const n = cardImg(c.card);
      n.addEventListener("click", () => showDetail(c.uid));
      return n;
    }) : el("span", { class: "muted" }, "空")),
    el("p", {}, el("button", { onclick: closeModal }, "關閉")));
}

// ------------------------------------------------------------------ 卡片詳細

function costText(m) {
  const parts = [];
  if (m.white) parts.push(`白 ${m.white}`);
  if (m.red) parts.push(`紅 ${m.red}`);
  if (m.blue) parts.push(`藍 ${m.blue}`);
  return parts.join(" + ") || "0";
}

/* 卡片的文字資料(右側面板與放大檢視共用):名稱與卡號、數值表、中譯、卡面原文。
 * extra 插在數值表與效果文之間(右側面板放調和的疊放清單)。 */
function cardInfo(def, extra = null) {
  const rows = [["類型", TYPE[def.type]]];
  if (def.attribute) rows.push(["屬性", ATTR[def.attribute]]);
  if (def.race) rows.push(["種族", def.race]);
  if (def.type !== "source" && def.type !== "seal") rows.push(["費用", costText(def.cost)]);
  if (def.type === "demon") rows.push(["攻 / HP / 得點", `${def.attack} / ${def.hp} / ${def.score}`]);
  if (def.type === "equip") rows.push(["加減", `攻 ${def.attack_mod ?? "—"} / HP ${def.hp_mod ?? "—"}`]);
  if (def.ability) {
    const a = def.ability;
    rows.push(["能力", a.kind === "barrier" ? `結界${ATTR[a.barrier_attribute]}` : `${a.kind === "magic" ? "魔法" : "必殺"} ${a.name || ""}`]);
  }
  if (def.source_gain) rows.push(["魔力", costText(def.source_gain)]);
  return {
    head: el("div", { class: "detail-info" },
      el("div", { class: "name" }, def.name_zh, " ", el("span", { class: "zh" }, def.name_ja)),
      el("div", { class: "muted" }, def.id, def.verified ? "" : "(資料未核對)"),
      el("table", {}, rows.map(([k, v]) => el("tr", {}, el("td", { class: "muted" }, k), el("td", {}, v))))),
    body: [
      extra,
      def.effect_zh ? el("div", { class: "effect" }, def.effect_zh) : null,
      def.effect_ja ? el("div", { class: "effect ja", title: "卡面原文(規則以原文為準)" }, def.effect_ja) : null,
      !def.implemented ? el("p", { class: "muted" }, "此卡效果尚未支援") : null].filter(Boolean),
  };
}

function showDetail(uid) {
  const def = faceOf(uid);
  if (!def) return;
  const art = cardImg(def.id, "detail-art");
  art.title = "點選放大";
  art.addEventListener("click", () => zoomCard(def.id));
  // 調和的仲魔:列出疊放的每一張(底下在前,最後一張是最上面,能力看它),點選放大
  const found = S && demonByUid(uid);
  const stack = found && found.demon.cards.length > 1
    ? el("div", { class: "detail-stack" }, el("span", { class: "muted" }, "疊放(右邊是最上面)"),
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
    Object.values(CARDS).map((c) => el("option", { value: `${c.id} ${c.name_zh}`, label: c.name_ja })));
  const search = el("input", { class: "search", list: "debug-cards", placeholder: "卡號或卡名" });
  const pickId = () => {
    const v = search.value.trim();
    const hit = Object.values(CARDS).find((c) => v.startsWith(c.id) || c.name_ja === v || c.name_zh === v);
    if (!hit) { toast("找不到這張卡"); return null; }
    return hit.id;
  };
  const sourceButtons = Object.entries(SOURCE_CHIP).map(([id, [text]]) =>
    el("button", { onclick: () => debug({ op: "add_mana", player: debugPlayer, card: id }) }, `+${text}`));
  const score = el("input", { type: "number", min: 0, max: 19, value: S.players[debugPlayer].score });
  const demon = selected !== null ? demonByUid(selected) : null;
  const damage = el("input", { type: "number", min: 0, value: demon ? demon.demon.damage : 0 });
  const dice = el("input", { class: "search", placeholder: "接下來的點數,例 3 6 1" });
  box.replaceChildren(
    el("h3", {}, "金手指"),
    el("div", { class: "row" }, "對象", playerSel),
    el("div", { class: "row" }, search, list,
      el("button", { onclick: () => { const id = pickId(); if (id) debug({ op: "add_to_hand", player: debugPlayer, card: id }); } }, "加進手牌")),
    el("div", { class: "row" }, "上魔力場", sourceButtons),
    el("div", { class: "row" }, "得點", score,
      el("button", { onclick: () => debug({ op: "set_score", player: debugPlayer, score: Number(score.value) }) }, "設定")),
    el("div", { class: "row" }, "骰子", dice,
      el("button", { onclick: () => {
        const values = dice.value.split(/[^1-6]+/).filter(Boolean).map(Number);
        if (values.length) debug({ op: "set_dice", values });
      } }, "指定")),
    demon
      ? el("div", { class: "row" }, `${nameOf(demon.demon.uid)} 傷害`, damage,
        el("button", { onclick: () => debug({ op: "set_damage", demon: demon.demon.uid, damage: Number(damage.value) }) }, "設定"))
      : el("div", { class: "row muted" }, "點選場上仲魔可調整傷害"));
}

async function debug(op) {
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/debug`, op, anyToken());
    applyUpdate(data.state, data.events);
  } catch (err) {
    toast(`${err.message}(${err.code})`);
  }
}

// ------------------------------------------------------------------ 首頁與進出對局

function show(section) {
  $("#home").hidden = section !== "home";
  $("#waiting").hidden = section !== "waiting";
  $("#game").hidden = section !== "game";
  $("#builder").hidden = section !== "builder";
}

/* 首頁的牌組選單:預組 + 存在瀏覽器裡、合乎構築規則的自訂牌組。選項的值是 preset:<id> 或 saved:<id>。 */
function refreshDeckSelects() {
  const saved = DeckStore.list().filter((d) => validateDeckCards(d.cards).length === 0);
  ["#deck-0", "#deck-1"].forEach((sel, i) => {
    const before = $(sel).value;
    $(sel).replaceChildren(
      ...PRESETS.map((d) => el("option", { value: `preset:${d.id}` }, `${d.name}(${d.count} 張)`)),
      ...saved.map((d) => el("option", { value: `saved:${d.id}` }, `★ ${d.name}(${deckTotal(d.cards)} 張)`)));
    const values = [...$(sel).options].map((o) => o.value);
    $(sel).value = values.includes(before) ? before : values[Math.min(i, values.length - 1)];
  });
}

function deckSpec(value) {
  if (value.startsWith("saved:")) {
    const d = DeckStore.get(value.slice(6));
    return { name: d.name, cards: d.cards };
  }
  return value.slice(7);
}

function refreshModeLabels() {
  const mode = $("#mode").value;
  $("#deck-label-0").textContent = mode === "local" ? "玩家 1 的牌組" : "你的牌組";
  $("#deck-label-1").textContent = mode === "npc" ? "NPC 的牌組" : "玩家 2 的牌組";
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
  const first = $("#first").value;
  const body = { mode: $("#mode").value, decks: [deckSpec($("#deck-0").value), deckSpec($("#deck-1").value)] };
  if (first !== "") body.first_player = Number(first);
  try {
    const data = await api("POST", "/api/rooms", body);
    SESSION = { code: data.code, tokens: data.player_tokens, mode: data.mode, seat: 0 };
    saveSession();
    const [first, ...rest] = data.steps || [data];
    enterGame(first.state, first.events);
    for (const step of rest) await applyUpdate(step.state, step.events, true);      // NPC 先攻的第一個回合
  } catch (err) {
    $("#home-error").textContent = `${err.message}(${err.code})`;
  }
}

// ------------------------------------------------------------------ 線上房

async function hostOnline() {
  try {
    const timer = $("#timer-choice").value;
    const data = await api("POST", "/api/rooms", { mode: "online", decks: [deckSpec($("#deck-0").value)],
      timer_seconds: timer === "" ? null : Number(timer) });
    SESSION = { code: data.code, tokens: data.player_tokens, mode: "online", seat: data.seat };
    saveSession();
    openOnline();
  } catch (err) {
    $("#home-error").textContent = `${err.message}(${err.code})`;
  }
}

async function joinOnline() {
  const code = $("#room-code").value.trim().toUpperCase();
  if (!code) { $("#home-error").textContent = "請輸入房號"; return; }
  try {
    const data = await api("POST", `/api/rooms/${code}/join`, { deck: deckSpec($("#deck-0").value) });
    SESSION = { code: data.code, tokens: data.player_tokens, mode: "online", seat: data.seat };
    saveSession();
    history.replaceState(null, "", location.pathname);          // 用過的加入連結不留在網址列
    openOnline();
  } catch (err) {
    $("#home-error").textContent = `${err.message}(${err.code})`;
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
  showWaiting("連線中…");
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
      $("#home-error").textContent = ev.code === 4404 ? "雙方都沒有回應,房間已關閉" : "對局已不存在";
      return;
    }
    if (!$("#game").hidden) $("#presence").textContent = "連線中斷,重新連線中…";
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
  if (state.waiting) { showWaiting("等待對手加入…"); return; }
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
  if (!window.confirm("確定要投降嗎?對手會獲勝。")) return;
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/forfeit`, undefined, SESSION.tokens[0]);
    if (!online() || !WS || WS.readyState !== WebSocket.OPEN) {
      if (online()) onPush({ type: "update", ...data }); else await applyUpdate(data.state, data.events, true);
    }
  } catch (err) {
    toast(`${err.message}(${err.code})`);
  }
}

// 對手被判定沒有回應時的選擇:end 結束對局(自己獲勝)、wait 繼續等
async function answerAbsence(action) {
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/absence`, { action }, SESSION.tokens[0]);
    if (!WS || WS.readyState !== WebSocket.OPEN) onPush({ type: "update", ...data });
  } catch (err) {
    toast(`${err.message}(${err.code})`);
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

async function init() {
  const [cards, decks] = await Promise.all([api("GET", "/api/cards"), api("GET", "/api/decks")]);
  for (const c of cards) CARDS[c.id] = c;
  PRESETS = decks;
  refreshDeckSelects();
  refreshModeLabels();
  $("#mode").addEventListener("change", refreshModeLabels);
  $("#open-builder").addEventListener("click", () => Builder.open(null));
  $("#start").addEventListener("click", startGame);
  $("#host").addEventListener("click", hostOnline);
  $("#join").addEventListener("click", joinOnline);
  $("#room-code").addEventListener("keydown", (e) => { if (e.key === "Enter") joinOnline(); });
  $("#waiting-cancel").addEventListener("click", cancelWaiting);
  $("#waiting-copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(joinLink()); toast("已複製加入連結"); } catch (_) { $("#waiting-link").select(); }
  });
  $("#forfeit").addEventListener("click", forfeit);
  $("#auto-pass-box").addEventListener("change", (e) => {
    try { localStorage.setItem(AUTO_PASS_KEY, e.target.checked ? "on" : "off"); } catch (_) { /* 只在本次有效 */ }
    if (S) { scheduleAutoPass(); renderPrompt(); }
  });
  $("#absence-end").addEventListener("click", () => answerAbsence("end"));
  $("#absence-wait").addEventListener("click", () => answerAbsence("wait"));
  $("#resume").addEventListener("click", async () => {
    if (!(await resumeGame(loadSession()))) { $("#resume").hidden = true; $("#home-error").textContent = "對局已不存在"; }
  });
  $("#end-turn").addEventListener("click", () => send({ type: "end_turn", player: S.awaited }));
  $("#leave").addEventListener("click", leave);
  const motionBtn = $("#motion");
  const MOTION_LABEL = { normal: "演出:標準", fast: "演出:快", off: "演出:關" };
  motionBtn.textContent = MOTION_LABEL[Anim.mode()];
  motionBtn.addEventListener("click", () => {
    const order = ["normal", "fast", "off"];
    Anim.setMode(order[(order.indexOf(Anim.mode()) + 1) % order.length]);
    motionBtn.textContent = MOTION_LABEL[Anim.mode()];
  });
  $("#toggle-debug").addEventListener("click", () => { $("#debug").hidden = !$("#debug").hidden; if (!$("#debug").hidden) renderDebug(); });
  window.addEventListener("resize", () => { fitBoard(); positionRing(); });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal" || $("#modal").classList.contains("zoom")) closeModal(); });
  document.addEventListener("click", (e) => { if (!$("#menu").contains(e.target)) { closeMenu(); endPicking(); } });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeMenu(); closeModal(); endPicking(); } });

  const invited = new URLSearchParams(location.search).get("room");
  if (invited) {                                        // 加入連結:帶到首頁的線上模式,房號先填好
    $("#mode").value = "online";
    $("#room-code").value = invited.toUpperCase();
    refreshModeLabels();
    $("#resume").hidden = !loadSession();
    show("home");
    return;
  }
  const saved = loadSession();
  if (saved && (await resumeGame(saved))) return;
  show("home");
}

init().catch((err) => {
  document.body.prepend(el("p", { class: "error" }, `載入失敗:${err.message}`));
});

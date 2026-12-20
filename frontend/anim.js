/* 事件動畫管線(見 battle-ui design「事件動畫管線」)。
 *
 *   量測舊盤面 -> 時間軸(在舊盤面上依事件順序演出過程)-> 重繪新快照 -> FLIP 移動
 *
 * 離場的東西(氣絕、用完的降魔、送墓的魔源)在時間軸以複製品演出;出場與換位置的東西在重繪後
 * 由前後位置差補移動。動畫只讀事件與前後兩份快照,規則判斷一律在伺服器。
 * 任何中斷(跳過、逾時、例外)都以重繪收尾。
 * 依賴 app.js 的全域:cardImg、damageTokens、UIDS、CARDS、paidTo。
 */
"use strict";

const Anim = (() => {
  const MOTION_KEY = "dc-motion";
  // 標準時間(ms);「快」或排隊落後時減半
  const T = { hold: 1000, move: 400, lunge: 350, hit: 600, banner: 800, glow: 400, fly: 450 };
  const STEP_LIMIT = 4000;   // 單格保底(標準),超過就直接進下一格

  let queue = Promise.resolve();
  let pending = 0;
  let active = [];            // 目前這格的 Animation 與等待,跳過時一次結束
  let skipping = false;       // 跳過目前這格:之後的動畫與等待都立即完成,到下一格才恢復
  let ctx = null;             // 播放中的批次狀態

  // ---------------------------------------------------------------- 設定

  function mode() {
    let v = null;
    try { v = localStorage.getItem(MOTION_KEY); } catch (_) { /* 無法存取時用預設 */ }
    if (v === "normal" || v === "fast" || v === "off") return v;
    const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    return reduce ? "off" : "normal";
  }
  function setMode(v) {
    try { localStorage.setItem(MOTION_KEY, v); } catch (_) { /* 只在本次有效 */ }
  }
  const ms = (key) => T[key] * (ctx && ctx.fast ? 0.5 : 1);

  // ---------------------------------------------------------------- 基本工具

  const fx = () => document.getElementById("fx-layer");
  const shield = () => document.getElementById("anim-shield");
  const byUid = (uid) => document.querySelector(`#board [data-uid="${uid}"]`);
  const anchor = (name) => document.querySelector(`#board [data-anchor="${name}"]`);
  const boardZoom = () => (typeof BOARD_ZOOM === "number" ? BOARD_ZOOM : 1);
  const rectOf = (node) => (node ? node.getBoundingClientRect() : null);

  function run(node, keyframes, duration, opts = {}) {
    const a = node.animate(keyframes, { duration, easing: "ease-in-out", fill: "forwards", ...opts });
    if (skipping) a.finish();
    else active.push(a);
    return a.finished.catch(() => {});
  }

  function wait(duration) {
    return new Promise((resolve) => {
      if (skipping) { resolve(); return; }
      const t = setTimeout(resolve, duration);
      active.push({ finish: () => { clearTimeout(t); resolve(); } });
    });
  }

  function skip() {
    skipping = true;
    const list = active;
    active = [];
    for (const a of list) {
      try { a.finish(); } catch (_) { /* 已結束 */ }
    }
  }

  function ghostAt(node, rect) {
    node.classList.add("fx-ghost");
    Object.assign(node.style, { left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
    fx().append(node);
    return node;
  }

  function cardGhost(cardId, rect) {
    const node = cardId ? cardImg(cardId) : document.createElement("div");
    if (!cardId) node.className = "card back";
    return ghostAt(node, rect);
  }

  function centerRect() {
    const w = 185, h = 185 * 123 / 84;      // 固定大小,不隨盤面卡片尺寸變化
    return new DOMRect((window.innerWidth - w) / 2, (window.innerHeight - h) / 2, w, h);
  }

  // 把複製品固定在 rect(取消之前的 transform),之後的移動以它為起點
  function settle(node, rect) {
    Object.assign(node.style, { left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
    node.getAnimations().forEach((a) => a.cancel());
  }

  function moveTo(node, from, to, duration) {
    const dx = to.left + to.width / 2 - (from.left + from.width / 2);
    const dy = to.top + to.height / 2 - (from.top + from.height / 2);
    const s = to.width / from.width;
    return run(node, [{ transform: "none" }, { transform: `translate(${dx}px, ${dy}px) scale(${s})` }], duration);
  }

  function floatText(target, text, cls) {
    const r = rectOf(target);
    if (!r) return Promise.resolve();
    const node = ghostAt(document.createElement("div"), new DOMRect(r.left, r.top + r.height / 3, r.width, 30));
    node.className = `fx-ghost fx-float ${cls}`;
    node.textContent = text;
    return run(node, [{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "translateY(-10px)", offset: 0.3 },
      { opacity: 0, transform: "translateY(-30px)" }], ms("hit")).then(() => node.remove());
  }

  function hide(node) { if (node) node.style.visibility = "hidden"; }

  function trashOf(uid) {
    const p = ctx.next.players.findIndex((ps) => ps.trash.some((c) => c.uid === uid));
    return p >= 0 ? p : null;
  }

  // ---------------------------------------------------------------- 演出

  // 出牌聚焦:卡從原位置放大到中央停留。leave 決定之後怎麼收:
  //   "flip"  留在中央,重繪後真正的卡由 FLIP 從中央滑到目的地
  //   node    飛到該元素(調和、魔裝)後消失
  //   "keep"  留在中央(降魔,之後飛進墓地)
  async function showcase(uid, cardId, from, leave) {
    clearLeftovers();
    const start = rectOf(from) || centerRect();
    hide(from);
    const ghost = cardGhost(cardId, start);
    ghost.classList.add("fx-showcase");
    const c = centerRect();
    await moveTo(ghost, start, c, ms("move"));
    settle(ghost, c);
    await wait(ms("hold"));
    if (leave === "flip") {
      ctx.origins[uid] = c;
      ctx.leftovers.push(ghost);
    } else if (leave === "keep") {
      ctx.leftovers.push(ghost);
      return ghost;
    } else {
      const to = rectOf(leave);
      if (to) {
        ctx.origins[uid] = to;
        await moveTo(ghost, c, to, ms("fly"));
      }
      ghost.remove();
    }
    return ghost;
  }

  function clearLeftovers() {
    for (const g of ctx.leftovers) g.remove();
    ctx.leftovers = [];
  }

  // conceal:飛走的是 node 本身(先藏起來);牌堆還留在原位時傳 false
  async function flyToTrash(node, cardId, player, conceal = true) {
    const from = rectOf(node);
    const to = rectOf(anchor(`trash-${player}`));
    if (!from || !to) return;
    if (conceal) hide(node);
    const g = cardGhost(cardId, from);
    await moveTo(g, from, to, ms("fly"));
    g.remove();
  }

  async function glow(node, cls = "fx-glow") {
    if (!node) return;
    node.classList.add(cls);
    await wait(ms("glow"));
    node.classList.remove(cls);
  }

  async function lunge(attackerUid, targetUid, player) {
    const a = byUid(attackerUid);
    const t = targetUid != null ? byUid(targetUid) : anchor(`score-${1 - player}`);
    if (!a || !t) return;
    const ra = rectOf(a), rt = rectOf(t);
    const z = boardZoom();      // 盤面縮放時,量到的是畫面上的距離;盤面內的位移要換回縮放前的單位
    const dx = (rt.left + rt.width / 2 - (ra.left + ra.width / 2)) * 0.6 / z;
    const dy = (rt.top + rt.height / 2 - (ra.top + ra.height / 2)) * 0.6 / z;
    a.style.zIndex = 30;
    await run(a, [{ transform: "none" }, { transform: `translate(${dx}px, ${dy}px)`, offset: 0.5 }, { transform: "none" }],
      ms("lunge") * 2, { fill: "none" });
    a.style.zIndex = "";
  }

  function patchStats(uid, total) {
    const node = byUid(uid);
    const d = ctx.demons[uid];
    if (!node || !d) return;
    const tokens = node.querySelector(".dmg-tokens");
    if (tokens) tokens.replaceWith(damageTokens(total));
    const stats = node.querySelector(".stats");
    if (!stats) return;
    stats.replaceChildren(...statsNodes(d, total));
  }

  async function hit(uid, text, cls, total) {
    const node = byUid(uid);
    if (!node) return;
    patchStats(uid, total);
    const shake = cls === "dmg"
      ? run(node, [{ transform: "none" }, { transform: "translateX(-6px)" }, { transform: "translateX(6px)" },
        { transform: "translateX(-4px)" }, { transform: "none" }], ms("hit") / 2, { fill: "none" })
      : Promise.resolve();
    await Promise.all([shake, floatText(node, text, cls)]);
  }

  async function nullified(uid) {
    const node = byUid(uid);
    if (!node) return;
    await Promise.all([glow(node, "fx-barrier"), floatText(node, t("anim.nullified"), "nullify")]);
  }

  async function banner(text) {
    const node = ghostAt(document.createElement("div"), new DOMRect(0, window.innerHeight / 2 - 40, window.innerWidth, 80));
    node.className = "fx-ghost fx-banner";
    node.textContent = text;
    await run(node, [{ opacity: 0, transform: "scaleY(0.2)" }, { opacity: 1, transform: "none", offset: 0.2 },
      { opacity: 1, transform: "none", offset: 0.8 }, { opacity: 0 }], ms("banner"));
    node.remove();
  }

  // ---------------------------------------------------------------- 事件對應表

  const STEPS = {
    source_placed: (e) => showcase(e.card, UIDS[e.card], byUid(e.card), "flip"),
    demon_summoned: (e) => showcase(e.card, UIDS[e.card], byUid(e.card), "flip"),
    demon_harmonized: (e) => showcase(e.card, UIDS[e.card], byUid(e.card), byUid(e.demon)),
    demon_equipped: (e) => showcase(e.card, UIDS[e.card], byUid(e.card), "flip"),
    seal_set: async (e) => {
      const ps = ctx.prev.players[e.player];
      const seal = ctx.next.players[e.player].seal;
      const handUids = Array.isArray(ps.hand) ? ps.hand.map((c) => c.uid) : [];
      const sealUid = seal && seal.uid !== undefined ? seal.uid : null;
      const from = sealUid != null && handUids.includes(sealUid) ? byUid(sealUid) : null;
      await flyToTrash(byUid(e.sacrifice), UIDS[e.sacrifice], trashOf(e.sacrifice) ?? e.player);
      if (e.replaced != null) {
        const old = anchor(`seal-${e.player}`);
        await flyToTrash(old && old.querySelector(".card"), UIDS[e.replaced], trashOf(e.replaced) ?? e.player);
      }
      await showcase(sealUid ?? "seal", sealUid != null ? UIDS[sealUid] : null, from, anchor(`seal-${e.player}`));
    },
    spell_cast: async (e) => {
      const ghost = await showcase(e.card, UIDS[e.card], byUid(e.card), "keep");
      ctx.spell = { ghost, player: trashOf(e.card) ?? e.player };
      if (e.target_player !== undefined) await glow(anchor(`score-${e.target_player}`));
      else await glow(byUid(e.target));
    },
    // 金幣、水晶飛進墓地;寶石與回手牌的天然石由重繪後的 FLIP 移動
    mana_paid: (e) => Promise.all(e.sources.filter((u) => paidTo(u) === "trash").map((u) => flyToTrash(byUid(u), UIDS[u], trashOf(u) ?? e.player))),
    // 以降魔發動的攻擊:降魔先飛進墓地,再演出戰鬥(使用者要求)
    attack_declared: async (e) => { await finishSpell(); await lunge(e.attacker, e.target, e.player); },
    counterattack: async (e) => {
      if (e.first) await Promise.all([glow(byUid(e.attacker)), floatText(byUid(e.attacker), t("anim.first_strike"), "magic")]);
      await lunge(e.attacker, e.target, e.player);
    },
    damage_dealt: (e) => hit(e.demon, `−${e.amount}`, "dmg", e.total),
    damage_removed: (e) => hit(e.demon, `+${e.amount}`, "heal", e.total),
    magic_used: async (e) => {
      const node = byUid(e.demon);
      await Promise.all([glow(node), floatText(node, e.equip !== undefined && UIDS[e.equip] ? nameOfCard(UIDS[e.equip]) : magicText(e.magic), "magic")]);
      if (e.target !== null && e.target !== undefined && e.target !== e.demon) await glow(byUid(e.target));
      if (e.target_player !== undefined) await glow(anchor(`score-${e.target_player}`));
    },
    magic_nullified: (e) => nullified(e.demon),
    attack_nullified: (e) => nullified(e.demon),
    damage_nullified: (e) => nullified(e.demon),
    demon_fainted: async (e) => {
      const node = byUid(e.demon);
      const from = rectOf(node);
      if (!from) return;
      hide(node);
      await Promise.all(e.cards.map(async (u, i) => {
        const p = trashOf(u) ?? e.player;
        const to = rectOf(anchor(`trash-${p}`));
        if (!to) return;
        const g = cardGhost(UIDS[u], i === 0 ? from : new DOMRect(from.left + 8 * i, from.top + 8 * i, from.width, from.height));
        await moveTo(g, from, to, ms("fly"));
        g.remove();
      }));
    },
    score_gained: async (e) => {
      const node = anchor(`score-${e.player}`);
      if (!node) return;
      node.textContent = t("ui.score", { score: e.total });
      await Promise.all([
        run(node, [{ transform: "none" }, { transform: "scale(1.5)" }, { transform: "none" }], ms("hit"), { fill: "none" }),
        floatText(node, `+${e.amount}`, "score"),
      ]);
    },
    // 效果送墓地(連續的 card_trashed 由 GROUPS 一起演出)
    card_trashed: (e) => {
      const slot = e.zone === "seal" ? anchor(`seal-${e.player}`) : null;       // 蓋著的卡:看不到內容時沒有 uid
      return flyToTrash(slot ? slot.querySelector(".card") : byUid(e.card), UIDS[e.card], e.owner);
    },
    hand_discarded: (e) => Promise.all(e.cards.map((u) => flyToTrash(byUid(u), UIDS[u], trashOf(u) ?? e.player))),
    // 牌堆上方的卡依序翻開飛進墓地
    deck_discarded: async (e) => {
      const deck = anchor(`deck-${e.player}`);
      await Promise.all(e.cards.map(async (u, i) => {
        await new Promise((r) => setTimeout(r, Math.min(i, 8) * ms("fly") * 0.25));
        await flyToTrash(deck, UIDS[u], trashOf(u) ?? e.player, false);
      }));
    },
    deck_peeked: (e) => glow(anchor(`deck-${e.player}`)),
    deck_reordered: (e) => glow(anchor(`deck-${e.player}`)),
    // 翻開給雙方看:加入手牌的留在中央、重繪後滑進手牌,其他的飛回牌堆
    deck_revealed: async (e) => {
      const deck = anchor(`deck-${e.player}`);
      const at = rectOf(deck);
      await showcase(e.cards[0], e.card_ids[0], null, e.taken ? "flip" : deck);
      if (!e.taken && at) delete ctx.origins[e.cards[0]];
    },
    // 從墓地收回:重繪後由 FLIP 從墓地移到手牌
    demon_salvaged: (e) => {
      const from = rectOf(anchor(`trash-${e.owner}`));
      if (from) ctx.origins[e.card] = from;
      return glow(anchor(`trash-${e.owner}`));
    },
    mana_gained: (e) => (e.color === "white" ? floatText(byUid(e.by), t("anim.mana_white", { n: e.amount }), "magic") : undefined),
    scores_reset: () => {
      for (const p of [0, 1]) {
        const node = anchor(`score-${p}`);
        if (node) node.textContent = t("ui.score", { score: 0 });
      }
      return banner(t("anim.scores_reset"));
    },
    demon_returned: async (e) => {
      const node = byUid(e.demon);
      await glow(node);
      const from = rectOf(node);
      if (from) for (const u of e.cards) ctx.origins[u] = from;      // 重繪後由 FLIP 從場上移到手牌
      await Promise.all(e.trashed.map((u) => flyToTrash(byUid(u), UIDS[u], trashOf(u) ?? e.player)));
    },
    // 放回牌堆:魔裝飛進墓地,卡縮回牌堆(所有者的)
    demon_to_deck: async (e) => {
      const node = byUid(e.demon);
      await glow(node);
      const from = rectOf(node), found = demonByUid(e.demon);
      const to = rectOf(anchor(`deck-${found ? found.demon.owner : e.player}`));
      await Promise.all(e.trashed.map((u) => flyToTrash(byUid(u), UIDS[u], trashOf(u) ?? e.player)));
      if (!from || !to) return;
      hide(node);
      const g = cardGhost(UIDS[e.cards[e.cards.length - 1]], from);
      await moveTo(g, from, to, ms("fly"));
      g.remove();
    },
    demon_granted: (e) => Promise.all([glow(byUid(e.demon), e.what === "guard" ? "fx-barrier" : "fx-glow"),
      floatText(byUid(e.demon), t(`anim.${e.what}`), "magic")]),
    equip_returned: (e) => glow(byUid(e.card)),
    effect_faint: async (e) => {
      const node = byUid(e.demon);
      await Promise.all([glow(node), floatText(node, t("anim.faint"), "dmg")]);
    },
    turn_started: (e) => banner(t("anim.turn", { turn: e.turn, player: t("ui.player_n", { n: e.player + 1 }) })),
    dice_rolled: (e) => dice(e.value),
    seal_flipped: async (e) => {
      await finishSpell();
      const slot = anchor(`seal-${e.player}`);
      const ghost = await showcase(e.card, UIDS[e.card], slot && slot.querySelector(".card"), "keep");
      ctx.spell = { ghost, player: trashOf(e.card) ?? e.player };
      if (e.target !== undefined) await glow(byUid(e.target));
    },
    demon_trashed: (e) => STEPS.demon_fainted(e),
    stat_modified: (e) => {
      const f = (v) => (v > 0 ? `+${v}` : `${v}`);
      const text = [e.attack ? t("ui.mod.attack", { v: f(e.attack) }) : "", e.hp ? t("ui.mod.hp", { v: f(e.hp) }) : ""].filter(Boolean).join(" ");
      return Promise.all([glow(byUid(e.demon)), floatText(byUid(e.demon), text, e.attack < 0 ? "dmg" : "heal")]);
    },
    attack_set: (e) => Promise.all([glow(byUid(e.demon)), floatText(byUid(e.demon), t("anim.attack_set", { attack: e.attack }), "magic")]),
    finisher_used: (e) => Promise.all([glow(byUid(e.demon)), floatText(byUid(e.demon), t("ui.badge.finisher"), "magic")]),
    demon_taken: (e) => Promise.all([glow(byUid(e.demon)), floatText(byUid(e.demon), t("anim.negotiated"), "magic")]),
    land_set: (e) => banner(t("term.land", { attr: ATTR[e.attribute] })),
    spell_nullified: () => banner(t("anim.spell_nullified")),
    battle_nullified: () => banner(t("anim.battle_nullified")),
    counters_moved: (e) => Promise.all([hit(e.source, `+${e.amount}`, "heal", e.source_total), hit(e.demon, `−${e.amount}`, "dmg", e.total)]),
  };

  // 骰子:中央跳出點數
  async function dice(value) {
    const size = 110;
    const node = ghostAt(document.createElement("div"),
      new DOMRect((window.innerWidth - size) / 2, (window.innerHeight - size) / 2, size, size));
    node.className = "fx-ghost fx-dice";
    node.textContent = String(value);
    await run(node, [{ opacity: 0, transform: "rotate(-200deg) scale(0.3)" }, { opacity: 1, transform: "none", offset: 0.35 },
      { opacity: 1, transform: "none", offset: 0.85 }, { opacity: 0 }], ms("banner") * 1.3);
    node.remove();
  }

  const GROUPS = {
    card_trashed: (es) => Promise.all(es.map((e) => STEPS.card_trashed(e))),
  };

  // 時間軸最後:還在中央的降魔飛進墓地
  async function finishSpell() {
    if (!ctx.spell) return;
    const { ghost, player } = ctx.spell;
    ctx.spell = null;
    ctx.leftovers = ctx.leftovers.filter((g) => g !== ghost);
    const to = rectOf(anchor(`trash-${player}`));
    if (to) await moveTo(ghost, centerRect(), to, ms("fly"));
    ghost.remove();
  }

  // ---------------------------------------------------------------- 量測與 FLIP

  function measure() {
    const rects = {};
    for (const node of document.querySelectorAll("#board [data-uid]")) rects[node.dataset.uid] = node.getBoundingClientRect();
    const anchors = {};
    for (const node of document.querySelectorAll("#board [data-anchor]")) anchors[node.dataset.anchor] = node.getBoundingClientRect();
    return { rects, anchors };
  }

  const ROT = { ready: 0, tapped: 90, asleep: 180 };

  function flip(before) {
    const drawn = {};
    for (const e of ctx.events) if (e.type === "card_drawn" && e.card !== undefined) drawn[e.card] = e.player;
    const jobs = [];
    const moving = new Set();
    for (const node of document.querySelectorAll("#board [data-uid]")) {
      const uid = node.dataset.uid;
      // 外層(例如魔裝所在的仲魔)已在移動時,內層跟著走,不再另算
      const outer = node.parentElement.closest("[data-uid]");
      if (outer && moving.has(outer)) continue;
      let from = ctx.origins[uid] || before.rects[uid];
      if (!from && drawn[uid] !== undefined) from = before.anchors[`deck-${drawn[uid]}`];
      if (!from) continue;
      const to = node.getBoundingClientRect();
      const z = boardZoom();    // 同 lunge:盤面內的位移換回縮放前的單位(比例 s 不受影響)
      const dx = (from.left - to.left) / z, dy = (from.top - to.top) / z;
      const s = from.width / to.width;
      if (Math.abs(dx) < 2 && Math.abs(dy) < 2 && Math.abs(s - 1) < 0.02) continue;
      moving.add(node);
      node.style.zIndex = 20;
      jobs.push(run(node, [{ transform: `translate(${dx}px, ${dy}px) scale(${s})`, transformOrigin: "top left" },
        { transform: "none", transformOrigin: "top left" }], ms("move"), { fill: "none" })
        .then(() => { node.style.zIndex = ""; }));
    }
    // 橫置 / 沉睡的轉向
    for (const [uid, d] of Object.entries(ctx.demonsNext)) {
      const old = ctx.demons[uid];
      if (!old || old.status === d.status) continue;
      const card = byUid(uid) && byUid(uid).querySelector(".art > .card");
      if (!card) continue;
      jobs.push(run(card, [{ transform: `rotate(${ROT[old.status]}deg)` }, { transform: `rotate(${ROT[d.status]}deg)` }],
        ms("move"), { fill: "none" }));
    }
    return Promise.all(jobs);
  }

  function demonsOf(state) {
    const out = {};
    for (const ps of state.players) for (const d of [ps.battle, ...ps.bench]) if (d) out[d.uid] = d;
    return out;
  }

  // ---------------------------------------------------------------- 播放

  function withLimit(promise) {
    return Promise.race([promise, new Promise((r) => setTimeout(r, STEP_LIMIT * (ctx.fast ? 0.5 : 1)))]);
  }

  async function playBatch(events, prev, next, hooks) {
    ctx = {
      events, prev, next, origins: {}, leftovers: [], spell: null,
      demons: demonsOf(prev), demonsNext: demonsOf(next),
      fast: mode() === "fast" || pending >= 2,
    };
    const sh = shield();
    sh.hidden = false;
    let before = null;
    try {
      before = measure();
      for (let i = 0; i < events.length; i++) {
        const e = events[i];
        const group = GROUPS[e.type];
        if (group) {                          // 同類的連續事件一起演出(例如全體送墓)
          let j = i;
          while (j + 1 < events.length && events[j + 1].type === e.type) j++;
          const run = events.slice(i, j + 1);
          hooks.log(run);
          await withLimit(group(run));
          active = [];
          skipping = false;
          i = j;
          continue;
        }
        hooks.log([e]);
        const step = STEPS[e.type];
        if (step) {
          await withLimit(step(e));
          active = [];
          skipping = false;
        }
      }
      await withLimit(finishSpell());
    } catch (err) {
      console.error("animation error", err);
    } finally {
      skip();
      skipping = false;
      clearLeftovers();
      if (ctx.spell) ctx.spell.ghost.remove();
      hooks.render();
      try {
        if (before) await withLimit(flip(before));
      } catch (err) {
        console.error("animation error", err);
      }
      skip();
      skipping = false;
      fx().replaceChildren();
      sh.hidden = true;
      ctx = null;
    }
  }

  function play(events, prev, next, hooks) {
    pending += 1;
    queue = queue.then(() => playBatch(events, prev, next, hooks)).finally(() => { pending -= 1; });
    return queue;
  }

  document.addEventListener("DOMContentLoaded", () => {
    shield().addEventListener("click", (e) => { e.stopPropagation(); skip(); });
  });

  return { play, mode, setMode, idle: () => queue, STEPS };
})();

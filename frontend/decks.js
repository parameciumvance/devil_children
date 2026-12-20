/* 牌組構築(見 deck-builder design)。
 * 牌組存在瀏覽器的 localStorage,伺服器不儲存;開局時把卡表直接送給伺服器,由伺服器的 validate_deck 做最後裁決。
 * 依賴 i18n.js 的 t、langSelect 與 app.js 的全域:CARDS、PRESETS、generateDeck、errorText、el、cardImg、cardName、presetName、zoomCard、toast、show、TYPE、ATTR、
 * refreshDeckSelects。
 */
"use strict";

const DECKS_KEY = "dc-decks";
const DECK_CODE_PREFIX = "DC1:";
const MIN_DECK = 40;
const MAX_COPIES = 4;
// 收錄產品(卡片的 sets),依顯示順序;產品圖是 frontend/products/<代號>.webp
const PRODUCTS = ["goumaden", "maohfuin"];
const TYPE_ORDER = ["demon", "spell", "equip", "seal", "source"];

const DeckStore = {
  list() {
    try {
      const v = JSON.parse(localStorage.getItem(DECKS_KEY) || "[]");
      return Array.isArray(v) ? v : [];
    } catch (_) { return []; }
  },
  get(id) { return this.list().find((d) => d.id === id) || null; },
  save(deck) {
    const decks = this.list();
    const saved = { ...deck, id: deck.id || `d${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, updated_at: Date.now() };
    const i = decks.findIndex((d) => d.id === saved.id);
    if (i >= 0) decks[i] = saved; else decks.push(saved);
    localStorage.setItem(DECKS_KEY, JSON.stringify(decks));
    return saved;
  },
  remove(id) { localStorage.setItem(DECKS_KEY, JSON.stringify(this.list().filter((d) => d.id !== id))); },
};

// ------------------------------------------------------------------ 純邏輯(不碰 DOM)

const deckTotal = (cards) => cards.reduce((n, c) => n + c.count, 0);

/* 構築規則:40 張以上;魔源以外,同名卡最多 4 張。回傳問題清單 [{key, params}](空 = 合法),
 * 與伺服器 validate_deck 的結構與 key 相同,說明由 deckProblemText 依目前語言組成。 */
function validateDeckCards(cards) {
  const problems = [];
  const byName = new Map();
  for (const c of cards) {
    const def = CARDS[c.id];
    if (!def) { problems.push({ key: "deck.unknown_card", params: { card: c.id } }); continue; }
    if (def.type !== "source") byName.set(def.name_ja, (byName.get(def.name_ja) || 0) + c.count);
  }
  for (const [name, n] of byName) {
    if (n > MAX_COPIES) problems.push({ key: "deck.too_many_copies", params: { name_ja: name, count: n, max: MAX_COPIES } });
  }
  const total = deckTotal(cards);
  if (total < MIN_DECK) problems.push({ key: "deck.too_few", params: { total, min: MIN_DECK } });
  return problems;
}

// 同名卡的問題以日文卡名表示,顯示時換成目前語言的卡名
function deckProblemText(problem) {
  const params = { ...problem.params };
  if (params.name_ja !== undefined) {
    const def = Object.values(CARDS).find((d) => d.name_ja === params.name_ja);
    params.name = def ? cardName(def) : params.name_ja;
  }
  return t(problem.key, params);
}

/* 牌組碼:DC1:FD-053x3,FD-162x9(依卡號排序)。 */
function encodeDeck(cards) {
  return DECK_CODE_PREFIX + [...cards].filter((c) => c.count > 0).sort((a, b) => a.id.localeCompare(b.id))
    .map((c) => `${c.id}x${c.count}`).join(",");
}

function decodeDeck(code) {
  const text = String(code || "").trim();
  if (!text.startsWith(DECK_CODE_PREFIX)) throw new Error(t("ui.builder.code.prefix", { prefix: DECK_CODE_PREFIX }));
  const counts = new Map();
  for (const part of text.slice(DECK_CODE_PREFIX.length).split(",").map((s) => s.trim()).filter(Boolean)) {
    const m = /^([A-Z]+-\d+)x(\d+)$/.exec(part);
    if (!m) throw new Error(t("ui.builder.code.bad_item", { item: part }));
    if (!CARDS[m[1]]) throw new Error(t("ui.builder.code.unknown_card", { card: m[1] }));
    const n = Number(m[2]);
    if (n < 1 || n > 99) throw new Error(t("ui.builder.code.bad_count", { item: part }));
    counts.set(m[1], (counts.get(m[1]) || 0) + n);
  }
  if (!counts.size) throw new Error(t("ui.builder.code.empty"));
  return [...counts].map(([id, count]) => ({ id, count }));
}

// 卡池搜尋的對象:卡號、日文卡名與效果文、目前語言的卡名與效果文、種族
function searchText(def) {
  const text = cardText(def);
  return [def.id, def.name_ja, text.name, def.race, text.race, def.effect_ja, text.effect].filter(Boolean).join(" ").toLowerCase();
}

// ------------------------------------------------------------------ 畫面

const Builder = {
  deck: null,            // 編輯中的牌組 {id?, name, cards: [{id, count}]}
  dirty: false,
  filter: { type: "", attribute: "", product: "", text: "" },

  open(deckId) {
    const saved = deckId ? DeckStore.get(deckId) : null;
    this.deck = saved ? { ...saved, cards: saved.cards.map((c) => ({ ...c })) } : { name: t("ui.builder.new_deck"), cards: [] };
    this.dirty = false;
    show("builder");
    this.render();
  },

  count(id) { const c = this.deck.cards.find((x) => x.id === id); return c ? c.count : 0; },

  nameCount(def) {
    return this.deck.cards.reduce((n, c) => n + (CARDS[c.id] && CARDS[c.id].name_ja === def.name_ja ? c.count : 0), 0);
  },

  canAdd(id) {
    const def = CARDS[id];
    return Boolean(def) && (def.type === "source" || this.nameCount(def) < MAX_COPIES);
  },

  add(id, delta) {
    if (delta > 0 && !this.canAdd(id)) { toast(t("ui.builder.max_copies", { max: MAX_COPIES })); return; }
    const c = this.deck.cards.find((x) => x.id === id);
    if (c) c.count += delta; else if (delta > 0) this.deck.cards.push({ id, count: delta });
    this.deck.cards = this.deck.cards.filter((x) => x.count > 0);
    this.dirty = true;
    this.render();
  },

  pool() {
    const { type, attribute, product, text } = this.filter;
    const q = text.trim().toLowerCase();
    return Object.values(CARDS).filter((c) => (!type || c.type === type) && (!attribute || c.attribute === attribute)
      && (!product || c.sets.includes(product))
      && (!q || searchText(c).includes(q)))
      .sort((a, b) => a.id.localeCompare(b.id));
  },

  save(asNew) {
    const name = this.deck.name.trim() || t("ui.builder.unnamed");
    const saved = DeckStore.save({ ...this.deck, name, id: asNew ? undefined : this.deck.id });
    this.deck = { ...saved, cards: saved.cards.map((c) => ({ ...c })) };
    this.dirty = false;
    toast(t("ui.builder.saved", { name }));
    refreshDeckSelects();
    this.render();
  },

  remove() {
    if (!this.deck.id || !window.confirm(t("ui.builder.delete_confirm", { name: this.deck.name }))) return;
    DeckStore.remove(this.deck.id);
    refreshDeckSelects();
    this.open(null);
  },

  importCode() {
    const code = window.prompt(t("ui.builder.import_prompt", { prefix: DECK_CODE_PREFIX }));
    if (code === null) return;
    try {
      this.deck.cards = decodeDeck(code);
      this.dirty = true;
      this.render();
    } catch (err) { toast(err.message); }
  },

  exportCode() {
    const code = encodeDeck(this.deck.cards);
    const done = () => toast(t("ui.builder.code_copied"));
    const manual = () => window.prompt(t("ui.builder.code"), code);
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(code).then(done, manual);
    else manual();
  },

  confirmLeave() { return !this.dirty || window.confirm(t("ui.builder.leave_confirm")); },

  leave() {
    if (!this.confirmLeave()) return;
    show("home");
  },

  render() {
    const root = document.getElementById("builder");
    const deck = this.deck;
    const problems = validateDeckCards(deck.cards);
    const total = deckTotal(deck.cards);

    // ---- 上方列:選牌組、命名、儲存
    const saved = DeckStore.list();
    const pick = el("select", { id: "builder-pick", onchange: (e) => {
      const v = e.target.value;
      if (this.dirty && !window.confirm(t("ui.builder.switch_confirm"))) { e.target.value = deck.id || ""; return; }
      if (v === "generate") {                   // 每選一次重新生成;render 後選單回到(新牌組),可以再選
        generateDeck().then((d) => {
          this.deck = { name: d.name, cards: d.cards };
          this.dirty = true;
          this.render();
        }, (err) => { toast(errorText(err)); this.render(); });
      } else if (v.startsWith("preset:")) {
        const p = PRESETS.find((x) => x.id === v.slice(7));
        this.deck = { name: t("ui.builder.copy_name", { name: presetName(p) }), cards: p.cards.map((c) => ({ ...c })) };
        this.dirty = true;
        this.render();
      } else this.open(v || null);
    } },
    el("option", { value: "", selected: deck.id ? null : "" }, t("ui.builder.new_option")),
    el("option", { value: "generate" }, t("ui.builder.generate_option")),
    saved.map((d) => el("option", { value: d.id, selected: d.id === deck.id ? "" : null }, d.name)),
    PRESETS.map((p) => el("option", { value: `preset:${p.id}` }, t("ui.builder.copy_option", { name: presetName(p) }))));
    const name = el("input", { id: "builder-name", value: deck.name, maxlength: 30, placeholder: t("ui.builder.name"),
      oninput: (e) => { deck.name = e.target.value; this.dirty = true; } });
    const bar = el("div", { class: "builder-bar" },
      el("button", { onclick: () => this.leave() }, t("ui.builder.back")), pick, name,
      el("button", { class: "primary", id: "builder-save", onclick: () => this.save(false) }, t("ui.builder.save")),
      deck.id ? el("button", { onclick: () => this.save(true) }, t("ui.builder.save_as")) : null,
      deck.id ? el("button", { onclick: () => this.remove() }, t("ui.builder.delete")) : null,
      el("button", { onclick: () => this.exportCode() }, t("ui.builder.export")),
      el("button", { onclick: () => this.importCode() }, t("ui.builder.import")),
      langSelect(() => this.confirmLeave()));

    // ---- 左:卡池
    const f = this.filter;
    const chip = (key, value, label) => el("button", { class: f[key] === value ? "chip on" : "chip",
      onclick: () => { f[key] = value; this.render(); } }, label);
    const search = el("input", { id: "builder-search", class: "search", value: f.text, placeholder: t("ui.builder.search"),
      oninput: (e) => { f.text = e.target.value; this.renderPool(); } });
    const filters = el("div", { class: "builder-filters" },
      el("div", {}, chip("type", "", t("ui.builder.all_types")), TYPE_ORDER.map((ty) => chip("type", ty, TYPE[ty]))),
      el("div", {}, chip("attribute", "", t("ui.builder.all_attributes")), Object.entries(ATTR).map(([k, v]) => chip("attribute", k, v))),
      this.productFilter(),
      search);
    const pool = el("div", { class: "builder-pool", id: "builder-pool" });

    // ---- 右:牌組內容
    const byType = (ty) => deck.cards.filter((c) => CARDS[c.id] && CARDS[c.id].type === ty).sort((a, b) => a.id.localeCompare(b.id));
    const rows = TYPE_ORDER.flatMap((ty) => {
      const list = byType(ty);
      if (!list.length) return [];
      return [el("div", { class: "builder-group" }, t("ui.builder.group", { type: TYPE[ty], n: deckTotal(list) })),
        ...list.map((c) => {
          const def = CARDS[c.id];
          const thumb = cardImg(c.id, "thumb");
          thumb.addEventListener("click", () => zoomCard(c.id));
          return el("div", { class: "builder-row", "data-card": c.id },
            thumb,
            el("span", { class: "n" }, `×${c.count}`),
            el("span", { class: "nm", title: `${def.id} ${def.name_ja}`, onclick: () => zoomCard(c.id) }, cardName(def)),
            el("button", { class: "mini", onclick: () => this.add(c.id, -1) }, "−"),
            el("button", { class: "mini", disabled: this.canAdd(c.id) ? null : "", onclick: () => this.add(c.id, 1) }, "+"));
        })];
    });
    const status = el("div", { class: problems.length ? "builder-status bad" : "builder-status ok", id: "builder-status" },
      problems.length ? problems.map((p) => el("div", {}, deckProblemText(p))) : el("div", {}, t("ui.builder.ok", { n: total })));
    const side = el("div", { class: "builder-deck box" }, status, rows.length ? rows : el("p", { class: "muted" }, t("ui.builder.empty")));

    root.replaceChildren(bar, el("div", { class: "builder-main" }, el("div", { class: "builder-left" }, filters, pool), side));
    this.renderPool();
  },

  /* 產品篩選:一顆按鈕展開產品圖的網格(單選)。再點已選的、或點「全部」取消;點外面、按 Esc 收起(closeProducts)。 */
  productFilter() {
    const current = this.filter.product;
    const face = (code) => {
      const img = el("img", { src: `/products/${code}.webp`, alt: "" });
      img.addEventListener("error", () => img.remove());        // 缺圖:只留產品名稱
      return [img, el("span", {}, t(`product.${code}`))];
    };
    const choose = (code) => {
      this.filter.product = code === current ? "" : code;
      this.render();
      document.getElementById("builder-product").focus();
    };
    const btn = el("button", { id: "builder-product", class: current ? "chip on" : "chip", "aria-expanded": "false",
      onclick: () => {
        const panel = document.getElementById("builder-products");
        panel.hidden = !panel.hidden;
        btn.setAttribute("aria-expanded", String(!panel.hidden));
      } },
    el("span", { class: "muted" }, t("ui.builder.product")), current ? face(current) : el("span", {}, t("ui.builder.all_products")), el("span", { class: "muted" }, "▾"));
    const tile = (code, body) => el("button", { class: code === current ? "product-tile on" : "product-tile", "data-product": code,
      "aria-pressed": String(code === current), onclick: () => choose(code) }, body);
    const panel = el("div", { id: "builder-products", class: "product-panel", role: "group", "aria-label": t("ui.builder.product"), hidden: "" },
      tile("", t("ui.builder.all_products")),
      el("div", { class: "product-grid" },
        PRODUCTS.map((code) => tile(code, face(code)))));
    return el("div", { class: "product-filter" }, btn, panel);
  },

  closeProducts() {
    const panel = document.getElementById("builder-products");
    if (!panel || panel.hidden) return;
    panel.hidden = true;
    document.getElementById("builder-product").setAttribute("aria-expanded", "false");
  },

  renderPool() {
    const pool = document.getElementById("builder-pool");
    if (!pool) return;
    pool.replaceChildren(...this.pool().map((def) => {
      const n = this.count(def.id);
      const node = cardImg(def.id, n ? "in-deck" : "");
      node.dataset.card = def.id;
      node.addEventListener("click", () => this.add(def.id, 1));
      node.addEventListener("contextmenu", (e) => { e.preventDefault(); zoomCard(def.id); });
      return el("div", { class: "pool-item" }, node,
        n ? el("span", { class: "pool-count" }, `×${n}`) : null,
        el("button", { class: "mini zoom", title: t("ui.builder.zoom_title"), onclick: (e) => { e.stopPropagation(); zoomCard(def.id); } }, t("ui.builder.zoom")));
    }));
  },
};

document.addEventListener("click", (e) => { if (!e.target.closest(".product-filter")) Builder.closeProducts(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") Builder.closeProducts(); });

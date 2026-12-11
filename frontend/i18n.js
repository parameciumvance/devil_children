/* 介面語言(見 battle-ui「介面語言」)。
 * 字典在 i18n/<lang>.json,卡片文字由 GET /api/card-text/<lang> 提供;語言清單在 i18n/languages.json(順序即選單順序)。
 * 選擇記在 localStorage,切換時重新載入頁面。其他腳本在載入完成後才呼叫 t()。
 */
"use strict";

const LANG_KEY = "dc-lang";
const FALLBACK_LANG = "zh-TW";       // 都對不上時的語言(英文完成後改成 en)
let LANGS = [{ code: FALLBACK_LANG, name: FALLBACK_LANG }];
let LANG = FALLBACK_LANG;
let DICT = {};           // 目前語言的字典
let CARD_TEXT = {};      // 卡號 → {name, effect, magic, race}(只供閱讀,規則以日文卡面為準)

/* 查字典並以 params 代換 {name};查不到時回 key 本身(畫面上看得出漏了)。 */
function t(key, params = {}) {
  const s = DICT[key];
  if (s === undefined) return key;
  return s.replace(/\{(\w+)\}/g, (_, k) => (params[k] !== undefined ? params[k] : `{${k}}`));
}

function hasText(key) { return DICT[key] !== undefined; }

/* 同 t(),但 params 裡的 DOM 節點原樣放進結果:回傳字串與節點的陣列,給 el() 當子節點。 */
function tNodes(key, params = {}) {
  const s = DICT[key];
  if (s === undefined) return [key];
  const out = [];
  let last = 0;
  for (const m of s.matchAll(/\{(\w+)\}/g)) {
    out.push(s.slice(last, m.index));
    const v = params[m[1]];
    out.push(v === undefined ? m[0] : v);
    last = m.index + m[0].length;
  }
  out.push(s.slice(last));
  return out.filter((x) => x !== "");
}

// 簡體中文的瀏覽器語言;其他 zh(含只有 zh)依主語言落在清單中排在前面的繁中
function isSimplifiedChinese(pref) {
  const tag = pref.toLowerCase();
  return ["zh-cn", "zh-sg", "zh-my"].includes(tag) || tag.startsWith("zh-hans");
}

// 選過的語言優先;沒選過時依瀏覽器偏好,取第一個對得上的(簡中別名,或主語言相同),都對不上時用 FALLBACK_LANG
function detectLang() {
  const codes = LANGS.map((l) => l.code);
  let saved = null;
  try { saved = localStorage.getItem(LANG_KEY); } catch (_) { /* 無法存取時依瀏覽器 */ }
  if (codes.includes(saved)) return saved;
  const primary = (code) => code.toLowerCase().split("-")[0];
  for (const pref of navigator.languages || [navigator.language || ""]) {
    if (isSimplifiedChinese(pref) && codes.includes("zh-CN")) return "zh-CN";
    const hit = codes.find((c) => primary(c) === primary(pref));
    if (hit) return hit;
  }
  return FALLBACK_LANG;
}

function setLang(code) {
  try { localStorage.setItem(LANG_KEY, code); } catch (_) { /* 只在本次有效 */ }
  location.reload();
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  return res.json();
}

// 目前語言的字典與卡片文字;載入失敗時退回 FALLBACK_LANG
async function loadLanguage() {
  LANGS = await fetchJson("/i18n/languages.json").catch(() => LANGS);
  LANG = detectLang();
  const files = (lang) => Promise.all([fetchJson(`/i18n/${lang}.json`), fetchJson(`/api/card-text/${lang}`)]);
  try {
    [DICT, CARD_TEXT] = await files(LANG);
  } catch (_) {
    LANG = FALLBACK_LANG;
    [DICT, CARD_TEXT] = await files(LANG);
  }
  document.documentElement.lang = LANG;
  applyStaticText();
}

/* index.html 的靜態文字:data-i18n 填 textContent,data-i18n-title / -placeholder / -aria 填對應屬性。 */
function applyStaticText(root = document) {
  for (const node of root.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for (const [attr, data] of [["title", "i18nTitle"], ["placeholder", "i18nPlaceholder"], ["aria-label", "i18nAria"]]) {
    const sel = `[data-${data.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}]`;
    for (const node of root.querySelectorAll(sel)) node.setAttribute(attr, t(node.dataset[data]));
  }
}

/* 語言選單(首頁與構築頁)。confirmLeave 回傳 false 時不切換(例:構築頁有未儲存的變更)。 */
function langSelect(confirmLeave = () => true) {
  const sel = document.createElement("select");
  sel.className = "lang-select";
  sel.setAttribute("aria-label", t("ui.language"));
  for (const l of LANGS) {
    const opt = document.createElement("option");
    opt.value = l.code;
    opt.lang = l.code;
    opt.textContent = l.name;
    opt.selected = l.code === LANG;
    sel.append(opt);
  }
  sel.addEventListener("change", () => {
    if (sel.value === LANG) return;
    if (!confirmLeave()) { sel.value = LANG; return; }
    setLang(sel.value);
  });
  return sel;
}

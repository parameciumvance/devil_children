/* 教學:面板、目標發光、鎖定與「下一步」。步驟表在伺服器(src/devil/tutorial.py),這裡只依快照的 S.tutorial 顯示:
 * { id, step, total, expect: 這一步接受的指令, look: 要點來看的卡, final }。與 app.js 共用全域。 */
const TUTORIAL_DONE_KEY = "dc-tutorial-done";
const TUTORIAL_CARDS = {           // 說明文字裡的卡名
  shock: "FD-072", cockatrice: "FD-048", sword: "FD-146", seal: "FD-158", blast: "FD-116",
  yukinko: "FD-061", makara: "FD-042", vetala: "FD-050", vampire: "FD-075", red: "FD-162", blue: "FD-163",
};
let TUTORIAL_SHOWN = null;         // 面板目前顯示的步驟
let TUTORIAL_SCROLLED = null;      // 已經捲到的目標:窄螢幕上換目標時才捲動
// 右側面板排在盤面下方時(app.js 的 fitBoard() 決定,#game.narrow),教學面板改貼在頂列下方
const tutorialNarrow = () => panelBelow();

function tutorialDone() {
  try { return localStorage.getItem(TUTORIAL_DONE_KEY) === "1"; } catch (_) { return false; }
}

function refreshTutorialButton() {
  const button = $("#home-tutorial"), done = tutorialDone();
  button.classList.toggle("primary", !done);
  button.textContent = t(done ? "ui.tutorial" : "ui.tutorial.first");
}

function tutorialNames() {
  return Object.fromEntries(Object.entries(TUTORIAL_CARDS).map(([k, id]) => [k, cardName(CARDS[id])]));
}

// 這一步要做什麼(面板的粗體行;按錯時也用它提示)
function tutorialTask() {
  const { expect: [cmd], look, final } = S.tutorial;
  if (final) return "";
  if (!cmd) return look ? t("ui.tutorial.do.look", { card: nameOf(look) }) : t("ui.tutorial.do.next");
  if (cmd.type === "choose") return t("ui.tutorial.do.flip", { cmd: t("prompt.flip_target"), target: nameOf(cmd.target) });
  const card = nameOf(tutorialCard(cmd)), label = cmdLabel(cmd);
  if (cmd.type === "set_seal") return t("ui.tutorial.do.seal", { card, cmd: label, source: nameOf(cmd.sacrifice) });
  if (cmd.type === "cast_spell") return t("ui.tutorial.do.spell", { card, cmd: t("ui.cmd.use"), target: nameOf(cmd.target) });
  return t("ui.tutorial.do.menu", { card, cmd: label });
}

// 指令要從哪張卡的選單送出
function tutorialCard(cmd) {
  return cmd.type === "attack" ? S.players[ME()].battle.uid : cmd.card ?? cmd.target;
}

// send() 開頭呼叫:不是這一步要的指令就不送出
function tutorialAllows(cmd) {
  if (!S || !S.tutorial) return true;
  if (S.tutorial.expect.some((e) => Object.keys(e).every((k) => e[k] === cmd[k]))) return true;
  closeMenu();
  toast(tutorialTask() || t("ui.tutorial.over"));
  return false;
}

function markTutorial() {
  document.querySelectorAll(".tutorial-target").forEach((n) => n.classList.remove("tutorial-target"));
  if (!S || !S.tutorial || BUSY) return;
  const { expect: [cmd], look } = S.tutorial;
  let node = null;
  if (cmd && cmd.type === "choose" && !picking) node = $("#prompt button.primary");
  else {
    const uid = picking ? cmd && cmd.target : cmd ? tutorialCard(cmd) : look;
    node = uid == null ? null : document.querySelector(`#board [data-uid="${uid}"]`);
    if (node && node.classList.contains("demon")) node = node.querySelector(".art > .card");
  }
  if (node) node.classList.add("tutorial-target");
  const key = `${S.tutorial.step}:${!!picking}`;
  if (node && tutorialNarrow() && TUTORIAL_SCROLLED !== key) {
    TUTORIAL_SCROLLED = key;
    node.scrollIntoView({ block: "center", inline: "center" });
  }
}

/* 指令處理與演出期間(BUSY)保留上一步的內容並變淡,演出結束才換成新的步驟,說明不會比畫面早出現。 */
function renderTutorial() {
  const box = $("#tutorial");
  $("#game").classList.toggle("tutorial", !!S && !!S.tutorial);
  if (!S || !S.tutorial) { box.hidden = true; TUTORIAL_SHOWN = TUTORIAL_SCROLLED = null; return; }
  box.classList.toggle("waiting", BUSY);
  if (BUSY && TUTORIAL_SHOWN !== null) return;
  const { id, step, total, expect, final } = S.tutorial;
  const parent = tutorialNarrow() ? $("#layout") : $("#panel");
  if (box.parentNode !== parent) parent.prepend(box);
  const btn = (label, fn, cls = "") => el("button", { class: cls, onclick: fn }, label);
  box.replaceChildren(...[
    el("div", { class: "head" }, el("span", {}, t("ui.tutorial.progress", { n: step, total })), final ? null : btn(t("ui.tutorial.leave"), leave)),
    el("p", {}, t(`ui.tutorial.step.${id}`, tutorialNames())),
    final ? null : el("p", { class: "task" }, tutorialTask()),
    el("div", { class: "buttons" }, final ? [
      btn(t("ui.tutorial.to_npc"), () => { leaveTutorial(); $("#mode").value = "npc"; refreshModeLabels(); startGame(); }, "primary"),
      btn(t("ui.rules"), openRules),
      btn(t("ui.home"), leaveTutorial),
    ] : expect.length ? [] : btn(t("ui.tutorial.next"), tutorialNext, "primary")),
  ].filter(Boolean));
  box.hidden = false;
  box.style.top = tutorialNarrow() ? `${$("#layout").previousElementSibling.offsetHeight}px` : "";
  if (final) {
    try { localStorage.setItem(TUTORIAL_DONE_KEY, "1"); } catch (_) { /* 只在本次有效 */ }
    refreshTutorialButton();
  }
  if (TUTORIAL_SHOWN !== step) {
    TUTORIAL_SHOWN = step;
    $("#toast").hidden = true;       // 上一步的提示
    fitBoard();
    positionRing();
    parent.scrollTop = 0;
  }
  markTutorial();
}

async function tutorialNext() {
  if (BUSY) return;
  closeMenu();
  setBusy(true);
  try {
    const data = await api("POST", `/api/rooms/${SESSION.code}/tutorial/next`, undefined, tokenFor(ME()));
    for (const s of data.steps) await applyUpdate(s.state, s.events, s.events.length > 0);
  } catch (err) {
    toast(errorText(err));
  } finally {
    setBusy(false);
  }
}

async function startTutorial() {
  try {
    const data = await api("POST", "/api/rooms", { mode: "tutorial" });
    SESSION = { code: data.code, tokens: data.player_tokens, mode: data.mode, seat: 0 };
    saveSession();
    TUTORIAL_SHOWN = TUTORIAL_SCROLLED = null;
    enterGame(data.state, data.events);
  } catch (err) {
    $("#home-error").textContent = errorText(err);
  }
}

// 教學完成後離開:首頁不再提供「返回對局」
function leaveTutorial() {
  clearSession();
  leave();
}

/* Fiche de personnage interactive (intégrée ou fenêtre détachée) — PC et mobile.
 * Toutes les règles et tous les jets sont calculés par le serveur (moteur Python core/) :
 * le navigateur envoie des opérations ({op: "damage", amount: 3}) ou des demandes de jet ({kind: "skill"...}).
 */
"use strict";

const params = new URLSearchParams(location.search);
const S = {
  id: decodeURIComponent(location.pathname.split("/").pop()),
  detached: params.get("detached") === "true",
  rev: 0, char: null, sheet: null, cat: null,
  mode: "", tab: "fiche", dtab: "", edit: false, unread: 0, pending: false, others: [],
};

/* ------------------------------------------------------------------ petits gabarits */
const opt = (v, cur, label) => `<option value="${esc(v)}"${String(v) === String(cur ?? "") ? " selected" : ""}>${esc(label ?? v)}</option>`;
const options = (list, cur) => list.map((x) => (typeof x === "object" ? opt(x.value, cur, x.label) : opt(x, cur))).join("");
const card = (id, title, body, extra = "") =>
  `<section class="card" id="sec-${id}"><header class="card-head"><h2>${title}</h2>${extra}</header><div class="card-body">${body}</div></section>`;
const pips = (total, used, data) => `<span class="pips">${Array.from({ length: total }, (_, i) =>
  `<button class="pip ${i < total - used ? "full" : ""}" data-act="pip" ${data} data-i="${i}" data-total="${total}" data-used="${used}" aria-label="${i < total - used ? "disponible" : "dépensé"}"></button>`).join("")}</span>`;
const rollBtn = (roll, label, cls = "") => `<button class="rollable ${cls}" data-roll="${attr(roll)}">${label}</button>`;
const opBtn = (ops, label, cls = "btn") => `<button class="${cls}" data-op="${attr(Array.isArray(ops) ? ops : [ops])}">${label}</button>`;
const abbr = (ab) => (S.cat && S.cat.abbr[ab]) || ab.slice(0, 3).toUpperCase();
const edOk = (ed) => String(ed || 2014) === String((S.sheet && S.sheet.edition.mode) || "2014");

/* ------------------------------------------------------------------ communication */
async function loadCharacter() {
  const r = await api("/api/characters/" + encodeURIComponent(S.id));
  setState(r);
}
function setState(r) {
  if (r.rev !== undefined && r.rev < S.rev) return;      // réponse plus ancienne que ce qui est affiché
  S.rev = r.rev; S.char = r.character; S.sheet = r.sheet;
  render();
}
async function op(ops, { quiet = false } = {}) {
  if (!(await ensureWriter())) return null;
  try {
    const r = await api(`/api/characters/${encodeURIComponent(S.id)}/ops`, { method: "POST", body: { ops } });
    setState(r);
    if (!quiet) (r.messages || []).forEach((m) => toast(m));
    (r.errors || []).forEach((m) => toast(m, "err"));
    return r;
  } catch (e) { toast(e.message, "err"); return null; }
}
async function ensureWriter() {
  if (!Ident.player || (CONFIG.write_protected && !Ident.code)) await askIdentity();
  return !!Ident.player;
}
function roll(req) {
  const r = { ...req };
  if (S.mode && !["weapon_damage", "spell_damage", "free", "hit_die"].includes(r.kind)) r.mode = S.mode;
  sendRoll(S.id, r);
  if (S.mode) setMode("");                               // l'avantage / désavantage vaut pour un jet
}
function setMode(m) {
  S.mode = m;
  $$("#dice-bar [data-mode]").forEach((b) => b.classList.toggle("on", b.dataset.mode === m));
  document.body.dataset.rollmode = m;
}

/* ------------------------------------------------------------------ rendu général */
function layout() {
  const mobile = isMobile() && !S.detached;
  document.body.classList.toggle("mobile", mobile);
  document.body.classList.toggle("desktop", !mobile);
  document.body.classList.toggle("detached", S.detached);
  document.body.dataset.tab = S.tab;
}

const SECTIONS = {
  resume: () => heroCard(),
  carac: () => abilitiesCard(),
  competences: () => skillsCard(),
  scores: () => scoresCard(),
  classes: () => classesCard(),
  race: () => raceCard(),
  identite: () => identityCard(),
  notes: () => notesCard(),
  combat: () => combatCard(),
  tour: () => turnCard(),
  formes: () => formCard(),
  styles: () => stylesCard(),
  druide: () => formCard() || card("formes", "Forme sauvage", '<p class="muted">La forme sauvage s\'obtient au niveau 2 de Druide.</p>'),
  magie: () => magicCard(),
  menagerie: () => menagerieCard(),
  progression: () => progressCard(),
  sac: () => inventoryCard(),
  outils: () => toolsCard(),
};
/* PC : mêmes onglets, même ordre et mêmes titres que l'application bureau (ui/main_window.py, tab_defs).
 * [clé, titre, sections, colonnes] — la clé est celle des « choix à faire » du moteur (missing_choices). */
const DESK_TABS = [
  ["classes", "⚔ Classes", ["classes"], 1],
  ["caracteristiques", "✦ Caractéristiques, Compétences", ["carac", "competences", "scores"], 2],
  ["race", "☗ Race, Historique, Langues", ["race"], 1],
  ["rp", "✎ Histoire, Portrait (RP)", ["identite", "notes"], 1],
  ["combat", "🎲 En partie", ["combat", "tour", "styles", "formes"], 2],
  ["magie", "✧ Magie", ["magie"], 1],
  ["druide", "🐾 Forme sauvage", ["druide"], 1],
  ["menagerie", "🐴 Ménagerie & Montures", ["menagerie"], 1],
  ["progression", "▲ Progression, Dons", ["progression"], 1],
  ["inventaire", "🎒 Inventaire", ["sac"], 1],
];
const TAB_TITLE = Object.fromEntries(DESK_TABS.map(([k, t]) => [k, t.replace(/^\S+\s/, "")]));
const BADGES = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳";
const TAB_KEY = "dnd5e.onglet.v1";
const MOBILE_TABS = {
  fiche: ["resume", "carac", "competences"], actions: ["combat", "tour", "styles", "formes"], magie: ["magie"], sac: ["sac"],
  chat: [], plus: ["progression", "classes", "scores", "race", "identite", "notes", "menagerie", "outils"],
};
const isDruid = () => !!(S.sheet && S.sheet.classes.some((k) => k.nom === "Druide"));   // comme _visible_keys() du bureau
/* « Forme sauvage » n'apparaît que pour un druide (comme dans l'application bureau) ; la carte de forme
 * (Métamorphose…) reste dans « En partie » pour les autres. */
function deskTabs() { return DESK_TABS.filter(([k]) => k !== "druide" || isDruid()); }
function tabSections(k, secs) { return k === "combat" && isDruid() ? secs.filter((x) => x !== "formes") : secs; }
function tabCounts() {
  const n = {};
  for (const m of S.sheet.a_faire) n[m.onglet] = (n[m.onglet] || 0) + (m.nombre || 1);
  return n;
}

function render() {
  if (!S.sheet) return;
  // Ne pas reconstruire la fiche sous les doigts de quelqu'un qui écrit : on attend la sortie du champ.
  const a = document.activeElement;
  if (a && a.closest("#main") && a.matches("input:not([type=checkbox]):not([type=search]),textarea")) { S.pending = true; return; }
  S.pending = false;
  layout();
  const s = S.sheet, c = S.char;
  document.title = `${s.resume.nom} — ${CONFIG.table}${S.detached ? " (fiche détachée)" : ""}`;
  $("#top-name").textContent = s.resume.nom;
  $("#top-sub").textContent = `${s.resume.race_txt} · ${s.resume.classes_txt} · niv. ${s.resume.niveau}`;
  const hp = $("#top-hp");
  hp.textContent = `❤ ${c.pv_actuels}/${s.combat.pv_max}${c.pv_temporaires ? " +" + c.pv_temporaires : ""}`;
  hp.classList.toggle("low", c.pv_actuels <= s.combat.pv_max / 3);

  const main = $("#main");
  if (document.body.classList.contains("mobile")) {
    const scroll = window.scrollY;
    main.innerHTML = `<div class="sections">${(MOBILE_TABS[S.tab] || []).map((k) => SECTIONS[k]()).join("")}</div>`;
    window.scrollTo(0, scroll);
    return;
  }
  // PC (fenêtre intégrée ou détachée) : en-tête du personnage + barre d'onglets façon application bureau
  const tabs = deskTabs();
  if (!tabs.some(([k]) => k === S.dtab)) S.dtab = "combat";
  const [key, , secs, cols] = tabs.find(([k]) => k === S.dtab);
  const old = $("#tab-panel"), scroll = old && old.dataset.tab === key ? old.scrollTop : 0;
  const counts = tabCounts();
  const bar = tabs.map(([k, title]) => {
    const n = counts[k] || 0;
    return `<button role="tab" class="dtab ${k === key ? "active" : ""} ${n ? "todo" : ""}" data-dtab="${k}" aria-selected="${k === key}"
      ${n ? `title="${n} choix à faire dans cet onglet"` : ""}>${esc(title)}${n ? " " + (n <= BADGES.length ? BADGES[n - 1] : `(${n})`) : ""}</button>`;
  }).join("");
  main.innerHTML = `<div class="desk-head">${heroCard()}<nav class="dtabs" role="tablist" aria-label="Onglets de la fiche">${bar}</nav></div>
    <div class="tab-panel sections ${cols > 1 ? "two" : ""}" id="tab-panel" data-tab="${key}" role="tabpanel">${tabSections(key, secs).map((k) => SECTIONS[k]()).join("")}</div>`;
  $("#tab-panel").scrollTop = scroll;
  renderSwitch();
}

function setDTab(k) {
  S.dtab = k;
  try { localStorage.setItem(TAB_KEY, k); } catch (e) { /* stockage indisponible */ }
  history.replaceState(null, "", location.pathname + location.search + "#" + k);
  render();
  const b = $(`.dtab[data-dtab="${k}"]`); if (b) b.scrollIntoView({ block: "nearest", inline: "nearest" });
}

/* Liste déroulante « autres personnages » de la barre du haut (PC, fiche intégrée). */
function renderSwitch() {
  const sel = $("#char-switch");
  if (!sel || S.detached) return;
  const list = [...S.others].sort((x, y) => x.nom.localeCompare(y.nom, "fr"));
  const html = list.map((o) => `<option value="${esc(o.id)}"${o.id === S.id ? " selected" : ""}>${esc(o.nom)} — ${esc(o.classes)}</option>`).join("");
  if (sel.dataset.html !== html) { sel.innerHTML = html; sel.dataset.html = html; }
  sel.hidden = list.length < 2;
}

/* ------------------------------------------------------------------ Résumé */
function heroCard() {
  const s = S.sheet, c = S.char, cb = s.combat;
  const pct = Math.max(0, Math.min(100, Math.round(100 * c.pv_actuels / Math.max(1, cb.pv_max))));
  const img = raceImg(c.race, c.sous_race);
  const stat = (k, v, extra = "") => `<div class="stat ${extra}"><span class="k">${k}</span><span class="v">${v}</span></div>`;
  const todo = s.a_faire.length;
  return `<section class="card hero" id="sec-resume">
    <div class="hero-id">
      <div class="medal" style="background-image:url('${img}')"><span>${esc((s.resume.nom || "?").slice(0, 1))}</span></div>
      <div><h1>${esc(s.resume.nom)}</h1>
        <p>${esc(s.resume.race_txt)} — ${esc(s.resume.classes_txt)}${c.historique ? " — " + esc(c.historique) : ""}</p>
        <p class="muted">${esc(c.alignement)} · Joueur : ${esc(c.joueur || "—")} · ${esc(s.edition.mode)} · XP ${c.experience}</p></div>
    </div>
    <div class="hp-block">
      <div class="hp-line"><strong>${c.pv_actuels}</strong> / ${cb.pv_max} PV${c.pv_temporaires ? ` <span class="tag">+${c.pv_temporaires} temp.</span>` : ""}</div>
      <div class="bar"><i style="width:${pct}%" class="${pct <= 33 ? "low" : pct <= 66 ? "mid" : ""}"></i></div>
    </div>
    <div class="stats">
      ${stat("CA", cb.ca, "")}
      <button class="stat rollable" data-roll="${attr({ kind: "initiative" })}" title="Lancer l'initiative"><span class="k">Initiative</span><span class="v">${sgn(cb.initiative)}</span>${c.initiative_jet ? `<small>dernier : ${c.initiative_jet}</small>` : ""}</button>
      ${stat("Vitesse", esc(cb.vitesse))}
      ${stat("Maîtrise", sgn(s.resume.maitrise))}
      ${stat("Perc. passive", s.perception_passive)}
      <button class="stat toggle ${c.inspiration ? "on" : ""}" data-op="${attr([{ op: "inspiration", value: !c.inspiration }])}" title="Inspiration"><span class="k">Inspiration</span><span class="v">${c.inspiration ? "★" : "☆"}</span></button>
    </div>
    <div class="hero-actions">
      ${s.niveau_max_atteint ? "" : `<button class="btn primary" data-act="levelup">▲ Niveau supérieur</button>`}
      ${opBtn({ op: "short_rest" }, "☕ Repos court")}
      ${opBtn({ op: "long_rest" }, "🌙 Repos long")}
      ${todo ? `<button class="btn warn" data-act="goto" data-k="${esc(s.a_faire[0].onglet)}">⚠ ${todo} choix à faire</button>` : ""}
      <details class="menu desktop-only"><summary class="btn ghost">☰ Fichier</summary><div class="menu-pop">
        <a class="btn ghost" href="/api/characters/${encodeURIComponent(S.id)}/export.json">⬇ Exporter (JSON compatible bureau)</a>
        <button class="btn ghost" data-act="import-replace">⬆ Remplacer par un fichier JSON</button>
        <button class="btn ghost bad" data-act="delete">✕ Supprimer le personnage</button>
        <small class="muted">Révision ${S.rev}</small></div></details>
    </div>
    ${fsBanner()}
    ${s.alertes.length ? `<ul class="alerts">${s.alertes.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
  </section>`;
}

/* Bannière persistante de forme sauvage / métamorphose (visible depuis tous les onglets, comme sur le bureau). */
function fsBanner() {
  const fs = (S.sheet.formes || {}).forme;
  if (!fs) return "";
  return `<div class="banner form-banner">${esc(fs.icone || "🐾")} <b>${esc(fs.bete)}</b> — ${fs.pv} / ${fs.pv_max} PV · CA ${fs.ca}
    ${opBtn({ op: "form_end" }, "✕ Reprendre sa forme normale", "btn small")}</div>`;
}

/* ------------------------------------------------------------------ Caractéristiques & sauvegardes */
function abilitiesCard() {
  const s = S.sheet;
  const abil = s.abilities.map((a) => `<button class="ability rollable" data-roll="${attr({ kind: "ability", ability: a.nom })}" title="Test de ${esc(a.nom)}">
      <span class="k">${esc(a.abbr)}</span><span class="mod">${sgn(a.mod)}</span><span class="score">${a.score}</span></button>`).join("");
  const saves = s.saves.map((r) => `<div class="row-line">
      ${S.edit ? `<button class="dot ${r.maitrise ? "on" : ""}" data-op="${attr([{ op: "toggle_save", ability: r.carac }])}" aria-label="Maîtrise"></button>` : `<span class="dot ${r.maitrise ? "on" : ""}"></span>`}
      ${rollBtn({ kind: "save", ability: r.carac }, `<span class="name">${esc(r.carac)}</span><span class="val">${sgn(r.bonus)}</span>`, "line")}
      ${r.avantage.length ? '<span class="tag ok" title="' + esc(r.avantage.join(", ")) + '">A</span>' : ""}${r.desavantage.length ? '<span class="tag bad" title="' + esc(r.desavantage.join(", ")) + '">D</span>' : ""}
    </div>`).join("");
  return card("carac", "Caractéristiques", `<div class="abilities">${abil}</div>
      <h3>Jets de sauvegarde</h3><div class="lines">${saves}</div>`,
    `<button class="icon-btn ${S.edit ? "on" : ""}" data-act="edit" title="Modifier les maîtrises">✎</button>`);
}

function skillsCard() {
  const s = S.sheet;
  const rows = s.skills.map((r) => `<div class="row-line">
      ${S.edit ? `<button class="dot ${r.maitrise ? "on" : ""}${r.expertise ? " exp" : ""}" data-op="${attr([{ op: "toggle_skill", name: r.nom }])}" title="Maîtrise"></button>
        <button class="mini ${r.expertise ? "on" : ""}" data-op="${attr([{ op: "toggle_skill", name: r.nom, kind: "expertise" }])}" title="Expertise">E</button>`
      : `<span class="dot ${r.maitrise ? "on" : ""}${r.expertise ? " exp" : ""}" title="${r.expertise ? "Expertise" : r.maitrise ? "Maîtrise" : ""}"></span>`}
      ${rollBtn({ kind: "skill", skill: r.nom }, `<span class="name">${esc(r.nom)} <small>${esc(abbr(r.carac))}</small></span><span class="val">${sgn(r.bonus)}</span>`, "line")}
      ${r.avantage.length ? '<span class="tag ok" title="' + esc(r.avantage.join(", ")) + '">A</span>' : ""}${r.desavantage.length ? '<span class="tag bad" title="' + esc(r.desavantage.join(", ")) + '">D</span>' : ""}
    </div>`).join("");
  return card("competences", "Compétences", `<div class="lines cols">${rows}</div>
    <p class="muted small">Perception passive ${s.perception_passive} · Touchez une compétence pour lancer le dé.</p>`,
    `<button class="icon-btn ${S.edit ? "on" : ""}" data-act="edit" title="Modifier les maîtrises">✎</button>`);
}

/* ------------------------------------------------------------------ Combat */
function combatCard() {
  const s = S.sheet, c = S.char, cb = s.combat;
  const hpCtl = `<div class="hp-ctl">
      <input type="number" id="hp-amount" min="0" max="999" inputmode="numeric" placeholder="PV" aria-label="Montant">
      <button class="btn bad" data-act="hp" data-k="damage">− Dégâts</button>
      <button class="btn ok" data-act="hp" data-k="heal">+ Soins</button>
      <button class="btn" data-act="hp" data-k="temp">PV temp.</button></div>`;
  const death = c.pv_actuels === 0 ? `<div class="death">
      <span>Réussites ${"●".repeat(c.mort_reussites)}${"○".repeat(3 - c.mort_reussites)}</span>
      <span>Échecs ${"●".repeat(c.mort_echecs)}${"○".repeat(3 - c.mort_echecs)}</span>
      ${rollBtn({ kind: "death" }, "🎲 Jet contre la mort", "btn primary")}</div>` : "";
  const hd = cb.des_vie.map((d) => `<div class="row-line"><span class="name">Dés de vie ${esc(d.de)}</span><span>${d.restants} / ${d.total}</span>
      ${d.restants ? rollBtn({ kind: "hit_die", die: d.de }, "Dépenser", "btn small") : ""}</div>`).join("");
  const weapons = cb.armes.filter((w) => w.nom && w.stats).map((w) => `<div class="weapon">
      <div class="w-name"><strong>${esc(w.nom)}</strong><small>${esc([w.stats.degats + " " + (w.stats.type_degats || ""), w.stats.portee, (w.stats.proprietes || []).join(", ")].filter(Boolean).join(" · "))}</small></div>
      ${rollBtn({ kind: "weapon_attack", key: w.key, index: w.index }, `🎲 ${sgn(w.stats.attaque)}`, "btn primary")}
      ${rollBtn({ kind: "weapon_damage", key: w.key, index: w.index }, esc(w.stats.degats || "Dégâts"), "btn")}
      ${rollBtn({ kind: "weapon_damage", key: w.key, index: w.index, crit: true }, "Crit.", "btn small")}
    </div>`).join("") || '<p class="muted">Aucune arme équipée (rubrique Inventaire).</p>';
  const res = cb.ressources.map((t) => `<div class="row-line res"><span class="name" title="${esc(t.info || "")}">${esc(t.label)} <small>${esc(t.recover || "")}</small></span>
      ${t.total && t.total <= 12 ? pips(t.total, t.used, `data-kind="res" data-key="${esc(t.key)}"`)
        : `<span class="stepper"><button data-op="${attr([{ op: "resource", key: t.key, used: Math.max(0, t.used - 1) }])}">−</button><b>${(t.total || 0) - t.used}${t.total ? " / " + t.total : ""}</b><button data-op="${attr([{ op: "resource", key: t.key, used: t.used + 1 }])}">＋</button></span>`}
    </div>`).join("");
  const fx = cb.effets.map((e) => `<span class="chip" title="${esc(e.description)}">${esc(e.icone)} ${esc(e.nom)}${e.inne ? "" : ` <button class="x" data-op="${attr([{ op: "effect_remove", key: e.key }])}" aria-label="Retirer">✕</button>`}</span>`).join("");
  const conc = cb.concentration ? `<div class="banner">🧠 Concentration : <b>${esc(cb.concentration)}</b> ${opBtn({ op: "break_concentration" }, "Rompre", "btn small")}</div>` : "";
  return card("combat", "Combat", `
    <div class="combat-top">
      <div class="big-hp"><span class="v">${c.pv_actuels}</span><span class="k">/ ${cb.pv_max} PV${c.pv_temporaires ? ` · +${c.pv_temporaires} temp.` : ""}</span></div>
      <div class="stat"><span class="k">CA</span><span class="v" title="${esc(cb.ca_formule || "")}">${cb.ca}</span></div>
      ${rollBtn({ kind: "initiative" }, `<span class="k">Init.</span><span class="v">${sgn(cb.initiative)}</span>`, "stat")}
    </div>
    ${hpCtl}${death}${conc}
    <h3>Armes</h3><div class="weapons">${weapons}</div>
    ${res ? `<h3>Ressources</h3><div class="lines">${res}</div>` : ""}
    <h3>Dés de vie</h3><div class="lines">${hd}</div>
    <h3>Effets actifs</h3><div class="chips">${fx || '<span class="muted">Aucun</span>'}<button class="chip add" data-act="effect-add">＋ État / effet</button></div>
    ${cb.ca_note ? `<p class="muted small">${esc(cb.ca_note)}</p>` : ""}
  `);
}

const TURN_GROUPS = [["attaques", "⚔ Attaques"], ["magie", "✨ Magie"], ["capacites", "★ Capacités"], ["reactions", "↺ Réactions"], ["objets", "💍 Objets"], ["generiques", "Actions courantes"]];
function turnCard() {
  const t = S.sheet.tour; if (!t) return "";
  const eco = [["Action", "Action"], ["Action bonus", "Bonus"], ["Réaction", "Réaction"]].map(([k, l]) =>
    `<button class="chip eco ${t.etat[k] ? "used" : "on"}" data-op="${attr([{ op: "turn_toggle", kind: k }])}">${t.etat[k] ? "✖" : "●"} ${l}</button>`).join("");
  const groups = TURN_GROUPS.map(([g, label]) => {
    const tiles = t.actions.filter((a) => a.groupe === g);
    if (!tiles.length) return "";
    const body = `<div class="tiles">${tiles.map((a) => `<button class="tile ${a.disponible ? "" : "off"}" data-act="tile" data-id="${esc(a.id)}" title="${esc(a.description || a.raison || "")}">
        <span class="ic">${esc(a.icone || "•")}</span><span class="nm">${esc(a.nom)}</span><span class="ty">${esc(a.type === "Action bonus" ? "Bonus" : a.type)}${a.cout ? " · " + esc(a.cout) : ""}</span></button>`).join("")}</div>`;
    return g === "generiques" ? `<details><summary>${label} (${tiles.length})</summary>${body}</details>` : `<h3>${label}</h3>${body}`;
  }).join("");
  return card("tour", "Tour de combat", `<div class="row wrap">${eco}${opBtn({ op: "turn_new" }, "↻ Nouveau tour", "btn small")}</div>
    <div class="row-line"><span class="name">Déplacement ${String(t.deplacement).replace(".", ",")} / ${String(t.vitesse).replace(".", ",")} m</span>
      <span class="stepper"><button data-op="${attr([{ op: "turn_move", meters: Math.max(0, t.deplacement - 1.5) }])}">−</button><b>1,5 m</b><button data-op="${attr([{ op: "turn_move", meters: t.deplacement + 1.5 }])}">＋</button></span></div>
    ${t.attaques > 1 ? `<p class="muted small">Attaques de l'action Attaquer : ${t.attaques_faites} / ${t.attaques}</p>` : ""}
    ${groups}<p class="muted small">Une attaque lance le toucher et les dégâts dans le chat ; un sort ouvre sa fiche.</p>`);
}

function formCard() {
  const f = S.sheet.formes || {}; const fs = f.forme, d = f.druide;
  if (!fs && !d) return "";
  let body = "";
  if (fs) body += `<p>Vous êtes sous la forme : <b>${esc(fs.bete)}</b> (voir le bandeau en haut de la fiche).</p>`;
  if (d) body += `<p class="muted small">Druide ${d.regles.niveau}${d.regles.lune ? " (Cercle de la Lune)" : ""} : FP max ${esc(d.fp_max_txt)}. ${d.betes.length} bête(s) autorisée(s).</p>
      ${fs ? "" : '<button class="btn" data-act="beast">🐾 Adopter une forme</button>'}`;
  return card("formes", fs && fs.metamorphose ? "Métamorphose" : "Forme sauvage", body);
}

/* ------------------------------------------------------------------ Magie */
function magicCard() {
  const s = S.sheet, m = s.magie;
  if (!m.lanceurs.length && !m.accordes.length && !m.raciaux.length && !m.pacte.n) {
    return card("magie", "Magie", '<p class="muted">Ce personnage ne lance pas de sorts.</p>');
  }
  const slots = m.emplacements.map((n, i) => (n ? `<div class="row-line"><span class="name">Niveau ${i + 1}</span>${pips(n, m.utilises[i], `data-kind="slot" data-level="${i + 1}"`)}</div>` : "")).join("")
    + (m.pacte.n ? `<div class="row-line"><span class="name">Pacte (niv. ${m.pacte.niveau})</span>${pips(m.pacte.n, m.pacte.utilises, 'data-kind="pact"')}</div>` : "");
  const casters = m.lanceurs.map((c) => {
    const k = c.compte || {};
    const counts = [`Mineurs ${k.mineurs || 0}/${c.mineurs_max || 0}`, c.connus_max != null ? `Connus ${k.sorts || 0}/${c.connus_max}` : "",
      c.prepares_max != null ? `Préparés ${k.prepares || 0}/${c.prepares_max}` : ""].filter(Boolean);
    let lvl = -1, rows = "";
    for (const sp of c.sorts) {
      if (sp.niveau !== lvl) { lvl = sp.niveau; rows += `<h4>${lvl ? "Niveau " + lvl : "Sorts mineurs"}</h4>`; }
      const canPrep = c.mode === "prepared" && sp.niveau > 0 && !sp.domaine && !sp.accorde;
      const calc = sp.calcul || {};
      rows += `<div class="spell ${!sp.prepare && sp.niveau ? "dim" : ""}">
        ${canPrep ? `<button class="dot ${sp.prepare ? "on" : ""}" data-op="${attr([{ op: "spell_prepare", cls: c.classe, nom: sp.nom }])}" title="Préparé"></button>` : `<span class="dot ${sp.niveau ? "on locked" : "free"}"></span>`}
        <button class="sp-name" data-act="spell" data-cls="${esc(c.classe)}" data-n="${esc(sp.nom)}">${esc(sp.nom)}
          ${sp.concentration ? '<span class="tag">C</span>' : ""}${sp.rituel ? '<span class="tag">R</span>' : ""}${sp.accorde ? '<span class="tag ok">accordé</span>' : ""}
          <small>${esc([sp.ecole, sp.temps, sp.portee].filter(Boolean).join(" · "))}</small></button>
        ${sp.test === "A" || sp.test === "AC" ? rollBtn({ kind: "spell_attack", spell: sp.nom, classe: c.classe }, `🎲 ${sgn(c.attaque)}`, "btn small") : ""}
        ${calc.degats || calc.soins ? rollBtn({ kind: "spell_damage", spell: sp.nom, classe: c.classe }, esc(calc.degats || calc.soins), "btn small") : ""}
      </div>`;
    }
    return `<div class="caster"><h3>${esc(c.classe)} ${c.niveau}</h3>
      <div class="stats small"><div class="stat"><span class="k">DD</span><span class="v">${c.dc}</span></div>
        <div class="stat"><span class="k">Attaque</span><span class="v">${sgn(c.attaque)}</span></div>
        <div class="stat"><span class="k">${esc(abbr(c.carac))}</span><span class="v">${sgn(c.mod)}</span></div></div>
      <div class="chips">${counts.map((x) => `<span class="chip">${esc(x)}</span>`).join("")}<span class="chip">Niveau max ${c.niveau_max}</span></div>
      ${c.sorts.length ? `<div class="spells">${rows}</div>` : '<p class="muted">Aucun sort pour l\'instant.</p>'}
      <button class="btn" data-act="spell-add" data-cls="${esc(c.classe)}">📖 Ajouter des sorts</button></div>`;
  }).join("");
  const extra = (title, list) => (list.length ? `<h3>${title}</h3><div class="spells">${list.map((g) => `<div class="spell"><span class="dot free"></span>
      <button class="sp-name" data-act="spell" data-cls="" data-n="${esc(g.nom)}">${esc(g.nom)}<small>${esc([g.source, g.usage, g.niveau ? "niveau " + g.niveau : ""].filter(Boolean).join(" · "))}</small></button></div>`).join("")}</div>` : "");
  return card("magie", "Magie", `${m.bloque ? `<div class="banner warn">🔒 ${esc(m.bloque)}</div>` : ""}
    ${m.concentration ? `<div class="banner">🧠 Concentration : <b>${esc(m.concentration)}</b> ${opBtn({ op: "break_concentration" }, "Rompre", "btn small")}</div>` : ""}
    ${slots ? `<h3>Emplacements</h3><div class="lines">${slots}</div><p class="muted small">Pastille pleine = disponible. Touchez pour dépenser / récupérer.</p>` : ""}
    ${casters}${extra("Sorts accordés", m.accordes)}${extra("Sorts raciaux", m.raciaux)}`);
}

async function spellModal(name, cls, preOps = []) {
  let sp;
  try { sp = await api("/api/spell", { method: "POST", body: { nom: name, character_id: S.id } }); }
  catch (e) { toast(e.message, "err"); return; }
  const m = S.sheet.magie;
  const levels = [];
  if (sp.niveau) {
    m.emplacements.forEach((n, i) => { if (n && i + 1 >= sp.niveau) levels.push({ value: i + 1, label: `Niveau ${i + 1} (${n - m.utilises[i]} / ${n})` }); });
    if (m.pacte.n && m.pacte.niveau >= sp.niveau) levels.push({ value: m.pacte.niveau, label: `Pacte niv. ${m.pacte.niveau} (${m.pacte.n - m.pacte.utilises} / ${m.pacte.n})` });
  }
  const calc = sp.calcul || {};
  const body = modal(esc(sp.nom), `<p class="muted">${sp.niveau ? "Niveau " + sp.niveau : "Sort mineur"} · ${esc(sp.ecole || "")}${sp.concentration ? " · concentration" : ""}${sp.rituel ? " · rituel" : ""}</p>
    <dl class="kv"><dt>Temps</dt><dd>${esc(sp.temps || "—")}</dd><dt>Portée</dt><dd>${esc(sp.portee || "—")}</dd>
      <dt>Composantes</dt><dd>${esc(sp.composantes || "—")}</dd><dt>Durée</dt><dd>${esc(sp.duree || "—")}</dd>
      ${calc.degats ? `<dt>Dégâts</dt><dd>${esc(calc.degats)} ${esc(calc.type_degats || "")}</dd>` : ""}${calc.soins ? `<dt>Soins</dt><dd>${esc(calc.soins)}</dd>` : ""}</dl>
    <div class="desc">${esc(sp.description || "")}</div>
    <div class="form">
      ${levels.length ? `<label>Emplacement<select id="sp-level">${options(levels, levels[0].value)}</select></label>` : ""}
      ${sp.buff ? `<label>Cible<select id="sp-target"><option value="soi">Moi</option><option value="allie">Un allié</option></select></label>` : ""}
    </div>
    <div class="row wrap">
      <button class="btn primary" data-cast="1">✨ Lancer${sp.niveau ? " (dépense l'emplacement)" : ""}</button>
      ${sp.niveau ? '<button class="btn" data-cast="0">Lancer sans emplacement</button>' : ""}
      ${sp.test === "A" || sp.test === "AC" ? '<button class="btn" data-sroll="spell_attack">🎲 Attaque</button>' : ""}
      ${calc.degats || calc.soins ? `<button class="btn" data-sroll="spell_damage">🎲 ${calc.soins && !calc.degats ? "Soins" : "Dégâts"}</button>` : ""}
    </div>`, { wide: true });
  const lvl = () => +(($("#sp-level") || {}).value || 0);
  body.addEventListener("click", async (e) => {
    const c = e.target.closest("[data-cast]");
    if (c) {
      const target = ($("#sp-target") || {}).value || "soi";
      const r = await op([...preOps, { op: "cast", nom: sp.nom, use_slot: c.dataset.cast === "1", slot_level: lvl(), target }]);
      if (r && !(r.errors || []).length) closeModal();
      return;
    }
    const rr = e.target.closest("[data-sroll]");
    if (rr) roll({ kind: rr.dataset.sroll, spell: sp.nom, classe: cls, slot_level: lvl() });
  });
}

/* ------------------------------------------------------------------ Inventaire */
function inventoryCard() {
  const s = S.sheet, c = S.char, inv = s.inventaire, cat = S.cat || { armes: [], armures: [], boucliers: [] };
  const coins = Object.keys(c.pieces).map((k) => `<label class="coin">${k.toUpperCase()}<input type="number" min="0" value="${c.pieces[k]}" data-setin="pieces" data-key="${k}"></label>`).join("");
  const ch = inv.charge;
  const items = inv.objets.map((o) => `<div class="row-line item"><span class="name" title="${esc(o.description)}">${esc(o.nom)} <small>${esc(o.categorie)}${o.poids ? " · " + o.poids + " kg" : ""}</small></span>
      <span class="stepper"><button data-op="${attr([{ op: "item_qty", idx: o.index, qte: o.qte - 1 }])}">−</button><b>${o.qte}</b><button data-op="${attr([{ op: "item_qty", idx: o.index, qte: o.qte + 1 }])}">＋</button></span></div>`).join("");
  const magic = inv.magiques.map((o) => `<div class="row-line item rar-${esc(o.rarete_cle)}"><span class="name" title="${esc(o.description)}">${esc(o.nom)} <small>${esc([o.type, o.rarete, o.lien ? "harmonisation" : ""].filter(Boolean).join(" · "))}</small></span>
      <label class="check"><input type="checkbox" ${o.equipe ? "checked" : ""} data-chk="${attr({ op: "magic_equip", idx: o.index })}"> équipé</label>
      ${o.lien ? `<label class="check"><input type="checkbox" ${o.harmonise ? "checked" : ""} data-chk="${attr({ op: "magic_attune", idx: o.index })}"> harmonisé</label>` : ""}
      <button class="icon-btn" data-op="${attr([{ op: "magic_remove", idx: o.index }])}" aria-label="Retirer">✕</button></div>`).join("");
  const wsel = (key, i, slot) => {
    const type = key === "armes_cac" ? "cac" : "distance";
    const list = cat.armes.filter((w) => w.type === type || (type === "cac" && w.lancer)).map((w) => w.nom);
    return `<select data-weapon="${key}" data-i="${i}"><option value="">— vide —</option>${options(list.includes(slot.nom) || !slot.nom ? list : [slot.nom, ...list], slot.nom)}</select>`;
  };
  return card("sac", "Inventaire", `
    <div class="coins">${coins}</div>
    <div class="row-line"><span class="name">Charge ${ch.poids} / ${ch.capacite} kg</span><span class="${ch.etat === "ok" ? "muted" : "bad"}">${esc(ch.message)}</span></div>
    <h3>Armure & armes équipées</h3>
    <div class="form grid2">
      <label>Armure<select data-armor="nom">${options(cat.armures.map((a) => a.nom), c.armure.nom)}</select></label>
      <label>Bouclier<select data-armor="bouclier"><option value="">— aucun —</option>${options(cat.boucliers, c.armure.bouclier ? c.armure.bouclier_nom : "")}</select></label>
      ${c.armes_cac.map((w, i) => `<label>Corps à corps ${i + 1}${wsel("armes_cac", i, w)}</label>`).join("")}
      ${c.armes_distance.map((w, i) => `<label>Distance ${i + 1}${wsel("armes_distance", i, w)}</label>`).join("")}
    </div>
    <h3>Objets</h3><div class="lines">${items || '<p class="muted">Sac vide.</p>'}</div>
    <div class="row wrap"><button class="btn" data-act="item-add">＋ Objet</button><button class="btn" data-act="pack-add">＋ Paquetage</button></div>
    <h3>Objets magiques <small class="muted">(${inv.harmonises} / ${inv.harmonisation_max} harmonisés)</small></h3>
    <div class="lines">${magic || '<p class="muted">Aucun.</p>'}</div>
    <button class="btn" data-act="magic-add">＋ Objet magique</button>
    <label class="block-label">Notes d'inventaire<textarea data-set="inventaire" rows="3">${esc(c.inventaire)}</textarea></label>`);
}

/* ------------------------------------------------------------------ Choix de création / progression
 * Répartis comme dans l'application bureau : Classes, Caractéristiques, Race/Historique/Langues, Histoire (RP),
 * Progression/Dons. Les « choix à faire » du moteur (missing_choices) portent la clé de leur onglet. */
function todoBanner(tab) {
  const list = S.sheet.a_faire.filter((m) => m.onglet === tab);
  return list.length ? `<div class="banner warn"><b>Choix à faire ici</b><ul>${list.map((m) => `<li>${esc(m.message)}</li>`).join("")}</ul></div>` : "";
}
const needCat = (id, title) => card(id, title, '<p class="muted">Chargement du catalogue…</p>');
/* Ensembles d'options du moteur (option_sets), rangés dans l'onglet où l'application bureau les affiche
 * (core/missing.py : espèce -> race, outils / doublons -> compétences, dons -> progression, le reste -> classes). */
function optTab(key) {
  if (key === "ascendance_raciale" || key.startsWith("espece:")) return "race";
  if (key.startsWith("outil:") || key.startsWith("doublon:")) return "caracteristiques";
  if (key.startsWith("don:")) return "progression";
  return "classes";
}
function optSets(tab) {
  return S.sheet.options.ensembles.filter((st) => optTab(st.key) === tab).map((st) => `<div class="opt-set"><b>${esc(st.label)}</b> <small>${st.chosen.filter(Boolean).length} / ${st.total}</small>
      <div class="form grid2">${Array.from({ length: st.total }, (_, i) => `<select data-optset="${esc(st.key)}" data-i="${i}"><option value="">— choisir —</option>${options(
        [...new Set([...(st.chosen[i] ? [st.chosen[i]] : []), ...st.options.map((x) => x.nom).filter((n) => !st.chosen.includes(n))])], st.chosen[i] || "")}</select>`).join("")}</div></div>`).join("");
}
/* Styles de combat / modèles d'armure : onglet « En partie », comme sur le bureau. */
function stylesCard() {
  const st = S.sheet.combat.styles;
  if (!st.length) return "";
  return card("styles", "Styles de combat", `${todoBanner("combat")}<div class="form grid2">${st.map((sl) => `<label>${esc(sl.kind === "modele" ? "Modèle d'armure" : "Style de combat")} — ${esc(sl.classe)}
      <select data-style="${esc(sl.id)}"><option value="">— choisir —</option>${options(sl.options.map((o) => o.nom), sl.choix)}</select></label>`).join("")}</div>`);
}

function classesCard() {
  const s = S.sheet, c = S.char, cat = S.cat;
  if (!cat) return needCat("classes", "Classes");
  const classes = s.classes.map((k) => `<div class="row-line"><span class="name">${esc(k.nom)} ${k.niveau} <small>dé de vie ${esc(k.de_vie)}</small></span>
      ${k.niveau >= k.niveau_sous_classe ? `<select data-classsub="${k.index}"><option value="">— sous-classe —</option>${options(k.sous_classes, k.sous_classe)}</select>` : `<small class="muted">sous-classe au niveau ${k.niveau_sous_classe}</small>`}</div>`).join("");
  const multi = `<label class="check"><input type="checkbox" ${c.multiclassage ? "checked" : ""} data-chk="${attr({ op: "multiclass" })}"> Multiclassage autorisé (le niveau supérieur proposera d'autres classes)</label>`;
  const hpMode = `<div class="form grid2"><label>PV par niveau<select data-opsel="hp_mode">${options([{ value: "moyenne", label: "Moyenne fixe" }, { value: "jets", label: "Jets de dés" }], c.pv_mode)}</select></label></div>`;
  const o = s.options;
  const sets = optSets("classes");
  let occult = "";
  if (o.pacte) occult += `<label>Faveur de pacte<select data-opsel="pact" ${o.pacte.disponible ? "" : "disabled"}><option value="">— aucun —</option>${options(o.pacte.options, o.pacte.choix)}</select></label>`;
  if (o.manifestations) {
    const mf = o.manifestations;
    occult += `<p>Manifestations occultes : <b>${mf.choisies.length} / ${mf.total}</b></p><div class="chips">${mf.choisies.map((x) => `<span class="chip" title="${esc(x.description)}">${esc(x.nom)} <button class="x" data-op="${attr([{ op: "manifestation_remove", name: x.nom }])}">✕</button></span>`).join("")}
      ${mf.choisies.length < mf.total ? '<button class="chip add" data-act="manif-add">＋ Manifestation</button>' : ""}</div>`;
  }
  const feats = s.classes.map((k) => `<h4>${esc(k.nom)} ${k.niveau}${k.sous_classe ? " — " + esc(k.sous_classe) : ""}</h4>${k.aptitudes.filter((f) => f.debloque).map((f) => `<details class="feat"><summary>niv. ${f.niveau} — ${esc(f.nom)}</summary><p>${esc(f.description)}</p></details>`).join("")}`).join("");
  return card("classes", "Classes", `${todoBanner("classes")}
    <div class="lines">${classes}</div>${multi}${hpMode}
    ${sets ? `<h3>Options de classe</h3>${sets}` : ""}
    ${occult ? `<h3>Pacte</h3><div class="form">${occult}</div>` : ""}
    <h3>Maîtrises</h3><p class="small">Armures : ${esc(s.maitrises.armures.join(", ") || "—")}<br>Armes : ${esc(s.maitrises.armes.join(", ") || "—")}</p>
    <h3>Aptitudes de classe</h3>${feats}`);
}

function scoresCard() {
  const s = S.sheet, c = S.char, cat = S.cat;
  if (!cat) return needCat("scores", "Valeurs de caractéristiques");
  const rule = s.race_rule;
  let scores = `<div class="form grid2"><label>Méthode<select data-setsel="methode">${options([{ value: "achat", label: "Achat de points" }, { value: "des", label: "Tirage 4d6" }, { value: "manuel", label: "Saisie manuelle" }], c.methode)}</select></label></div>`;
  scores += `<div class="score-grid">${s.abilities.map((a) => {
    let ctl = "";
    if (c.methode === "achat") ctl = `<span class="stepper"><button data-op="${attr([{ op: "buy", ability: a.nom, delta: -1 }])}">−</button><b>${a.achat}</b><button data-op="${attr([{ op: "buy", ability: a.nom, delta: 1 }])}" ${a.peut_monter ? "" : "disabled"}>＋</button></span>`;
    else if (c.methode === "manuel") ctl = `<input type="number" min="1" max="30" value="${a.manuel}" data-setin="scores_manuel" data-key="${esc(a.nom)}">`;
    else ctl = `<select data-assign="${esc(a.nom)}"><option value="-1">—</option>${s.tirages.map((t, i) => opt(i, a.tirage, `${t.total} (${t.des.join(",")})`)).join("")}</select>`;
    const p = a.parts;
    return `<div class="score-cell"><b>${esc(a.abbr)}</b>${ctl}<small>${a.score} (${sgn(a.mod)}) ${p.race ? "· race " + sgn(p.race) : ""}${p.asi ? " · amél. " + sgn(p.asi) : ""}</small></div>`;
  }).join("")}</div>`;
  if (c.methode === "achat") scores += `<p class="muted small">Points restants : ${s.point_buy.restant} / ${s.point_buy.total}</p>`;
  if (c.methode === "des") scores += `<div class="row wrap">${opBtn({ op: "roll_scores" }, "🎲 Relancer 4d6 ×6 (serveur)")}${opBtn({ op: "auto_assign" }, "Répartition automatique")}</div>`;
  if (rule.libres && rule.libres.length) {
    const choices = rule.choix || cat.caracteristiques;
    scores += `<h4>Bonus ${rule.origine === "historique" ? "de l'historique" : "raciaux"} au choix ${rule.libres.map((b) => "+" + b).join(" / ")}</h4>
      <div class="form grid3">${rule.libres.map((b, k) => `<label>+${b}<select data-freepick="${k}"><option value="">—</option>${options(choices, (c.bonus_libres || [])[k] || "")}</select></label>`).join("")}</div>
      ${rule.alternative && rule.alternative.length ? `<label class="check"><input type="checkbox" ${c.bonus_alt ? "checked" : ""} data-chk="${attr({ op: "alt_rule" })}"> Variante +${rule.alternative.join(" / +")}</label>` : ""}`;
  }
  if (Object.keys(rule.fixe || {}).length) scores += `<p class="muted small">Bonus fixes : ${Object.entries(rule.fixe).map(([k, v]) => `${esc(k)} ${sgn(v)}`).join(", ")}</p>`;
  const extra = optSets("caracteristiques");
  return card("scores", "Valeurs de caractéristiques", todoBanner("caracteristiques") + scores
    + (extra ? `<h3>Outils et maîtrises au choix</h3>${extra}` : ""));
}

function raceCard() {
  const s = S.sheet, c = S.char, cat = S.cat;
  if (!cat) return needCat("race", "Race, historique, langues");
  const races = cat.races.filter((r) => edOk(cat.editions.races[r]) || r === c.race);
  const bgs = cat.historiques.filter((h) => edOk(cat.editions.historiques[h]) || h === c.historique);
  const img = raceImg(c.race, c.sous_race);
  const langs = `<div class="chips">${(c.langues_liste || []).map((l) => `<span class="chip">${esc(l)} <button class="x" data-op="${attr([{ op: "toggle_language", name: l }])}">✕</button></span>`).join("")}
      <button class="chip add" data-act="lang-add">＋ Langue</button></div><p class="muted small">${s.langues.connues} / ${s.langues.permises} langues</p>`;
  return card("race", "Race, historique, langues", `${todoBanner("race")}
    <div class="race-head"><div class="medal big" style="background-image:url('${img}')"></div>
    <div class="form grid2 grow">
      <label>Espèce / race<select data-opsel="race">${options(races, c.race)}</select></label>
      ${s.sous_races.length ? `<label>Sous-race<select data-opsel="subrace"><option value="">— choisir —</option>${options(s.sous_races, c.sous_race)}</select></label>` : ""}
      <label>Historique<select data-opsel="background">${options(bgs, c.historique)}</select></label>
    </div></div>
    ${optSets("race") ? `<h3>Choix de l'espèce</h3>${optSets("race")}` : ""}
    <h3>Langues</h3>${langs}
    <h3>Traits d'espèce</h3>${s.race_traits.map((t) => `<details class="feat"><summary>${esc(t.nom)}</summary><p>${esc(t.description)}</p></details>`).join("") || '<p class="muted">—</p>'}`);
}

function identityCard() {
  const c = S.char, cat = S.cat;
  if (!cat) return needCat("identite", "Identité");
  return card("identite", "Identité", `<div class="form grid2">
      <label>Nom<input data-set="nom" value="${esc(c.nom)}" maxlength="80"></label>
      <label>Joueur<input data-set="joueur" value="${esc(c.joueur)}" maxlength="40"></label>
      <label>Alignement<select data-setsel="alignement">${options(cat.alignements, c.alignement)}</select></label>
    </div>`);
}

function progressCard() {
  const s = S.sheet, c = S.char, cat = S.cat;
  if (!cat) return needCat("progression", "Progression, dons");
  const asi = s.asi.map((sl) => {
    const ch = sl.choix || { mode: "aucun" };
    const abSel = (k, v) => `<select data-asi="${esc(sl.id)}" data-k="${k}">${options(cat.caracteristiques, v)}</select>`;
    return `<div class="asi"><b>${esc(sl.label)}</b>
      <select data-asi="${esc(sl.id)}" data-k="mode">${options([{ value: "aucun", label: "— À choisir —" }, { value: "plus2", label: "+2 à une caractéristique" }, { value: "plus1x2", label: "+1 à deux caractéristiques" }, { value: "don", label: "Un don" }], ch.mode)}</select>
      ${ch.mode === "plus2" ? abSel("a1", ch.a1 || "Force") : ""}
      ${ch.mode === "plus1x2" ? abSel("a1", ch.a1 || "Force") + abSel("a2", ch.a2 || "Dextérité") : ""}
      ${ch.mode === "don" ? `<button class="btn small" data-act="feat" data-slot="${esc(sl.id)}">${ch.don ? "🏅 " + esc(ch.don) : "Choisir un don…"}</button>
        ${sl.etat ? `<small class="${sl.etat[0] === "ok" ? "ok" : "bad"}">${sl.etat[0] === "ok" ? "✔ prérequis rempli" : "✖ " + esc(sl.etat[1])}</small>` : ""}` : ""}</div>`;
  }).join("");
  const all = s.a_faire.length
    ? `<div class="banner warn"><b>Choix à faire sur la fiche</b><ul>${s.a_faire.map((m) => `<li><a href="#" data-act="goto" data-k="${esc(m.onglet)}">${esc(TAB_TITLE[m.onglet] || m.onglet)}</a> — ${esc(m.message)}</li>`).join("")}</ul></div>`
    : '<div class="banner ok">✔ Aucun choix en attente.</div>';
  return card("progression", "Progression, dons", `${all}
    <div class="row wrap">
      <label class="inline">Expérience <input type="number" min="0" data-set="experience" value="${c.experience}"></label>
      <span class="muted">Niveau ${s.resume.niveau}</span>
      ${s.niveau_max_atteint ? "" : `<button class="btn primary" data-act="levelup">▲ Niveau supérieur</button>`}
    </div>
    <h3>Améliorations de caractéristiques & dons</h3>${asi || '<p class="muted">Aucune amélioration pour l\'instant (niveau 4, 8, 12…).</p>'}
    ${optSets("progression") ? `<h3>Choix des dons</h3>${optSets("progression")}` : ""}`);
}

function menagerieCard() {
  const list = S.char.menagerie || [];
  return card("menagerie", "Ménagerie & montures", `${list.length ? `<div class="lines">${list.map((m) => `<div class="row-line"><span class="name">${esc(m.nom || m.creature || "Créature")} <small>${esc([m.type, m.creature && m.nom ? m.creature : ""].filter(Boolean).join(" · "))}</small></span></div>`).join("")}</div>` : '<p class="muted">Aucun familier, monture ou invocation.</p>'}
    <p class="muted small">La gestion de la ménagerie n'est pas encore portée sur la version web : utilisez l'application bureau (les données sont conservées dans la fiche et dans l'export JSON).</p>`);
}

function notesCard() {
  const c = S.char;
  const ta = (f, label, rows = 5) => `<label class="block-label">${label}<textarea data-set="${f}" rows="${rows}">${esc(c[f])}</textarea></label>`;
  return card("notes", "Notes & roleplay", ta("traits", "Traits de personnalité, idéaux, liens, défauts", 4) + ta("histoire", "Histoire", 6) + ta("notes", "Notes de session", 6));
}

function toolsCard() {
  return card("outils", "Outils", `<div class="row wrap">
      <a class="btn" href="/api/characters/${encodeURIComponent(S.id)}/export.json">⬇ Exporter (JSON compatible bureau)</a>
      <button class="btn" data-act="import-replace">⬆ Remplacer par un fichier JSON</button>
      <a class="btn" href="/">← Lobby</a>
      <button class="btn bad" data-act="delete">Supprimer le personnage</button></div>
    <p class="muted small">Révision ${S.rev}. Les modifications sont enregistrées dans Firestore et synchronisées sur toutes les fenêtres ouvertes.</p>`);
}

/* ------------------------------------------------------------------ Montée de niveau (assistant) */
const LU = { cls: "", ops: [], view: null, q: {} };
async function openLevelUp() {
  if (!(await ensureWriter())) return;
  LU.cls = ""; LU.ops = []; LU.view = null; LU.q = {};
  await luCall();
  if (!LU.view) return;
  modal("▲ Niveau supérieur", '<div id="lu"></div>', { wide: true });
  luDraw();
}
async function luCall(o) {
  if (o) LU.ops.push(o);
  try {
    const v = await api(`/api/characters/${encodeURIComponent(S.id)}/levelup`, { method: "POST", body: { classe: LU.cls, ops: LU.ops } });
    if (o && v.errors && v.errors.length) { LU.ops.pop(); v.errors.forEach((e) => toast(e, "err")); }
    LU.view = v; LU.cls = v.classe;
  } catch (e) { if (o) LU.ops.pop(); toast(e.message, "err"); }
  luDraw();
}
function luDraw() {
  const box = $("#lu"); const v = LU.view; if (!box || !v) return;
  const st = box.closest(".modal-body").scrollTop;
  const c = v.choix;
  let choices = "";
  if (c.sous_classe) choices += `<label>Sous-classe<select data-lu="sub"><option value="">— choisir —</option>${options(c.sous_classe.options, c.sous_classe.choix)}</select></label>`;
  for (const sl of c.asi) {
    const ch = sl.choix || { mode: "aucun" };
    const ab = (k, val) => `<select data-lu="asi" data-slot="${esc(sl.id)}" data-k="${k}">${options(S.cat.caracteristiques, val)}</select>`;
    choices += `<div class="asi"><b>${esc(sl.label)}</b><select data-lu="asi" data-slot="${esc(sl.id)}" data-k="mode">${options([{ value: "aucun", label: "— À choisir —" }, { value: "plus2", label: "+2 à une caractéristique" }, { value: "plus1x2", label: "+1 à deux caractéristiques" }, { value: "don", label: "Un don" }], ch.mode)}</select>
      ${ch.mode === "plus2" ? ab("a1", ch.a1 || "Force") : ""}${ch.mode === "plus1x2" ? ab("a1", ch.a1 || "Force") + ab("a2", ch.a2 || "Dextérité") : ""}
      ${ch.mode === "don" ? `<button class="btn small" data-lu-feat="${esc(sl.id)}">${ch.don ? "🏅 " + esc(ch.don) : "Choisir un don…"}</button>${sl.etat ? `<small class="${sl.etat[0] === "ok" ? "ok" : "bad"}">${sl.etat[0] === "ok" ? "✔" : "✖ " + esc(sl.etat[1])}</small>` : ""}` : ""}</div>`;
  }
  for (const sl of c.styles) choices += `<label>${sl.kind === "modele" ? "Modèle d'armure" : "Style de combat"}<select data-lu="style" data-slot="${esc(sl.id)}"><option value="">— choisir —</option>${options(sl.options.map((o) => o.nom), sl.choix)}</select></label>`;
  if (c.pacte) choices += `<label>Faveur de pacte<select data-lu="pact"><option value="">— choisir —</option>${options(c.pacte.options, c.pacte.choix)}</select></label>`;
  if (c.manifestations) {
    const m = c.manifestations;
    choices += Array.from({ length: m.nombre }, (_, i) => `<label>Manifestation ${i + 1}<select data-lu="invocation" data-i="${i}"><option value="">— choisir —</option>${options(m.options.map((o) => o.nom), m.choisies[i] || "")}</select></label>`).join("");
  }
  const spells = v.sorts.map((b) => {
    const q = norm(LU.q[b.classe] || "");
    const avail = b.options.filter((sp) => !q || norm(sp.nom).includes(q));
    const p = b.prepares;
    const mine = b.mes_sorts.map((sp) => `<div class="row-line"><span class="name">${sp.nouveau ? "✦ " : ""}${esc(sp.nom)} <small>${sp.niveau ? "niv. " + sp.niveau : "mineur"}</small></span>
        ${sp.nouveau ? `<button class="mini" data-lu-unlearn="${esc(sp.nom)}" data-cls="${esc(b.classe)}">✕</button>` : ""}
        ${sp.niveau && p && !p.toujours && !sp.accorde ? `<button class="dot ${sp.prepare ? "on" : ""}" data-lu-prep="${esc(sp.nom)}" data-cls="${esc(b.classe)}" data-on="${sp.prepare ? 0 : 1}" title="Préparé"></button>` : ""}</div>`).join("");
    return `<div class="lu-spells"><h3>${esc(b.classe)} — sorts (niveau max ${b.niveau_max})</h3>
      <div class="chips"><span class="chip">Mineurs ${b.mineurs[0]} / ${b.mineurs[1]}</span>${b.quota ? `<span class="chip">${esc(b.quota_label)} ${b.quota[0]} / ${b.quota[1]}</span>` : ""}${p ? `<span class="chip">Préparés ${p.prepares} / ${p.maximum}</span>` : ""}</div>
      <div class="lines">${mine || '<p class="muted">Aucun.</p>'}</div>
      <input type="search" data-lu-q="${esc(b.classe)}" value="${esc(LU.q[b.classe] || "")}" placeholder="Rechercher un sort…">
      <div class="lines scroll">${avail.slice(0, 120).map((sp) => `<div class="row-line"><span class="name" title="${esc(sp.description)}">${esc(sp.nom)} <small>${sp.niveau ? "niv. " + sp.niveau : "mineur"} · ${esc(sp.ecole)}</small></span><button class="mini" data-lu-learn="${esc(sp.nom)}" data-cls="${esc(b.classe)}">＋</button></div>`).join("") || '<p class="muted">Quota atteint ou aucun sort disponible.</p>'}</div></div>`;
  }).join("");
  box.innerHTML = `
    ${v.options.length > 1 ? `<label>Classe<select data-lu="cls">${v.options.map((o) => opt(o.classe, v.classe, `${o.classe} ${o.avant || "—"} → ${o.apres}${o.prerequis ? " ⚠" : ""}`)).join("")}</select></label>` : ""}
    <div class="banner"><b>${esc(v.titre)}</b> · niveau global ${v.niveau_global[0]} → ${v.niveau_global[1]} · PV ${v.pv.avant} → <b>${v.pv.apres}</b> (+${v.pv.gain})</div>
    ${v.prerequis ? `<div class="banner warn">⚠ Prérequis de multiclassage : ${esc(v.prerequis)}</div>` : ""}
    <h3>Nouvelles aptitudes</h3>${v.aptitudes.map((f) => `<details class="feat"><summary>✦ ${esc(f.nom)}</summary><p>${esc(f.description)}</p></details>`).join("") || '<p class="muted">Progression des valeurs seulement.</p>'}
    ${choices ? `<h3>Choix</h3><div class="form">${choices}</div>` : ""}
    ${spells}
    ${v.manquants.length ? `<div class="banner warn"><b>Choix manquants</b><ul>${v.manquants.map((m) => `<li>${esc(m.message)}</li>`).join("")}</ul></div>` : '<div class="banner ok">✔ Tout est prêt.</div>'}
    ${v.ensuite.length ? `<p class="muted small">Ensuite : ${esc(v.ensuite.map((m) => m.message).join(" ; "))}</p>` : ""}
    <div class="row-end"><button class="btn" data-close>Annuler</button><button class="btn primary" data-lu-confirm ${v.pret ? "" : "disabled"}>✔ Confirmer le niveau</button></div>`;
  box.closest(".modal-body").scrollTop = st;
  if (!box._wired) { box._wired = true; wireLevelUp(box); }
}
function wireLevelUp(box) {
  box.addEventListener("change", (e) => {
    const el = e.target.closest("select[data-lu]"); if (!el) return;
    const k = el.dataset.lu, val = el.value;
    if (k === "cls") { LU.cls = val; LU.ops = []; return luCall(); }
    if (k === "sub") return luCall({ op: "sub", name: val });
    if (k === "style") return luCall({ op: "style", slot: el.dataset.slot, name: val });
    if (k === "pact") return luCall({ op: "pact", name: val });
    if (k === "invocation") return luCall({ op: "invocation", index: +el.dataset.i, name: val });
    if (k === "asi") {
      const sl = LU.view.choix.asi.find((x) => x.id === el.dataset.slot);
      const ch = { mode: "aucun", a1: "Force", a2: "Dextérité", don: "", don_carac: "", ...(sl.choix || {}) };
      ch[el.dataset.k] = val;
      return luCall({ op: "asi", slot: sl.id, ...ch });
    }
  });
  box.addEventListener("input", (e) => {
    const el = e.target.closest("[data-lu-q]"); if (!el) return;
    LU.q[el.dataset.luQ] = el.value;
    const pos = el.selectionStart, key = el.dataset.luQ;
    luDraw();
    const n = box.querySelector(`[data-lu-q="${CSS.escape(key)}"]`); if (n) { n.focus(); n.setSelectionRange(pos, pos); }
  });
  box.addEventListener("click", async (e) => {
    const t = e.target.closest("button"); if (!t) return;
    const d = t.dataset;
    if (d.luLearn) return luCall({ op: "learn", cls: d.cls, name: d.luLearn });
    if (d.luUnlearn) return luCall({ op: "unlearn", cls: d.cls, name: d.luUnlearn });
    if (d.luPrep) return luCall({ op: "prepare", cls: d.cls, name: d.luPrep, on: d.on === "1" });
    if (d.luFeat) {
      const slot = d.luFeat;
      const keep = { cls: LU.cls, ops: [...LU.ops] };
      return picker("Choisir un don", S.cat.dons.filter((f) => edOk(f.edition)).map((f) => ({ value: f.nom, label: f.nom, sub: [f.prerequis && f.prerequis !== "Aucun" ? "Prérequis : " + f.prerequis : "", f.asi].filter(Boolean).join(" · ") })), async (it) => {
        const sl = LU.view.choix.asi.find((x) => x.id === slot);
        const feat = S.cat.dons.find((f) => f.nom === it.value);
        LU.cls = keep.cls; LU.ops = keep.ops;
        modal("▲ Niveau supérieur", '<div id="lu"></div>', { wide: true });
        await luCall({ op: "asi", slot, mode: "don", a1: (sl.choix || {}).a1 || "Force", a2: (sl.choix || {}).a2 || "Dextérité", don: it.value, don_carac: (feat.carac_choix || [])[0] || "" });
      });
    }
    if ("luConfirm" in d) {
      t.disabled = true;
      try {
        const r = await api(`/api/characters/${encodeURIComponent(S.id)}/levelup`, { method: "POST", body: { classe: LU.cls, ops: LU.ops, confirm: true } });
        closeModal(); setState(r); (r.messages || []).forEach((m) => toast(m));
      } catch (err) { toast(err.message, "err"); t.disabled = false; }
    }
  });
}

/* ------------------------------------------------------------------ actions */
function useTile(a) {
  if (!a.disponible) { toast(`${a.nom} : ${a.raison || "indisponible"}`, "err"); return; }
  if (a.sort) { spellModal(a.sort, "", [{ op: "turn_use", tile: a.id }]); return; }
  if (a.id === "potion:boire") {
    const ps = S.sheet.tour.potions;
    if (!ps.length) { toast("Aucune potion dans l'inventaire.", "err"); return; }
    picker("Boire une potion", ps.map((p, i) => ({ value: i, label: p.nom, sub: "× " + p.qte })), (it) => op([{ op: "turn_use", tile: a.id, potion: it.value }]));
    return;
  }
  if (a.id === "classe:cap:forme_sauvage") { beastPicker((beast) => op([{ op: "turn_use", tile: a.id, beast }])); return; }
  op([{ op: "turn_use", tile: a.id }]);
}
function beastPicker(onPick) {
  const list = ((S.sheet.formes || {}).druide || {}).betes || [];
  picker("Forme sauvage — quelle bête ?", list.map((b) => ({ value: b.nom, label: b.nom, sub: `FP ${b.fp} · ${b.pv} PV · CA ${b.ca} · ${b.vitesse}` })), (it) => onPick(it.value));
}

const ACT = {
  edit() { S.edit = !S.edit; render(); },
  levelup: openLevelUp,
  goto(el) {
    if (document.body.classList.contains("mobile")) { setTab("plus"); return; }
    const k = el.dataset.k === "druide" && !isDruid() ? "combat" : el.dataset.k;
    setDTab(DESK_TABS.some(([x]) => x === k) ? k : "progression");
  },
  detach() { window.open(`/character/${encodeURIComponent(S.id)}?detached=true`, "fiche-" + S.id + "-" + Date.now(), "popup=yes,width=980,height=1000"); },
  "hp-quick"() { setTab("actions"); setTimeout(() => { const i = $("#hp-amount"); if (i) i.focus(); }, 50); },
  hp(el) {
    const n = parseInt(($("#hp-amount") || {}).value, 10);
    if (!(n >= 0)) { toast("Indiquez un nombre de PV.", "err"); return; }
    const k = el.dataset.k;
    op([k === "temp" ? { op: "set", field: "pv_temporaires", value: n } : { op: k, amount: n }]);
  },
  pip(el) {
    const total = +el.dataset.total, used = +el.dataset.used, i = +el.dataset.i;
    const next = Math.max(0, Math.min(total, i < total - used ? used + 1 : used - 1));
    if (el.dataset.kind === "slot") op([{ op: "slot_used", level: +el.dataset.level, used: next }], { quiet: true });
    else if (el.dataset.kind === "pact") op([{ op: "pact_used", used: next }], { quiet: true });
    else op([{ op: "resource", key: el.dataset.key, used: next }], { quiet: true });
  },
  tile(el) { const a = S.sheet.tour.actions.find((x) => x.id === el.dataset.id); if (a) useTile(a); },
  beast() { beastPicker((beast) => op([{ op: "form_assume", name: beast }])); },
  spell(el) { spellModal(el.dataset.n, el.dataset.cls); },
  "spell-add"(el) {
    const cls = el.dataset.cls;
    const c = S.sheet.magie.lanceurs.find((x) => x.classe === cls);
    const known = new Set(c.sorts.map((x) => x.nom));
    const byName = new Map((S.cat.sorts || []).map((x) => [x.nom, x]));
    picker(`Ajouter un sort — ${esc(cls)}`, c.apprenables.filter((n) => !known.has(n)).map((n) => {
      const sp = byName.get(n) || {};
      return { value: n, label: n, sub: `${sp.niveau ? "Niveau " + sp.niveau : "Mineur"} · ${sp.ecole || ""}` };
    }), (it) => op([{ op: "spell_add", cls, nom: it.value }]));
  },
  "effect-add"() { picker("Ajouter un état ou un effet", S.cat.effets.map((e) => ({ value: e.key, label: `${e.icone} ${e.nom}`, sub: e.categorie })), (it) => op([{ op: "effect_add", key: it.value }])); },
  "item-add"() {
    picker("Ajouter un objet", S.cat.objets.map((o) => ({ value: o.nom, label: o.nom, sub: [o.categorie, o.prix, o.poids].filter(Boolean).join(" · ") })), (it) => op([{ op: "item_add", nom: it.value, qte: 1 }]), { placeholder: "Rechercher (ou nom libre puis Entrée)…", free: true });
  },
  "pack-add"() { picker("Ajouter un paquetage", S.cat.paquetages.map((p) => ({ value: p, label: p })), (it) => op([{ op: "pack_add", nom: it.value }])); },
  "magic-add"() { picker("Ajouter un objet magique", S.cat.objets_magiques.map((m) => ({ value: m.nom, label: m.nom, sub: [m.type, m.rarete, m.lien ? "harmonisation" : ""].filter(Boolean).join(" · ") })), (it) => op([{ op: "magic_add", nom: it.value }])); },
  "lang-add"() { picker("Ajouter une langue", S.cat.langues.filter((l) => !(S.char.langues_liste || []).includes(l.nom)).map((l) => ({ value: l.nom, label: l.nom, sub: l.categorie })), (it) => op([{ op: "toggle_language", name: it.value }])); },
  "manif-add"() {
    const mf = S.sheet.options.manifestations;
    picker("Manifestation occulte", mf.options.filter((x) => x.etat === "ok").map((x) => ({ value: x.nom, label: x.nom, sub: x.sorts || x.description.slice(0, 120) })), (it) => op([{ op: "manifestation_add", name: it.value }]));
  },
  feat(el) {
    const slot = el.dataset.slot;
    const sl = S.sheet.asi.find((x) => x.id === slot);
    picker("Choisir un don", S.cat.dons.filter((f) => edOk(f.edition)).map((f) => ({ value: f.nom, label: f.nom, sub: [f.prerequis && f.prerequis !== "Aucun" ? "Prérequis : " + f.prerequis : "", f.asi].filter(Boolean).join(" · ") })), (it) => {
      const feat = S.cat.dons.find((f) => f.nom === it.value);
      op([{ op: "asi", slot, mode: "don", a1: (sl.choix || {}).a1 || "Force", a2: (sl.choix || {}).a2 || "Dextérité", don: it.value, don_carac: (feat.carac_choix || [])[0] || "" }]);
    });
  },
  async delete() {
    if (!confirm(`Supprimer définitivement ${S.char.nom || "ce personnage"} ? (Exportez-le d'abord si besoin.)`)) return;
    if (!(await ensureWriter())) return;
    try { await api("/api/characters/" + encodeURIComponent(S.id), { method: "DELETE" }); location.href = "/"; }
    catch (e) { toast(e.message, "err"); }
  },
  "import-replace"() {
    const input = document.createElement("input");
    input.type = "file"; input.accept = ".json,application/json";
    input.onchange = async () => {
      const f = input.files[0]; if (!f) return;
      try {
        const data = JSON.parse(await f.text());
        const r = await api("/api/characters/" + encodeURIComponent(S.id), { method: "PUT", body: { rev: S.rev, character: data } });
        setState(r); toast("Fiche remplacée.");
      } catch (e) { toast(e.status === 409 ? "La fiche a été modifiée entre-temps : rechargée, réessayez." : e.message, "err"); if (e.status === 409) loadCharacter(); }
    };
    input.click();
  },
};

/* Champs de saisie et listes : une opération par changement */
function onChange(e) {
  const el = e.target, d = el.dataset;
  if (d.set) {
    const v = el.type === "number" ? parseInt(el.value || "0", 10) : el.value;
    if (String(S.char[d.set]) !== String(v)) op([{ op: "set", field: d.set, value: v }], { quiet: true });
  } else if (d.setsel) op([{ op: "set", field: d.setsel, value: el.value }], { quiet: true });
  else if (d.setin) op([{ op: "setin", field: d.setin, key: d.key, value: parseInt(el.value || "0", 10) }], { quiet: true });
  else if (d.opsel) {
    const map = { race: { op: "race", name: el.value }, subrace: { op: "subrace", name: el.value }, background: { op: "background", name: el.value },
      hp_mode: { op: "hp_mode", mode: el.value }, pact: { op: "pact", name: el.value } };
    op([map[d.opsel]]);
  } else if (d.classsub !== undefined) op([{ op: "class_sub", idx: +d.classsub, name: el.value }]);
  else if (d.assign) op([{ op: "assign_roll", ability: d.assign, index: +el.value }], { quiet: true });
  else if (d.freepick !== undefined) op([{ op: "free_pick", k: +d.freepick, ability: el.value }], { quiet: true });
  else if (d.asi) {
    const sl = S.sheet.asi.find((x) => x.id === d.asi);
    const ch = { mode: "aucun", a1: "Force", a2: "Dextérité", don: "", don_carac: "", ...(sl.choix || {}) };
    ch[d.k] = el.value;
    op([{ op: "asi", slot: sl.id, ...ch }], { quiet: true });
  } else if (d.style) op([{ op: "style", slot: d.style, name: el.value }], { quiet: true });
  else if (d.optset) op([{ op: "class_option", key: d.optset, index: +d.i, name: el.value }], { quiet: true });
  else if (d.weapon) op([{ op: "weapon", key: d.weapon, i: +d.i, nom: el.value, bonus: 0 }]);
  else if (d.armor) {
    const a = S.char.armure;
    op([{ op: "armor", nom: d.armor === "nom" ? el.value : a.nom, bonus: a.bonus || 0, bouclier: d.armor === "bouclier" ? el.value : (a.bouclier ? a.bouclier_nom : "") }]);
  } else if (d.chk) {
    const base = JSON.parse(d.chk);
    const o = { ...base };
    if (base.op === "magic_equip" || base.op === "magic_attune") o.value = el.checked;
    else o.enabled = el.checked;
    op([o]);
  }
}

/* ------------------------------------------------------------------ mobile : onglets */
function setTab(t) {
  S.tab = t;
  $$("#tabbar [data-tab]").forEach((b) => b.classList.toggle("active", b.dataset.tab === t));
  document.body.dataset.tab = t;
  if (t === "chat") { S.unread = 0; const b = $("#tabbar .badge"); b.hidden = true; const log = $(".chat-log"); if (log) log.scrollTop = log.scrollHeight; }
  render();
  window.scrollTo(0, 0); $("#main").scrollTop = 0;
}

/* Résultat de MON jet : affiché en grand quelques secondes (utile en fenêtre détachée et sur téléphone). */
let popTimer = null;
function showRollPop(e) {
  const pop = $("#roll-pop");
  pop.innerHTML = `<div class="${e.crit ? "crit" : e.fumble ? "fumble" : ""}"><small>${esc(e.label)}</small><b>${esc(e.total)}</b><span>${esc((e.text || "").replace(/^\[[^\]]*\]\s*/, ""))}</span></div>`;
  pop.hidden = false;
  clearTimeout(popTimer);
  popTimer = setTimeout(() => { pop.hidden = true; }, 3500);
}

/* ------------------------------------------------------------------ démarrage */
async function boot() {
  layout();
  MQ_MOBILE.addEventListener("change", () => { render(); });
  await loadConfig();
  $("#player-name").textContent = Ident.player || "Se présenter";
  document.addEventListener("identity", () => { $("#player-name").textContent = Ident.player || "Se présenter"; });
  $("#btn-ident").onclick = () => askIdentity();
  if (S.detached) { $("#back").href = "/character/" + encodeURIComponent(S.id); $("#back").target = "_blank"; $("#back").title = "Ouvrir la fiche complète"; $("#back").textContent = "⤢ Fiche complète"; }

  const main = $("#main");
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-roll],[data-op],[data-act]");
    if (!t || t.closest(".modal") || t.closest("#lu")) return;
    if (t.tagName === "A") e.preventDefault();
    if (t.dataset.roll) { roll(JSON.parse(t.dataset.roll)); return; }
    if (t.dataset.op) { op(JSON.parse(t.dataset.op)); return; }
    const fn = ACT[t.dataset.act]; if (fn) fn(t);
  });
  main.addEventListener("change", onChange);
  // PC : onglets façon application bureau (clic, Ctrl+PgPréc / Ctrl+PgSuiv), onglet mémorisé
  const h = decodeURIComponent(location.hash.slice(1));
  try { S.dtab = DESK_TABS.some(([k]) => k === h) ? h : (localStorage.getItem(TAB_KEY) || "combat"); } catch (e) { S.dtab = "combat"; }
  main.addEventListener("click", (e) => { const b = e.target.closest("[data-dtab]"); if (b) setDTab(b.dataset.dtab); });
  document.addEventListener("keydown", (e) => {
    if (!e.ctrlKey || (e.key !== "PageUp" && e.key !== "PageDown") || document.body.classList.contains("mobile") || !S.sheet) return;
    e.preventDefault();
    const keys = deskTabs().map(([k]) => k), i = keys.indexOf(S.dtab);
    setDTab(keys[(i + (e.key === "PageDown" ? 1 : keys.length - 1)) % keys.length]);
  });
  const sw = $("#char-switch");
  if (sw) sw.addEventListener("change", () => { if (sw.value && sw.value !== S.id) location.href = "/character/" + encodeURIComponent(sw.value) + location.hash; });
  main.addEventListener("focusout", () => setTimeout(() => { if (S.pending) render(); }, 300));   // laisse passer le clic en cours
  $("#main").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.id === "hp-amount") ACT.hp({ dataset: { k: "damage" } }); });
  $$("#dice-bar [data-mode]").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  $("#free-roll").addEventListener("submit", (e) => { e.preventDefault(); const f = e.target.f.value.trim(); if (f) { roll({ kind: "free", formula: f }); e.target.f.value = ""; } });
  $$("#tabbar [data-tab]").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.tab)));
  $("#toggle-log").addEventListener("click", () => document.body.classList.toggle("log-open"));

  const bootTs = Date.now() / 1000;
  $("#chat").innerHTML = chatPanelHTML({ title: S.detached ? "Journal de la table" : "Chat & dés", freeRoll: true });
  const chat = mountChat($("#chat"), {
    characterId: S.id,
    onEntry: (e) => {
      if (e.type === "dice" && e.character_id === S.id && e.author === Ident.player && e.ts > bootTs) showRollPop(e);
      if (document.body.classList.contains("mobile") && S.tab !== "chat" && e.ts > bootTs) { S.unread++; const b = $("#tabbar .badge"); b.textContent = S.unread; b.hidden = false; }
    },
  });
  Table.watch = [S.id];
  Table.on("character", (m) => {
    if (m.id !== S.id || m.rev <= S.rev) return;
    S.rev = m.rev; S.char = m.character; S.sheet = m.sheet;
    render();
    if (m.by && m.by !== Ident.player) toast(`Fiche mise à jour par ${m.by}.`);
  });
  Table.on("lobby", (m) => { const i = S.others.findIndex((o) => o.id === m.summary.id); if (i >= 0) S.others[i] = m.summary; else S.others.push(m.summary); renderSwitch(); });
  Table.on("lobby_removed", (m) => { if (m.id === S.id) toast("Ce personnage a été supprimé.", "err"); });
  Table.on("resync", () => loadCharacter().catch(() => {}));

  try {
    const [cat] = await Promise.all([loadCatalog(), loadCharacter(), chat.load()]);
    S.cat = cat;
    render();
  } catch (e) {
    main.innerHTML = `<div class="card"><p class="bad">${esc(e.message)}</p><a class="btn" href="/">← Retour au lobby</a></div>`;
    return;
  }
  api("/api/characters").then((r) => { S.others = r.characters; renderSwitch(); }).catch(() => {});
  Table.connect();
  if (!Ident.player) askIdentity();
}
boot();

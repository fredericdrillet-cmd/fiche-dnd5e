/* Fiche D&D 5e — table multijoueur : outils communs (lobby + fiche).
 * - API REST (en-têtes X-Table-Code / X-Player) ;
 * - identité du joueur et code de table (localStorage) ;
 * - WebSocket avec reconnexion automatique (Render met le serveur en veille après 15 min) ;
 * - rendu du chat commun et des jets de dés ;
 * - détection PC / mobile (mise en page distincte, pas une simple réduction).
 */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sgn = (n) => (Number(n) >= 0 ? "+" : "") + Number(n);
const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const attr = (o) => esc(JSON.stringify(o));
const raceImg = (race, sub = "") => `/api/race-image?race=${encodeURIComponent(race || "")}&sous_race=${encodeURIComponent(sub || "")}`.replace(/'/g, "%27");

/* ------------------------------------------------------------------ identité & code de table */
const ID_KEY = "dnd5e.table.identite.v1";
const Ident = {
  data: (() => { try { return JSON.parse(localStorage.getItem(ID_KEY)) || {}; } catch { return {}; } })(),
  get player() { return this.data.player || ""; },
  get code() { return this.data.code || ""; },
  save(patch) { Object.assign(this.data, patch); localStorage.setItem(ID_KEY, JSON.stringify(this.data)); },
};
let CONFIG = { table: "Table D&D 5e", write_protected: false, storage: "" };

async function loadConfig() {
  try { CONFIG = await (await fetch("/api/config")).json(); } catch { /* serveur en réveil : valeurs par défaut */ }
  return CONFIG;
}

/* ------------------------------------------------------------------ API */
class ApiError extends Error { constructor(msg, status, data) { super(msg); this.status = status; this.data = data; } }

async function api(path, { method = "GET", body, raw = false } = {}) {
  const headers = { "X-Table-Code": Ident.code, "X-Player": unescape(encodeURIComponent(Ident.player)) };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let resp;
  try {
    resp = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch (e) {
    throw new ApiError("Serveur injoignable (réveil en cours ? réessayez dans quelques secondes).", 0);
  }
  if (raw) return resp;
  let data = null;
  try { data = await resp.json(); } catch { data = null; }
  if (!resp.ok) {
    if (resp.status === 401) { askIdentity(true); }
    throw new ApiError((data && data.error) || `Erreur ${resp.status}`, resp.status, data);
  }
  return data;
}

/* ------------------------------------------------------------------ interface : toasts, fenêtres */
function toast(msg, kind = "") {
  if (!msg) return;
  let box = $("#toasts");
  if (!box) { box = document.createElement("div"); box.id = "toasts"; box.className = "toasts"; document.body.append(box); }
  const t = document.createElement("div");
  t.className = "toast " + kind;
  t.textContent = msg;
  box.append(t);
  setTimeout(() => t.classList.add("out"), kind === "err" ? 5000 : 3200);
  setTimeout(() => t.remove(), kind === "err" ? 5600 : 3800);
}

function modal(title, html, { wide = false, onClose = null } = {}) {
  closeModal();
  const m = document.createElement("div");
  m.className = "modal-back";
  m.innerHTML = `<section class="modal ${wide ? "wide" : ""}" role="dialog" aria-modal="true">
      <header><h2>${title}</h2><button class="icon-btn" data-close aria-label="Fermer">✕</button></header>
      <div class="modal-body">${html}</div></section>`;
  m.addEventListener("click", (e) => { if (e.target === m || e.target.closest("[data-close]")) closeModal(); });
  m._onClose = onClose;
  document.body.append(m);
  const f = m.querySelector("input:not([type=checkbox]),select,textarea");
  if (f && !isMobile()) f.focus();
  return m.querySelector(".modal-body");
}
function closeModal() {
  const m = $(".modal-back");
  if (m) { if (m._onClose) m._onClose(); m.remove(); }
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

/* Sélecteur avec recherche (sorts, objets, armes…). items : [{value, label, sub}] */
function picker(title, items, onPick, { placeholder = "Rechercher…", free = false } = {}) {
  const body = modal(title, `<input class="search" type="search" placeholder="${esc(placeholder)}">
      <div class="pick-list"></div>`, { wide: true });
  const list = body.querySelector(".pick-list");
  const draw = (q) => {
    const n = norm(q);
    const rows = items.filter((it) => !n || norm(it.label + " " + (it.sub || "")).includes(n)).slice(0, 300);
    list.innerHTML = rows.map((it, i) => `<button class="pick" data-i="${items.indexOf(it)}">
        <strong>${esc(it.label)}</strong>${it.sub ? `<small>${esc(it.sub)}</small>` : ""}</button>`).join("")
      || `<p class="muted">Aucun résultat.</p>`;
  };
  const search = body.querySelector(".search");
  search.addEventListener("input", (e) => draw(e.target.value));
  search.addEventListener("keydown", (e) => {                 // Entrée : premier résultat, ou saisie libre
    if (e.key !== "Enter") return;
    e.preventDefault();
    const first = list.querySelector(".pick");
    if (first) first.click();
    else if (free && search.value.trim()) { closeModal(); onPick({ value: search.value.trim(), label: search.value.trim() }); }
  });
  list.addEventListener("click", (e) => {
    const b = e.target.closest(".pick");
    if (b) { closeModal(); onPick(items[+b.dataset.i]); }
  });
  draw("");
}

/* Nom du joueur + code de table (demandés une fois, gardés dans ce navigateur). */
function askIdentity(codeWrong = false) {
  return new Promise((resolve) => {
    if ($(".modal-back .ident")) return resolve(false);
    const body = modal("Rejoindre la table", `<form class="ident form">
        <label>Votre nom de joueur<input name="player" maxlength="40" required value="${esc(Ident.player)}" autocomplete="nickname"></label>
        ${CONFIG.write_protected ? `<label>Code de la table${codeWrong ? ' <em class="bad">(incorrect)</em>' : ""}
          <input name="code" type="password" value="${esc(Ident.code)}" autocomplete="current-password"></label>
          <p class="muted">Le code est donné par le MJ. Sans code, vous pouvez consulter les fiches et lire le chat.</p>` : ""}
        <div class="row-end"><button class="btn primary" type="submit">Valider</button></div></form>`);
    body.querySelector("form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      const patch = { player: String(f.get("player") || "").trim().slice(0, 40) };
      if (CONFIG.write_protected) patch.code = String(f.get("code") || "");
      Ident.save(patch);
      if (CONFIG.write_protected && patch.code) {
        try { await api("/api/auth", { method: "POST", body: { code: patch.code } }); }
        catch { toast("Code de table incorrect.", "err"); return; }
      }
      closeModal();
      if (window.Table) Table.hello();
      document.dispatchEvent(new CustomEvent("identity"));
      resolve(true);
    });
  });
}

/* ------------------------------------------------------------------ PC / mobile */
const MQ_MOBILE = window.matchMedia("(max-width: 820px), (pointer: coarse) and (max-width: 1100px) and (orientation: portrait)");
function isMobile() { return MQ_MOBILE.matches; }

/* ------------------------------------------------------------------ WebSocket avec reconnexion */
const Table = {
  ws: null, open: false, authorized: false, retry: 0, timer: null, ping: null, watch: [], lastTs: 0,
  handlers: {}, queue: [],
  on(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); },
  emit(type, msg) { (this.handlers[type] || []).forEach((fn) => fn(msg)); },
  connect() {
    clearTimeout(this.timer);
    const url = (location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws";
    let ws;
    try { ws = new WebSocket(url); } catch { return this.schedule(); }
    this.ws = ws;
    this.status("connexion");
    ws.onopen = () => {
      this.open = true; this.retry = 0;
      this.hello();
      clearInterval(this.ping);
      this.ping = setInterval(() => this.send({ type: "ping" }), 25000);   // garde la connexion ouverte (proxy)
      this.status("en ligne");
      this.emit("open");
      this.catchUp();
    };
    ws.onmessage = (ev) => {
      let msg; try { msg = JSON.parse(ev.data); } catch { return; }
      if (msg.type === "welcome") { this.authorized = msg.authorized; this.status(msg.authorized ? "en ligne" : "lecture seule"); }
      if (msg.type === "chat" && msg.entry) this.lastTs = Math.max(this.lastTs, msg.entry.ts || 0);
      this.emit(msg.type, msg);
    };
    ws.onclose = () => {
      this.open = false; clearInterval(this.ping);
      if (this.ws === ws) { this.status("hors ligne"); this.schedule(); }
    };
    ws.onerror = () => { try { ws.close(); } catch { /* déjà fermé */ } };
  },
  schedule() {
    clearTimeout(this.timer);
    // 1 s, 2 s, 4 s… 30 s max, avec un peu de hasard (plusieurs onglets ne se reconnectent pas ensemble)
    const delay = Math.min(30000, 1000 * 2 ** this.retry) * (0.7 + Math.random() * 0.6);
    this.retry = Math.min(this.retry + 1, 5);
    this.timer = setTimeout(() => this.connect(), delay);
  },
  hello() { this.send({ type: "hello", code: Ident.code, player: Ident.player, watch: this.watch }); },
  setWatch(ids) { this.watch = ids; this.send({ type: "watch", ids }); },
  send(msg) {
    if (this.ws && this.open) { this.ws.send(JSON.stringify(msg)); return true; }
    return false;
  },
  async catchUp() {                              // messages manqués pendant la coupure
    if (!this.lastTs) return;
    try {
      const r = await api("/api/chat?after=" + this.lastTs);
      r.entries.forEach((entry) => { this.lastTs = Math.max(this.lastTs, entry.ts || 0); this.emit("chat", { entry, catchup: true }); });
    } catch { /* réessayé à la prochaine connexion */ }
    this.emit("resync");
  },
  status(text) { $$(".net-status").forEach((el) => { el.textContent = text; el.dataset.state = text; }); },
};
window.Table = Table;
document.addEventListener("visibilitychange", () => {   // retour sur l'onglet / réveil du téléphone
  if (!document.hidden && !Table.open) { Table.retry = 0; Table.connect(); }
});
window.addEventListener("online", () => { if (!Table.open) { Table.retry = 0; Table.connect(); } });

/* ------------------------------------------------------------------ chat commun */
function fmtTime(ts) {
  const d = new Date((ts || 0) * 1000);
  return d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}
function chatEntryHTML(e) {
  const time = `<time>${fmtTime(e.ts)}</time>`;
  if (e.type === "dice") {
    const dice = (e.dice || []).map((d) => `<span class="die${d.kept === false ? " dropped" : ""}${d.faces === 20 && d.value === 20 && d.kept !== false ? " nat20" : ""}${d.faces === 20 && d.value === 1 && d.kept !== false ? " nat1" : ""}">${d.value}</span>`).join("");
    const cls = e.crit ? " crit" : e.fumble ? " fumble" : "";
    const detail = e.text ? e.text.replace(/^\[[^\]]*\]\s*/, "") : "";
    return `<article class="msg dice${cls}" data-ts="${e.ts}">
      <header><strong class="who">${esc(e.character_name || e.author)}</strong>${e.author && e.author !== e.character_name ? `<span class="muted"> · ${esc(e.author)}</span>` : ""}${time}</header>
      <div class="roll"><span class="label">${esc(e.label)}</span>${e.formula ? `<code>${esc(e.formula)}</code>` : ""}
        <span class="total">${esc(e.total)}</span></div>
      <div class="dice-row">${dice}${e.mode ? `<em>${esc(e.mode)}</em>` : ""}${e.crit ? '<b class="tag ok">Critique !</b>' : ""}${e.fumble ? '<b class="tag bad">Échec critique</b>' : ""}</div>
      <p class="detail">${esc(detail)}</p>
      ${(e.notes || []).length ? `<ul class="notes">${e.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
    </article>`;
  }
  if (e.type === "system") return `<article class="msg system" data-ts="${e.ts}">${esc(e.text)}${time}</article>`;
  return `<article class="msg text" data-ts="${e.ts}"><header><strong class="who">${esc(e.author)}</strong>${time}</header><p>${esc(e.text)}</p></article>`;
}

/* Panneau de chat réutilisable : root contient .chat-log, form.chat-form, etc. */
function mountChat(root, { characterId = null, onEntry = null } = {}) {
  const log = root.querySelector(".chat-log");
  const seen = new Set();
  const atBottom = () => log.scrollHeight - log.scrollTop - log.clientHeight < 60;
  const add = (entry, { scroll = true } = {}) => {
    const key = entry.id || entry.ts + entry.text;
    if (seen.has(key)) return;
    seen.add(key);
    const stick = atBottom();
    log.insertAdjacentHTML("beforeend", chatEntryHTML(entry));
    while (log.children.length > 400) log.firstElementChild.remove();
    if (scroll && stick) log.scrollTop = log.scrollHeight;
    if (onEntry) onEntry(entry);
  };
  const older = root.querySelector("[data-older]");
  if (older) older.addEventListener("click", async () => {
    const first = log.querySelector(".msg");
    if (!first) return;
    const h = log.scrollHeight;
    try {
      const r = await api("/api/chat?before=" + first.dataset.ts + "&limit=50");
      if (!r.entries.length) { older.disabled = true; older.textContent = "Début du journal"; return; }
      r.entries.reverse().forEach((e) => { const k = e.id || e.ts + e.text; if (!seen.has(k)) { seen.add(k); log.insertAdjacentHTML("afterbegin", chatEntryHTML(e)); } });
      log.scrollTop = log.scrollHeight - h;
    } catch (e) { toast(e.message, "err"); }
  });
  const form = root.querySelector(".chat-form");
  if (form) form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const input = form.querySelector("input[name=text]");
    let text = input.value.trim();
    if (!text) return;
    if (!Ident.player) { await askIdentity(); }
    const rollCmd = text.match(/^\/(?:r|roll|jet)\s+(.+)$/i);
    if (rollCmd) {                                         // « /r 2d6+3 » : jet libre calculé par le serveur
      if (!characterId) { toast("Ouvrez une fiche pour lancer les dés.", "err"); return; }
      sendRoll(characterId, { kind: "free", formula: rollCmd[1] });
      input.value = "";
      return;
    }
    if (!Table.send({ type: "chat", text })) {
      try { await api("/api/chat", { method: "POST", body: { text } }); } catch (e) { toast(e.message, "err"); return; }
    }
    input.value = "";
  });
  Table.on("chat", (m) => add(m.entry));
  return {
    async load() {
      try {
        const r = await api("/api/chat");
        r.entries.forEach((e) => { Table.lastTs = Math.max(Table.lastTs, e.ts || 0); add(e, { scroll: false }); });
        log.scrollTop = log.scrollHeight;
      } catch (e) { log.innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
    },
  };
}

function chatPanelHTML({ title = "Chat & dés", freeRoll = false } = {}) {
  return `<div class="chat-panel">
    <header class="chat-head"><h2>${title}</h2><span class="net-status" data-state="connexion">connexion</span></header>
    <div class="chat-log" aria-live="polite"><button class="link older" data-older>Messages précédents</button></div>
    <form class="chat-form" autocomplete="off">
      <input name="text" maxlength="1000" placeholder="${freeRoll ? "Message… ou /r 2d6+3" : "Message à la table…"}" enterkeyhint="send">
      <button class="btn primary" type="submit" aria-label="Envoyer">➤</button>
    </form></div>`;
}

/* ------------------------------------------------------------------ jets (WebSocket, sinon HTTP) */
async function sendRoll(characterId, roll) {
  if (!Ident.player) await askIdentity();
  if (CONFIG.write_protected && !Ident.code) { await askIdentity(); }
  if (Table.open && Table.authorized && Table.send({ type: "roll", character_id: characterId, roll })) return;
  try { await api(`/api/characters/${characterId}/roll`, { method: "POST", body: roll }); }
  catch (e) { toast(e.message, "err"); }
}
Table.on("error", (m) => toast(m.message, "err"));

async function loadCatalog() {
  if (window._catalog) return window._catalog;
  window._catalog = await api("/api/catalog");
  return window._catalog;
}

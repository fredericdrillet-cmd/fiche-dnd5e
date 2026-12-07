/* Lobby : liste des personnages (Firestore via le serveur), création, import, chat commun. */
"use strict";

const L = { chars: new Map(), filter: "", unread: 0, tab: "list" };

function charCard(c) {
  const when = c.updated_at ? new Date(c.updated_at * 1000).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "";
  const img = raceImg(c.race);
  return `<article class="char-card" data-id="${esc(c.id)}">
    <div class="medal" style="background-image:url('${img}')"><span>${esc((c.nom || "?").slice(0, 1))}</span></div>
    <div class="char-info">
      <h3>${esc(c.nom)}</h3>
      <p>${esc(c.race)} — ${esc(c.classes)}</p>
      <p class="muted">Niveau ${c.niveau} · ${esc(c.edition)}${c.joueur ? " · joué par " + esc(c.joueur) : ""}</p>
      ${when ? `<p class="muted small">Modifié ${esc(when)}${c.updated_by ? " par " + esc(c.updated_by) : ""}</p>` : ""}
    </div>
    <div class="char-actions">
      <a class="btn primary" href="/character/${encodeURIComponent(c.id)}">Ouvrir</a>
      <button class="btn desktop-only" data-detach="${esc(c.id)}" title="Ouvrir dans une fenêtre indépendante">⧉ Détacher</button>
    </div>
  </article>`;
}

function drawList() {
  const n = norm(L.filter);
  const rows = [...L.chars.values()]
    .filter((c) => !n || norm([c.nom, c.joueur, c.race, c.classes].join(" ")).includes(n))
    .sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
  $("#char-grid").innerHTML = rows.map(charCard).join("")
    || `<div class="empty"><p>Aucun personnage pour l'instant.</p><button class="btn primary" id="btn-new-2">＋ Créer le premier personnage</button></div>`;
  const b2 = $("#btn-new-2"); if (b2) b2.onclick = newCharacter;
}

async function loadList() {
  try {
    const r = await api("/api/characters");
    L.chars = new Map(r.characters.map((c) => [c.id, c]));
    drawList();
  } catch (e) {
    $("#char-grid").innerHTML = `<p class="bad">${esc(e.message)}</p><button class="btn" onclick="loadList()">Réessayer</button>`;
  }
}

function detach(id) {
  window.open(`/character/${encodeURIComponent(id)}?detached=true`, "fiche-" + id + "-" + Date.now(),
    "popup=yes,width=980,height=1000");
}

async function ensureWriter() {
  if (!Ident.player || (CONFIG.write_protected && !Ident.code)) await askIdentity();
  return !!Ident.player;
}

/* ------------------------------------------------------------------ création (logique Python : core/) */
async function newCharacter() {
  if (!(await ensureWriter())) return;
  let cat;
  try { cat = await loadCatalog(); } catch (e) { toast(e.message, "err"); return; }
  const ed = (n, kind, mode) => String((cat.editions[kind] || {})[n] || 2014) === mode;
  const body = modal("Créer un nouveau personnage", `<form class="form grid2" id="new-form">
      <label>Nom du personnage<input name="nom" required maxlength="80" placeholder="Aragorn"></label>
      <label>Joueur<input name="joueur" maxlength="40" value="${esc(Ident.player)}"></label>
      <label>Édition des règles<select name="edition"><option value="2014">D&D 5e 2014</option><option value="2024">D&D 5e 2024</option></select></label>
      <label>Alignement<select name="alignement">${cat.alignements.map((a) => `<option${a === "Neutre" ? " selected" : ""}>${esc(a)}</option>`).join("")}</select></label>
      <label>Classe<select name="classe">${cat.classes.map((c) => `<option${c === "Guerrier" ? " selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
      <label>Espèce / race<select name="race"></select></label>
      <label>Historique<select name="historique"></select></label>
      <label>Caractéristiques<select name="methode">
        <option value="achat">Achat de points (27 points)</option>
        <option value="des">Tirage 4d6 (calculé par le serveur)</option>
        <option value="manuel">Saisie manuelle</option></select></label>
      <label class="check span2"><input type="checkbox" name="equipement" checked> Équipement de départ de la classe et de l'historique</label>
      <p class="muted span2">Les choix restants (sous-race, compétences, sorts, bonus…) se font ensuite sur la fiche, rubrique « Construction ».</p>
      <div class="row-end span2"><button class="btn" type="button" data-close>Annuler</button><button class="btn primary" type="submit">Créer</button></div>
    </form>`, { wide: true });
  const form = body.querySelector("form");
  const fill = () => {
    const mode = form.edition.value;
    form.race.innerHTML = cat.races.filter((r) => ed(r, "races", mode)).map((r) => `<option${r === "Humain" ? " selected" : ""}>${esc(r)}</option>`).join("");
    form.historique.innerHTML = cat.historiques.filter((h) => ed(h, "historiques", mode)).map((h) => `<option>${esc(h)}</option>`).join("");
  };
  form.edition.addEventListener("change", fill);
  fill();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(form);
    const params = Object.fromEntries(f.entries());
    params.equipement = !!f.get("equipement");
    const btn = form.querySelector("[type=submit]");
    btn.disabled = true; btn.textContent = "Création…";
    try {
      const r = await api("/api/characters", { method: "POST", body: params });
      closeModal();
      location.href = "/character/" + encodeURIComponent(r.id);
    } catch (err) { toast(err.message, "err"); btn.disabled = false; btn.textContent = "Créer"; }
  });
}

async function importFile(file) {
  if (!(await ensureWriter())) return;
  try {
    const data = JSON.parse(await file.text());
    const r = await api("/api/characters/import", { method: "POST", body: { character: data } });
    toast("Personnage importé.");
    location.href = "/character/" + encodeURIComponent(r.id);
  } catch (e) { toast(e.message || "Fichier invalide.", "err"); }
}

/* ------------------------------------------------------------------ mobile : onglets */
function setTab(t) {
  L.tab = t;
  $$("[data-ltab]").forEach((b) => b.classList.toggle("active", b.dataset.ltab === t));
  document.body.dataset.ltab = t;
  if (t === "chat") { L.unread = 0; const b = $(".lobby-tabs .badge"); b.hidden = true; const log = $(".chat-log"); log.scrollTop = log.scrollHeight; }
}

function applyDevice() { document.body.classList.toggle("mobile", isMobile()); document.body.classList.toggle("desktop", !isMobile()); }

async function boot() {
  applyDevice();
  MQ_MOBILE.addEventListener("change", applyDevice);
  await loadConfig();
  $("#table-name").textContent = CONFIG.table;
  document.title = CONFIG.table + " — Lobby";
  const showName = () => { $("#player-name").textContent = Ident.player || "Se présenter"; };
  showName();
  document.addEventListener("identity", showName);
  $("#btn-ident").onclick = () => askIdentity();
  $("#btn-new").onclick = newCharacter;
  $("#btn-import").onclick = () => $("#file-import").click();
  $("#file-import").onchange = (e) => { if (e.target.files[0]) importFile(e.target.files[0]); e.target.value = ""; };
  $("#filter").oninput = (e) => { L.filter = e.target.value; drawList(); };
  $("#char-grid").addEventListener("click", (e) => { const b = e.target.closest("[data-detach]"); if (b) detach(b.dataset.detach); });
  $$("[data-ltab]").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.ltab)));
  setTab("list");

  $("#lobby-chat").innerHTML = chatPanelHTML({ title: "Chat & journal de dés" });
  const chat = mountChat($("#lobby-chat"), {
    onEntry: () => { if (isMobile() && L.tab !== "chat") { L.unread++; const b = $(".lobby-tabs .badge"); b.textContent = L.unread; b.hidden = false; } },
  });
  Table.on("lobby", (m) => { L.chars.set(m.summary.id, m.summary); drawList(); });
  Table.on("lobby_removed", (m) => { L.chars.delete(m.id); drawList(); });
  Table.on("presence", (m) => { $("#presence").textContent = `${m.count} en ligne`; $("#presence").title = (m.players || []).join(", "); });
  Table.on("resync", loadList);
  await Promise.all([loadList(), chat.load()]);
  L.unread = 0; $(".lobby-tabs .badge").hidden = true;
  Table.connect();
  if (!Ident.player) askIdentity();
}
boot();

# Fiche D&D 5e — application web multijoueur (v55)

Table de jeu en ligne au-dessus du moteur de règles `core/` de l'application bureau : lobby des
personnages, fiches interactives (intégrées ou détachées), chat commun et journal de dés en temps réel.

- **Serveur** : FastAPI + uvicorn (pages, API REST, WebSockets) — hébergement gratuit sur **Render**.
- **Données** : **Firebase Firestore** (projet `dnd-table-5e`, plan gratuit Spark) — rien n'est écrit sur
  le disque de Render.
- **Règles** : 100 % Python (`core/`) — formules, `level up`, jets de dés : le navigateur n'en calcule aucun.

## Architecture des fichiers

```
web/
  main.py              FastAPI : pages, API REST, WebSocket /ws
  config.py            variables d'environnement (clé Firebase, code de table…)
  firebase_service.py  Firestore (firebase-admin) + stockage mémoire pour les tests
  state.py             cache des fiches et du chat, verrous, révisions (pas d'écrasement)
  realtime.py          hub WebSocket : chat, jets, synchronisation des fenêtres
  dnd_engine.py        façade du moteur core/ (opérations = gestionnaires de l'interface bureau)
  rolls.py             jets calculés par le moteur -> entrées du chat
  levelup.py           assistant de montée de niveau (core/levelup.py)
  templates/index.html      lobby
  templates/character.html  fiche (PC / mobile / fenêtre détachée)
  static/css/app.css        trois mises en page : desktop, mobile, détachée
  static/js/common.js       API, identité, WebSocket à reconnexion automatique, chat
  static/js/lobby.js        liste, création, import
  static/js/sheet.js        fiche interactive, assistant de niveau
requirements.txt       dépendances web
render.yaml            déploiement Render (Blueprint)
.env.example           modèle de configuration locale
tests/test_v55_web.py  tests de l'API (stockage mémoire, sans réseau)
```

### Données Firestore

| Collection | Document | Contenu |
|---|---|---|
| `characters` | un par personnage | le JSON de sauvegarde de l'application (`Character.to_dict()`, mêmes champs) + `_meta` : `rev`, `table_id`, `updated_at`, `updated_by`, résumé |
| `chat_logs` | un par message | `type` (`message` / `dice` / `system`), `author`, `character_id`, `character_name`, `label`, `formula`, `dice`, `modifiers`, `total`, `text`, `notes`, `ts`, `created_at` |

Firestore refuse les tableaux directement imbriqués dans un tableau : ils sont stockés sous la forme
`{"_liste": [...]}` et restaurés à la lecture (l'export JSON reste identique au format bureau).

### Pas d'écrasement entre joueurs ou fenêtres

- Le navigateur n'envoie jamais la fiche entière : il envoie des **opérations** (`{"op": "damage", "amount": 3}`),
  appliquées par le serveur, sous verrou, à la **version la plus récente** de la fiche.
- Chaque écriture Firestore est une **transaction** qui vérifie la révision `_meta.rev` : si une autre instance
  a écrit entre-temps, la version fraîche est relue et les opérations réappliquées.
- Le remplacement complet (import JSON sur une fiche existante) exige la révision de départ : sinon 409.

### Quotas gratuits (Spark : 50 000 lectures et 20 000 écritures par jour)

- Aucune écoute Firestore (`on_snapshot`) et aucune lecture périodique : la synchronisation passe par les
  WebSockets du serveur.
- Lectures : au premier accès après un démarrage / réveil (liste des fiches + 150 derniers messages), puis
  1 par modification de fiche (transaction). Tout le reste est servi par le cache mémoire.
- Écritures : 1 par message ou jet, 1 par modification de fiche ; une opération sans effet n'écrit rien.

## 1. Tester en local

Prérequis : Python 3.12 (3.11+), Git.

```bash
git clone https://github.com/fredericdrillet-cmd/fiche-dnd5e.git
cd fiche-dnd5e
python -m venv .venv
# Windows : .venv\Scripts\activate      macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
```

### a) Essai immédiat, sans Firebase (rien n'est gardé à l'arrêt)

```bash
# macOS / Linux
STORAGE_BACKEND=memory TABLE_CODE=test uvicorn web.main:app --reload
# Windows PowerShell
$env:STORAGE_BACKEND="memory"; $env:TABLE_CODE="test"; uvicorn web.main:app --reload
```

### b) Avec Firestore `dnd-table-5e`

1. Console Firebase → projet **dnd-table-5e** → ⚙ *Paramètres du projet* → onglet **Comptes de service** →
   **Générer une nouvelle clé privée** → un fichier JSON est téléchargé.
2. Copiez-le à la racine du projet sous le nom **`firebase-key.json`** (déjà ignoré par Git : il ne sera jamais
   commité — vérifiez avec `git status`, il ne doit pas apparaître).
3. Copiez `.env.example` en `.env` et choisissez un `TABLE_CODE`.
4. Lancez :

```bash
uvicorn web.main:app --reload
```

5. Ouvrez <http://127.0.0.1:8000>, donnez votre nom de joueur et le code de table, créez un personnage.
   Dans la console Firebase → *Firestore Database*, les collections `characters` et `chat_logs` apparaissent.

Pour tester le multijoueur : ouvrez la même fiche dans deux navigateurs (ou un onglet privé), utilisez
« Détacher la fiche », et depuis un téléphone sur le même Wi-Fi :
`uvicorn web.main:app --host 0.0.0.0` puis `http://<IP-du-PC>:8000`.

Tests automatiques (sans réseau) : `python -m unittest tests.test_v55_web`.

## 2. Déployer sur Render

1. Poussez le dépôt sur GitHub (la clé n'y est pas : `firebase-key.json` et `.env` sont ignorés).
2. <https://dashboard.render.com> → **New** → **Blueprint** → choisissez le dépôt `fiche-dnd5e`.
   Render lit `render.yaml` (service web Python gratuit, `uvicorn web.main:app`, sonde `/healthz`).
   *(Sans Blueprint : New → Web Service → Build `pip install -r requirements.txt`, Start
   `uvicorn web.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`.)*
3. Render demande les deux variables secrètes déclarées `sync: false` :
   - **`FIREBASE_CREDENTIALS_JSON`** : ouvrez `firebase-key.json` dans un éditeur de texte, copiez
     **tout** son contenu (de `{` à `}`) et collez-le comme valeur. Le JSON sur plusieurs lignes est accepté ;
     si le champ pose problème, collez plutôt la version base64 :
     `base64 -w0 firebase-key.json` (Linux), `base64 -i firebase-key.json` (macOS),
     `[Convert]::ToBase64String([IO.File]::ReadAllBytes("firebase-key.json"))` (PowerShell).
   - **`TABLE_CODE`** : le code à donner à vos joueurs.
   (Modifiables ensuite dans *Environment* ; Render redéploie à chaque changement.)
4. Le déploiement terminé, ouvrez l'URL `https://<service>.onrender.com`. Les journaux doivent afficher
   `Firestore connecté (projet dnd-table-5e)`.

Bon à savoir sur l'offre gratuite de Render :
- Le service s'endort après 15 min sans requête ; le premier accès le réveille (≈ 30 s à 1 min). Les pages
  affichent « hors ligne » puis se reconnectent seules et récupèrent les messages manqués.
- Gardez **une seule instance** (le canal temps réel est en mémoire du serveur).

## Sécurité

- Lecture (lobby, fiches, chat) : ouverte à qui a l'URL. Écriture (création, modification, jets, chat) :
  exige le `TABLE_CODE` (en-tête `X-Table-Code`, vérifié côté serveur ; le code est gardé dans le navigateur).
- La clé de service n'est lue que côté serveur. Si elle a fuité : console Google Cloud → IAM → Comptes de
  service → supprimez la clé et générez-en une autre.
- Les règles de sécurité Firestore peuvent rester fermées (`allow read, write: if false;`) : le SDK Admin
  du serveur n'en dépend pas, et aucun navigateur n'accède directement à Firestore.

## Mises en page

- **PC** : même organisation que l'application bureau — en-tête du personnage (PV, CA, initiative, niveau
  supérieur, repos, menu Fichier), puis les **mêmes onglets, dans le même ordre** : ⚔ Classes, ✦ Caractéristiques
  et Compétences, ☗ Race / Historique / Langues, ✎ Histoire (RP), 🎲 En partie, ✧ Magie, 🐾 Forme sauvage (druide
  seulement), 🐴 Ménagerie, ▲ Progression / Dons, 🎒 Inventaire. Les pastilles ①②③ des onglets comptent les choix
  à faire (mêmes règles que le bureau) ; l'onglet ouvert est mémorisé (et dans l'URL : `/character/<id>#magie`),
  Ctrl+PgPréc / Ctrl+PgSuiv passe d'un onglet à l'autre. Chat et journal de dés en permanence à droite.
- **Fenêtre détachée** (`?detached=true`) : mêmes onglets, sans le chat (journal en tiroir).
- **Mobile** : vues Fiche / Dés-Actions / Magie / Sac / Chat / Plus, gros boutons tactiles, pas de détachement.

## Ce que couvre la fiche web

Résumé (PV, CA, initiative, inspiration, repos), caractéristiques / sauvegardes / compétences (jets en un
clic, avantage / désavantage, maîtrises modifiables), combat (dégâts / soins / PV temporaires, jets contre la
mort, dés de vie, armes : attaque, dégâts, critique), tour de combat (économie d'action, tuiles de capacités
et d'attaques du moteur), forme sauvage, magie (emplacements, pacte, préparation, lancer, attaque et dégâts de
sort), inventaire (objets, paquetages, objets magiques, harmonisation, armure et armes équipées, pièces),
construction (race, sous-race, historique, caractéristiques par achat / 4d6 / saisie, bonus libres,
améliorations et dons, styles de combat, options de classe, pacte et manifestations, langues), notes,
assistant de **niveau supérieur**, export / import JSON compatible avec l'application bureau.

Pas encore portés depuis l'application bureau : ménagerie (familiers, montures, invocations), portrait,
boutique d'équipement de départ, objets magiques sur mesure, thèmes visuels.

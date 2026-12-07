"""
Application web multijoueur — FastAPI + WebSockets + Firestore.

    uvicorn web.main:app --reload                 # développement (http://127.0.0.1:8000)

Pages :
  GET  /                                  lobby : liste des personnages, création, chat
  GET  /character/{id}[?detached=true]    fiche (intégrée ou fenêtre détachée)
API (les routes d'écriture exigent l'en-tête X-Table-Code quand TABLE_CODE est défini) :
  GET  /api/config                        nom de la table, écriture protégée ou non
  POST /api/auth                          {code} -> vérifie le code de table
  GET  /api/catalog                       listes de choix (classes, espèces, sorts, objets…)
  GET  /api/characters                    résumés des personnages
  POST /api/characters                    création {nom, joueur, edition, race, sous_race, classe, historique, methode}
  POST /api/characters/import             {character} -> nouveau personnage depuis une sauvegarde JSON
  GET  /api/characters/{id}               {id, rev, character, sheet}
  PUT  /api/characters/{id}               {rev, character} remplacement complet (409 si la fiche a changé)
  DELETE /api/characters/{id}
  POST /api/characters/{id}/ops           {ops: [...]} -> modifications (mêmes opérations que l'appli bureau)
  POST /api/characters/{id}/roll          {kind, ...} -> jet calculé par le moteur, publié dans le chat
  POST /api/characters/{id}/levelup       {classe, ops, confirm} -> assistant de montée de niveau
  GET  /api/characters/{id}/export.json   sauvegarde compatible avec l'application bureau
  POST /api/spell                         {nom, character_id?} -> détail d'un sort
  GET  /api/chat?after=ts | ?before=ts    messages du chat commun
  POST /api/chat                          {text} (repli quand le WebSocket est coupé)
  GET  /api/race-image?race=&sous_race=
  GET  /healthz
WebSocket : /ws (voir web/realtime.py)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import urllib.parse
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware

from . import dnd_engine as E
from . import levelup as LU
from . import rolls as RL
from .config import Settings, load_settings
from .firebase_service import Backend, NotFoundError, open_backend
from .realtime import Client, Hub
from .state import CharacterStore, ChatStore, RevisionMismatch, summary_of

log = logging.getLogger("web")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "templates"
STATIC = HERE / "static"
MAX_OPS = 200
MAX_TEXT = 1000
MAX_BODY = 4 * 1024 * 1024


class AppState:
    settings: Settings
    backend: Backend
    characters: CharacterStore
    chat: ChatStore
    hub: Hub
    sheets: dict[tuple[str, int], dict]


S = AppState()


def setup(settings: Settings | None = None, backend: Backend | None = None) -> None:
    S.settings = settings or load_settings()
    S.backend = backend or open_backend(S.settings)
    S.characters = CharacterStore(S.backend, S.settings.table_id)
    S.chat = ChatStore(S.backend, S.settings.table_id, S.settings.chat_history)
    S.hub = Hub()
    S.sheets = {}
    for w in S.settings.warnings:
        log.warning(w)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not getattr(S, "settings", None):
        setup()
    await run_in_threadpool(E.get_db)                     # base de règles chargée une fois (≈ 1 s)
    await run_in_threadpool(E.catalog)
    yield


app = FastAPI(title="Fiche D&D 5e — table multijoueur", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


# ------------------------------------------------------------------------------------------- utilitaires
def _player(request: Request) -> str:
    raw = request.headers.get("X-Player", "")
    try:
        raw = bytes(raw, "latin-1").decode("utf-8")       # en-têtes HTTP : UTF-8 transmis tel quel
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return clean_name(raw)


def clean_name(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:40]


def code_ok(code: str | None) -> bool:
    expected = S.settings.table_code
    if not expected:
        return True
    return hmac.compare_digest(str(code or "").encode("utf-8"), expected.encode("utf-8"))


def require_code(request: Request) -> None:
    if not code_ok(request.headers.get("X-Table-Code")):
        raise HTTPException(401, "Code de table requis ou incorrect.")


async def body(request: Request) -> dict:
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "Requête trop volumineuse (4 Mo maximum).")
    try:
        data = json.loads(raw or b"{}")
    except json.JSONDecodeError:
        raise HTTPException(400, "Requête JSON attendue.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Requête JSON attendue.")
    return data


def _html(name: str) -> FileResponse:
    return FileResponse(TEMPLATES / name, media_type="text/html", headers={"Cache-Control": "no-cache"})


async def _get(cid: str) -> tuple[dict, dict]:
    try:
        return await S.characters.get(cid)
    except NotFoundError:
        raise HTTPException(404, "Personnage introuvable.")


async def sheet_for(cid: str, data: dict, meta: dict) -> dict:
    """Fiche calculée par le moteur ; mise en cache par révision (plusieurs fenêtres ouvertes = un seul calcul)."""
    key = (cid, int(meta.get("rev", 0)))
    if key not in S.sheets:
        res = await run_in_threadpool(E.apply, data, [])
        if len(S.sheets) > 64:
            S.sheets.clear()
        S.sheets[key] = res["sheet"]
    return S.sheets[key]


async def publish_character(cid: str, data: dict, meta: dict, sheet: dict, by: str) -> None:
    S.sheets[(cid, int(meta.get("rev", 0)))] = sheet
    await S.hub.character(cid, int(meta.get("rev", 0)), data, sheet, by, summary_of(cid, data, meta))


async def post_chat(entry: dict) -> dict:
    entry = await S.chat.add(entry)
    await S.hub.chat(entry)
    return entry


async def system_message(text: str, character_id: str = "", name: str = "") -> None:
    await post_chat({"type": "system", "author": "", "character_id": character_id, "character_name": name,
                     "text": text})


@app.exception_handler(E.ActionError)
async def _action_error(_request: Request, exc: E.ActionError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.exception_handler(RevisionMismatch)
async def _conflict(_request: Request, exc: RevisionMismatch):
    return JSONResponse({"error": str(exc), "rev": exc.rev}, status_code=409)


@app.exception_handler(HTTPException)
async def _http_error(_request: Request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


# ------------------------------------------------------------------------------------------- pages
@app.get("/")
async def page_lobby():
    return _html("index.html")


@app.get("/character/{cid}")
async def page_character(cid: str):
    return _html("character.html")


@app.get("/healthz")
async def healthz():
    return {"ok": True, "stockage": S.backend.name}


# ------------------------------------------------------------------------------------------- configuration
@app.get("/api/config")
async def api_config():
    return {"table": S.settings.table_name, "write_protected": S.settings.write_protected,
            "storage": S.backend.name}


@app.post("/api/auth")
async def api_auth(request: Request):
    data = await body(request)
    if not code_ok(data.get("code")):
        raise HTTPException(401, "Code de table incorrect.")
    return {"ok": True}


_CATALOG_ETAG: str | None = None


@app.get("/api/catalog")
async def api_catalog(request: Request):
    global _CATALOG_ETAG
    cat = await run_in_threadpool(E.catalog)
    if _CATALOG_ETAG is None:
        _CATALOG_ETAG = '"{}"'.format(hashlib.sha1(json.dumps(cat, sort_keys=True).encode()).hexdigest()[:16])
    if request.headers.get("If-None-Match") == _CATALOG_ETAG:
        return Response(status_code=304)
    return JSONResponse(cat, headers={"ETag": _CATALOG_ETAG, "Cache-Control": "public, max-age=3600"})


# ------------------------------------------------------------------------------------------- personnages
@app.get("/api/characters")
async def api_characters():
    return {"characters": await S.characters.list()}


@app.post("/api/characters")
async def api_create(request: Request):
    require_code(request)
    params = await body(request)
    player = _player(request)
    if not params.get("joueur") and player:
        params["joueur"] = player
    data, messages = await run_in_threadpool(E.create_character, params)
    cid, meta = await S.characters.create(data, player)
    await S.hub.broadcast({"type": "lobby", "summary": summary_of(cid, data, meta)})
    await system_message("{} a créé le personnage {}.".format(player or "Un joueur", data.get("nom") or "Sans nom"),
                         cid, data.get("nom", ""))
    return {"id": cid, "rev": meta["rev"], "messages": messages}


@app.post("/api/characters/import")
async def api_import(request: Request):
    require_code(request)
    data = (await body(request)).get("character")
    eng, ch = await run_in_threadpool(E.load_character, data)
    clean = ch.to_dict()
    cid, meta = await S.characters.create(clean, _player(request))
    await S.hub.broadcast({"type": "lobby", "summary": summary_of(cid, clean, meta)})
    return {"id": cid, "rev": meta["rev"]}


@app.get("/api/characters/{cid}")
async def api_character(cid: str):
    data, meta = await _get(cid)
    return {"id": cid, "rev": int(meta.get("rev", 0)), "character": data, "sheet": await sheet_for(cid, data, meta),
            "updated_by": meta.get("updated_by", "")}


@app.put("/api/characters/{cid}")
async def api_replace(cid: str, request: Request):
    require_code(request)
    payload = await body(request)
    player = _player(request)
    await _get(cid)

    def fn(_data):
        _eng, ch = E.load_character(payload.get("character"))
        return ch.to_dict(), None

    data, meta, _ = await S.characters.update(cid, fn, player, expected_rev=int(payload.get("rev", -1)))
    sheet = await sheet_for(cid, data, meta)
    await publish_character(cid, data, meta, sheet, player)
    return {"id": cid, "rev": meta["rev"], "character": data, "sheet": sheet}


@app.delete("/api/characters/{cid}")
async def api_delete(cid: str, request: Request):
    require_code(request)
    data, _meta = await _get(cid)
    await S.characters.delete(cid)
    await S.hub.removed(cid)
    await system_message("{} a supprimé le personnage {}.".format(_player(request) or "Un joueur",
                                                                 data.get("nom") or "Sans nom"))
    return {"ok": True}


@app.post("/api/characters/{cid}/ops")
async def api_ops(cid: str, request: Request):
    require_code(request)
    payload = await body(request)
    ops = payload.get("ops") or []
    if not isinstance(ops, list) or len(ops) > MAX_OPS:
        raise HTTPException(400, "Liste d'opérations invalide.")
    player = _player(request)
    await _get(cid)

    def fn(data):
        res = E.apply(data, ops)
        return res["character"], res

    data, meta, res = await S.characters.update(cid, fn, player)
    sheet = res["sheet"]
    await publish_character(cid, data, meta, sheet, player)
    name = data.get("nom") or "Sans nom"
    for r in res.get("rolls") or []:                      # attaques / sorts lancés depuis une tuile « En partie »
        await post_chat(dict(RL.engine_roll_entry(r, name), author=player or name, character_id=cid))
    return {"id": cid, "rev": meta["rev"], "character": data, "sheet": sheet, "messages": res["messages"],
            "errors": res["errors"]}


async def do_roll(cid: str, req: dict, player: str) -> dict:
    if not isinstance(req, dict):
        raise E.ActionError("Jet invalide.")
    data, meta = await S.characters.get(cid)
    if req.get("kind") in RL.STATEFUL:                    # initiative, jet contre la mort, dé de vie : la fiche change
        def fn(current):                                  # jet appliqué à la version la plus récente, sous verrou
            new, entry_ = RL.roll(current, req)
            return (new or current), entry_
        data, meta, entry = await S.characters.update(cid, fn, player)
        res = await run_in_threadpool(E.apply, data, [])
        await publish_character(cid, data, meta, res["sheet"], player)
    else:
        _unchanged, entry = await run_in_threadpool(RL.roll, data, req)
    entry.update(character_id=cid, author=player or entry.get("author", ""))
    return await post_chat(entry)


@app.post("/api/characters/{cid}/roll")
async def api_roll(cid: str, request: Request):
    require_code(request)
    await _get(cid)
    return {"entry": await do_roll(cid, await body(request), _player(request))}


@app.post("/api/characters/{cid}/levelup")
async def api_levelup(cid: str, request: Request):
    require_code(request)
    payload = await body(request)
    ops = payload.get("ops") or []
    if not isinstance(ops, list) or len(ops) > 300:
        raise HTTPException(400, "Liste de choix invalide.")
    cls = str(payload.get("classe") or "")
    player = _player(request)
    data, _meta = await _get(cid)
    if not payload.get("confirm"):
        return await run_in_threadpool(LU.wizard, data, cls, ops, False)

    def fn(current):
        res = LU.wizard(current, cls, ops, True)
        return res["character"], res

    data, meta, res = await S.characters.update(cid, fn, player)
    await publish_character(cid, data, meta, res["sheet"], player)
    await system_message("⬆ {} : {}".format(data.get("nom") or "Sans nom", res["messages"][0]), cid,
                         data.get("nom", ""))
    return {"id": cid, "rev": meta["rev"], "character": data, "sheet": res["sheet"], "messages": res["messages"]}


@app.get("/api/characters/{cid}/export.json")
async def api_export(cid: str):
    data, _meta = await _get(cid)
    name = re.sub(r"[^\w-]+", "_", data.get("nom") or "personnage", flags=re.UNICODE).strip("_") or "personnage"
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''{}.json".format(
                        urllib.parse.quote(name))})


@app.post("/api/spell")
async def api_spell(request: Request):
    payload = await body(request)
    data = None
    if payload.get("character_id"):
        data, _meta = await _get(str(payload["character_id"]))
    try:
        return await run_in_threadpool(E.spell_details, str(payload.get("nom", "")), data)
    except E.ActionError as exc:
        raise HTTPException(404, str(exc))


# ------------------------------------------------------------------------------------------- chat
@app.get("/api/chat")
async def api_chat(after: float | None = None, before: float | None = None, limit: int = 50):
    if before is not None:
        return {"entries": await S.chat.older(before, limit)}
    return {"entries": await S.chat.recent(after)}


@app.post("/api/chat")
async def api_chat_post(request: Request):
    require_code(request)
    text = str((await body(request)).get("text", "")).strip()[:MAX_TEXT]
    if not text:
        raise HTTPException(400, "Message vide.")
    player = _player(request) or "Anonyme"
    return {"entry": await post_chat({"type": "message", "author": player, "text": text})}


@app.get("/api/race-image")
async def api_race_image(race: str = "", sous_race: str = ""):
    from core import race_images
    path = race_images.find_race_image(race, sous_race)
    if not path:
        raise HTTPException(404, "Pas d'illustration.")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=604800"})


# ------------------------------------------------------------------------------------------- WebSocket
@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    hub = S.hub
    client: Client = await hub.connect(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
                if not isinstance(msg, dict):
                    raise ValueError
            except ValueError:
                await hub.send(client, {"type": "error", "message": "Message invalide."})
                continue
            kind = msg.get("type")
            try:
                await handle_ws(client, kind, msg)
            except E.ActionError as exc:
                await hub.send(client, {"type": "error", "message": str(exc), "ref": msg.get("ref")})
            except NotFoundError:
                await hub.send(client, {"type": "error", "message": "Personnage introuvable.", "ref": msg.get("ref")})
            except RevisionMismatch as exc:
                await hub.send(client, {"type": "error", "message": str(exc), "ref": msg.get("ref")})
    except WebSocketDisconnect:
        pass
    except Exception:                                     # ne jamais faire tomber le serveur pour un client
        log.exception("WebSocket")
    finally:
        await hub.disconnect(client)


async def handle_ws(client: Client, kind: str, msg: dict) -> None:
    hub = S.hub
    if kind == "ping":
        await hub.send(client, {"type": "pong"})
    elif kind == "hello":
        client.authorized = code_ok(msg.get("code"))
        client.player = clean_name(msg.get("player", ""))
        client.watch = {str(x) for x in (msg.get("watch") or [])[:20]}
        await hub.send(client, {"type": "welcome", "authorized": client.authorized,
                                "write_protected": S.settings.write_protected})
        await hub.presence()
    elif kind == "watch":
        client.watch = {str(x) for x in (msg.get("ids") or [])[:20]}
    elif kind in ("chat", "roll"):
        if not client.authorized:
            raise E.ActionError("Code de table requis pour écrire dans le chat ou lancer les dés.")
        if kind == "chat":
            text = str(msg.get("text", "")).strip()[:MAX_TEXT]
            if text:
                await post_chat({"type": "message", "author": client.player or "Anonyme", "text": text})
        else:
            await do_roll(str(msg.get("character_id", "")), msg.get("roll") or {}, client.player)
    else:
        raise E.ActionError("Type de message inconnu.")


__all__ = ["app", "setup", "S"]

if __name__ == "__main__":                                # python -m web.main
    import os
    import uvicorn
    uvicorn.run("web.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))

"""
Persistance Firestore (projet `dnd-table-5e`) — SDK officiel `firebase-admin`.

Collections :
  characters/{id}   le personnage au format de sauvegarde de l'application (Character.to_dict()), champs au premier
                    niveau du document, + une carte `_meta` : {rev, table_id, created_at, updated_at, updated_by,
                    nom, joueur, resume, niveau}. `rev` augmente de 1 à chaque écriture.
  chat_logs/{id}    un message ou un jet : {table_id, type: "message"|"dice"|"system", author, character_id,
                    character_name, text, formula, dice, modifiers, total, detail, notes, crit, ts, created_at}.

Protection contre les écrasements : chaque écriture d'une fiche passe par une TRANSACTION Firestore qui relit la
révision stockée et refuse l'écriture si elle diffère de celle attendue (`ConflictError`, qui rapporte la version
à jour). La couche au-dessus (web/state.py) réapplique alors les opérations sur la version fraîche.

Quotas du plan Spark : aucune écoute temps réel (`on_snapshot`) ni lecture périodique. Les lectures n'ont lieu
qu'au démarrage du serveur (liste des fiches, derniers messages) puis une par écriture de fiche (transaction) ;
tout le reste est servi depuis le cache mémoire du serveur.

Firestore refuse les tableaux imbriqués directement dans un tableau et les noms de champ vides : `encode()`
les convertit de façon réversible ({"_liste": [...]}, clé "_vide"), `decode()` les restaure.

`MemoryBackend` offre la même interface sans Firebase (tests automatiques, essai local) : rien n'est écrit
sur le disque et tout est perdu à l'arrêt.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import logging
import threading
import time
import uuid
from typing import Any, Optional

log = logging.getLogger("web.firebase")

CHARACTERS = "characters"
CHAT_LOGS = "chat_logs"
LIST_KEY = "_liste"
EMPTY_KEY = "_vide"


class ConflictError(Exception):
    """La fiche a été modifiée ailleurs : `data` et `meta` sont la version à jour."""

    def __init__(self, data: dict, meta: dict):
        super().__init__("Révision périmée")
        self.data, self.meta = data, meta


class NotFoundError(KeyError):
    pass


# ------------------------------------------------------------------------------------------- encodage Firestore
def encode(value: Any, in_list: bool = False) -> Any:
    if isinstance(value, dict):
        return {(EMPTY_KEY if k == "" else str(k)): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        items = [encode(v, True) for v in value]
        return {LIST_KEY: items} if in_list else items
    return value


def decode(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value) == {LIST_KEY} and isinstance(value[LIST_KEY], list):
            return [decode(v) for v in value[LIST_KEY]]
        return {("" if k == EMPTY_KEY else k): decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode(v) for v in value]
    if isinstance(value, _dt.datetime):
        return value.isoformat()
    return value


def plain_json(data: dict) -> dict:
    """Aller-retour JSON : mêmes types que la sauvegarde fichier (clés texte, tuples -> listes)."""
    return json.loads(json.dumps(data, ensure_ascii=False))


def split_doc(doc: dict) -> tuple[dict, dict]:
    doc = decode(doc or {})
    meta = doc.pop("_meta", {}) or {}
    return doc, meta


def join_doc(data: dict, meta: dict) -> dict:
    out = encode(plain_json(data))
    out["_meta"] = encode(plain_json(meta))
    return out


# ------------------------------------------------------------------------------------------- interface commune
class Backend:
    name = "abstrait"

    def list_characters(self) -> list[tuple[str, dict, dict]]: ...
    def get_character(self, cid: str) -> Optional[tuple[dict, dict]]: ...
    def create_character(self, data: dict, meta: dict) -> str: ...
    def update_character(self, cid: str, expected_rev: int, data: dict, meta: dict) -> None: ...
    def delete_character(self, cid: str) -> None: ...
    def add_chat(self, entry: dict) -> str: ...
    def recent_chat(self, table_id: str, limit: int, before_ts: float | None = None) -> list[dict]: ...


# ------------------------------------------------------------------------------------------- Firestore
class FirestoreBackend(Backend):
    name = "firestore"

    def __init__(self, credentials_info: dict, project_id: str):
        import firebase_admin
        from firebase_admin import credentials, firestore

        key_project = credentials_info.get("project_id", "")
        if project_id and key_project and key_project != project_id:
            log.warning("La clé de service appartient au projet « %s » et non à « %s ».", key_project, project_id)
        cred = credentials.Certificate(credentials_info)
        app_name = "dnd-web-{}".format(key_project or project_id)
        try:
            app = firebase_admin.get_app(app_name)
        except ValueError:
            app = firebase_admin.initialize_app(cred, {"projectId": key_project or project_id}, name=app_name)
        self._fs = firestore
        self.db = firestore.client(app)
        self.project = key_project or project_id

    def list_characters(self):
        out = []
        for snap in self.db.collection(CHARACTERS).stream():
            data, meta = split_doc(snap.to_dict())
            out.append((snap.id, data, meta))
        return out

    def get_character(self, cid):
        snap = self.db.collection(CHARACTERS).document(cid).get()
        if not snap.exists:
            return None
        return split_doc(snap.to_dict())

    def create_character(self, data, meta):
        ref = self.db.collection(CHARACTERS).document()
        ref.create(join_doc(data, meta))                  # échoue si l'identifiant existe déjà
        return ref.id

    def update_character(self, cid, expected_rev, data, meta):
        ref = self.db.collection(CHARACTERS).document(cid)
        payload = join_doc(data, meta)

        @self._fs.transactional
        def _write(transaction):
            snap = ref.get(transaction=transaction)
            if not snap.exists:
                raise NotFoundError(cid)
            cur_data, cur_meta = split_doc(snap.to_dict())
            if int(cur_meta.get("rev", 0)) != int(expected_rev):
                raise ConflictError(cur_data, cur_meta)
            transaction.set(ref, payload)

        _write(self.db.transaction())

    def delete_character(self, cid):
        self.db.collection(CHARACTERS).document(cid).delete()

    def add_chat(self, entry):
        ref = self.db.collection(CHAT_LOGS).document()
        doc = encode(plain_json(entry))
        doc["created_at"] = self._fs.SERVER_TIMESTAMP     # lisible dans la console Firebase
        ref.set(doc)
        return ref.id

    def recent_chat(self, table_id, limit, before_ts=None):
        # Un seul critère de tri (index simple automatique, pas d'index composite à créer) ; le filtre de table
        # est appliqué ici. On lit un peu plus large pour compenser les messages d'autres tables.
        from google.cloud.firestore_v1 import Query
        q = self.db.collection(CHAT_LOGS)
        if before_ts is not None:
            q = q.where(filter=self._field_filter("ts", "<", float(before_ts)))
        q = q.order_by("ts", direction=Query.DESCENDING).limit(int(limit))
        out = []
        for snap in q.stream():
            doc = decode(snap.to_dict())
            if doc.get("table_id", "principale") != table_id:
                continue
            doc["id"] = snap.id
            doc.pop("created_at", None)
            out.append(doc)
        out.reverse()
        return out

    @staticmethod
    def _field_filter(field, op, value):
        from google.cloud.firestore_v1.base_query import FieldFilter
        return FieldFilter(field, op, value)


# ------------------------------------------------------------------------------------------- mémoire (tests)
class MemoryBackend(Backend):
    name = "memory"

    def __init__(self):
        self._lock = threading.Lock()
        self.characters: dict[str, dict] = {}
        self.chat: list[dict] = []
        self.reads = 0
        self.writes = 0

    def list_characters(self):
        with self._lock:
            self.reads += len(self.characters)
            return [(cid, *split_doc(copy.deepcopy(doc))) for cid, doc in self.characters.items()]

    def get_character(self, cid):
        with self._lock:
            self.reads += 1
            doc = self.characters.get(cid)
            return split_doc(copy.deepcopy(doc)) if doc is not None else None

    def create_character(self, data, meta):
        cid = uuid.uuid4().hex[:20]
        with self._lock:
            self.writes += 1
            self.characters[cid] = join_doc(data, meta)
        return cid

    def update_character(self, cid, expected_rev, data, meta):
        with self._lock:
            self.reads += 1
            doc = self.characters.get(cid)
            if doc is None:
                raise NotFoundError(cid)
            cur_data, cur_meta = split_doc(copy.deepcopy(doc))
            if int(cur_meta.get("rev", 0)) != int(expected_rev):
                raise ConflictError(cur_data, cur_meta)
            self.writes += 1
            self.characters[cid] = join_doc(data, meta)

    def delete_character(self, cid):
        with self._lock:
            self.writes += 1
            self.characters.pop(cid, None)

    def add_chat(self, entry):
        with self._lock:
            self.writes += 1
            doc = encode(plain_json(entry))
            doc["id"] = uuid.uuid4().hex[:20]
            self.chat.append(doc)
            return doc["id"]

    def recent_chat(self, table_id, limit, before_ts=None):
        with self._lock:
            rows = [decode(copy.deepcopy(d)) for d in self.chat if d.get("table_id") == table_id
                    and (before_ts is None or d.get("ts", 0) < before_ts)]
            rows = rows[-int(limit):]
            self.reads += len(rows)
            return rows


def open_backend(settings) -> Backend:
    if settings.storage_backend == "memory":
        log.warning("Stockage EN MÉMOIRE : les fiches et le chat seront perdus à l'arrêt du serveur.")
        return MemoryBackend()
    info = settings.credentials_info()
    if not info:
        raise RuntimeError(
            "Aucune clé Firebase : définissez FIREBASE_CREDENTIALS_JSON (contenu de la clé de compte de service "
            "du projet {p}) ou placez le fichier « firebase-key.json » à la racine du projet. Pour un essai sans "
            "Firebase : STORAGE_BACKEND=memory.".format(p=settings.project_id))
    t = time.time()
    backend = FirestoreBackend(info, settings.project_id)
    log.info("Firestore connecté (projet %s) en %.1f s.", backend.project, time.time() - t)
    return backend

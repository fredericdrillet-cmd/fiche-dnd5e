"""
État partagé du serveur : cache des fiches et du chat au-dessus de Firestore (web/firebase_service.py).

- Un seul processus sert toute la table (Render gratuit : une instance). Chaque fiche a un verrou : deux joueurs
  ou deux fenêtres qui modifient la même fiche passent l'un après l'autre, et chaque modification est une liste
  d'OPÉRATIONS appliquée à la version la plus récente — un changement de PV dans une fenêtre n'écrase donc pas
  un sort ajouté dans une autre.
- L'écriture Firestore est conditionnée à la révision (transaction) : si une autre instance a écrit entre-temps
  (redéploiement, serveur local branché sur la même base…), la version fraîche est relue et les opérations sont
  réappliquées dessus.
- Les remplacements complets (import d'un fichier JSON) exigent la révision de départ du client : sinon 409.
- Les lectures Firestore n'ont lieu qu'au premier accès après le démarrage (le cache sert ensuite tout le reste).
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Callable, Optional

from starlette.concurrency import run_in_threadpool

from .firebase_service import Backend, ConflictError, NotFoundError

MAX_RETRIES = 3


class RevisionMismatch(Exception):
    def __init__(self, rev: int):
        super().__init__("La fiche a été modifiée entre-temps (révision {}).".format(rev))
        self.rev = rev


def summary_of(cid: str, data: dict, meta: dict) -> dict:
    classes = data.get("classes") or []
    return {"id": cid, "nom": data.get("nom") or "Sans nom", "joueur": data.get("joueur", ""),
            "race": data.get("sous_race") or data.get("race", ""),
            "classes": " / ".join("{} {}".format(c.get("nom", ""), c.get("niveau", 1)) for c in classes),
            "niveau": sum(int(c.get("niveau", 1) or 1) for c in classes),
            "edition": data.get("edition_mode", "2014"), "rev": int(meta.get("rev", 0)),
            "updated_at": meta.get("updated_at", 0), "updated_by": meta.get("updated_by", ""),
            "portrait": bool(data.get("portrait"))}


class CharacterStore:
    def __init__(self, backend: Backend, table_id: str):
        self.backend, self.table_id = backend, table_id
        self._cache: dict[str, tuple[dict, dict]] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._loaded = False
        self._load_lock = asyncio.Lock()

    def _lock(self, cid: str) -> asyncio.Lock:
        return self._locks.setdefault(cid, asyncio.Lock())

    async def ensure_loaded(self) -> None:
        if self._loaded:
            return
        async with self._load_lock:
            if self._loaded:
                return
            rows = await run_in_threadpool(self.backend.list_characters)
            for cid, data, meta in rows:
                if meta.get("table_id", self.table_id) == self.table_id:
                    self._cache[cid] = (data, meta)
            self._loaded = True

    async def list(self) -> list[dict]:
        await self.ensure_loaded()
        rows = [summary_of(cid, d, m) for cid, (d, m) in self._cache.items()]
        rows.sort(key=lambda r: (r["nom"].lower(), r["id"]))
        return rows

    async def get(self, cid: str) -> tuple[dict, dict]:
        await self.ensure_loaded()
        if cid not in self._cache:
            row = await run_in_threadpool(self.backend.get_character, cid)
            if row is None or row[1].get("table_id", self.table_id) != self.table_id:
                raise NotFoundError(cid)
            self._cache[cid] = row
        return self._cache[cid]

    async def create(self, data: dict, author: str) -> tuple[str, dict]:
        await self.ensure_loaded()
        now = time.time()
        meta = {"rev": 1, "table_id": self.table_id, "created_at": now, "updated_at": now, "updated_by": author}
        meta.update(self._meta_fields(data))
        cid = await run_in_threadpool(self.backend.create_character, data, meta)
        self._cache[cid] = (data, meta)
        return cid, meta

    async def update(self, cid: str, fn: Callable[[dict], tuple[dict, object]], author: str,
                     expected_rev: Optional[int] = None) -> tuple[dict, dict, object]:
        """Applique `fn(données) -> (nouvelles données, résultat)` sur la version la plus récente et l'enregistre.
        `expected_rev` (remplacement complet) : refuse si la fiche a changé depuis."""
        async with self._lock(cid):
            data, meta = await self.get(cid)
            for _attempt in range(MAX_RETRIES):
                rev = int(meta.get("rev", 0))
                if expected_rev is not None and int(expected_rev) != rev:
                    raise RevisionMismatch(rev)
                new_data, result = await run_in_threadpool(fn, data)
                if new_data == data and expected_rev is None:    # rien n'a changé : aucune écriture (quota)
                    return data, meta, result
                new_meta = dict(meta, rev=rev + 1, updated_at=time.time(), updated_by=author,
                                table_id=self.table_id, **self._meta_fields(new_data))
                try:
                    await run_in_threadpool(self.backend.update_character, cid, rev, new_data, new_meta)
                except ConflictError as exc:              # écrit ailleurs : on repart de la version stockée
                    data, meta = exc.data, exc.meta
                    self._cache[cid] = (data, meta)
                    continue
                self._cache[cid] = (new_data, new_meta)
                return new_data, new_meta, result
            raise RevisionMismatch(int(meta.get("rev", 0)))

    async def delete(self, cid: str) -> None:
        async with self._lock(cid):
            await self.get(cid)
            await run_in_threadpool(self.backend.delete_character, cid)
            self._cache.pop(cid, None)

    @staticmethod
    def _meta_fields(data: dict) -> dict:
        classes = data.get("classes") or []
        return {"nom": data.get("nom", ""), "joueur": data.get("joueur", ""),
                "niveau": sum(int(c.get("niveau", 1) or 1) for c in classes),
                "resume": " / ".join("{} {}".format(c.get("nom", ""), c.get("niveau", 1)) for c in classes)}


class ChatStore:
    """Derniers messages en mémoire (envoyés à l'ouverture et après une reconnexion) ; chaque message est écrit
    une fois dans Firestore. L'historique plus ancien est lu à la demande seulement (« Messages précédents »)."""

    def __init__(self, backend: Backend, table_id: str, size: int):
        self.backend, self.table_id, self.size = backend, table_id, size
        self._recent: deque[dict] = deque(maxlen=size)
        self._loaded = False
        self._load_lock = asyncio.Lock()
        self._last_ts = 0.0

    async def ensure_loaded(self) -> None:
        if self._loaded:
            return
        async with self._load_lock:
            if self._loaded:
                return
            rows = await run_in_threadpool(self.backend.recent_chat, self.table_id, self.size)
            self._recent.extend(rows)
            if rows:
                self._last_ts = max(float(r.get("ts", 0)) for r in rows)
            self._loaded = True

    def _stamp(self) -> float:
        ts = time.time()
        if ts <= self._last_ts:                           # horodatages strictement croissants (tri et reprise)
            ts = self._last_ts + 1e-6
        self._last_ts = ts
        return ts

    async def add(self, entry: dict) -> dict:
        await self.ensure_loaded()
        entry = dict(entry, table_id=self.table_id, ts=self._stamp())
        entry["id"] = await run_in_threadpool(self.backend.add_chat, entry)
        self._recent.append(entry)
        return entry

    async def recent(self, after_ts: float | None = None) -> list[dict]:
        await self.ensure_loaded()
        if after_ts is None:
            return list(self._recent)
        return [e for e in self._recent if float(e.get("ts", 0)) > after_ts]

    async def older(self, before_ts: float, limit: int = 50) -> list[dict]:
        return await run_in_threadpool(self.backend.recent_chat, self.table_id, max(1, min(200, limit)), before_ts)

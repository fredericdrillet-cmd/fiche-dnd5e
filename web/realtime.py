"""
Canal temps réel (WebSockets FastAPI) : chat commun, jets de dés, synchronisation des fiches ouvertes.

Protocole (JSON) — client -> serveur :
  {"type": "hello", "code": "...", "player": "Fred", "watch": ["<id fiche>", ...]}   identification + abonnements
  {"type": "watch", "ids": [...]}                       fiches dont on veut les mises à jour complètes
  {"type": "chat", "text": "..."}                       message texte
  {"type": "roll", "character_id": "...", "roll": {"kind": "skill", "skill": "Athlétisme", ...}}
  {"type": "ping"}
serveur -> client :
  {"type": "welcome", "authorized": bool, "write_protected": bool}
  {"type": "chat", "entry": {...}}                      nouveau message ou jet (diffusé à tous)
  {"type": "character", "id", "rev", "character", "sheet", "by"}   fiche modifiée (abonnés à cette fiche)
  {"type": "lobby", "summary": {...}} / {"type": "lobby_removed", "id"}   liste des personnages
  {"type": "presence", "count": n}
  {"type": "error", "message": "..."} / {"type": "pong"}

Le serveur n'a qu'une instance (Render gratuit) : la liste des connexions est en mémoire. Après une mise en veille,
les navigateurs se reconnectent seuls (backoff) et redemandent ce qu'ils ont manqué (`/api/chat?after=`).
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field

from fastapi import WebSocket

log = logging.getLogger("web.realtime")


@dataclass(eq=False)
class Client:
    ws: WebSocket
    authorized: bool = False
    player: str = ""
    watch: set[str] = field(default_factory=set)


class Hub:
    def __init__(self):
        self.clients: set[Client] = set()

    async def connect(self, ws: WebSocket) -> Client:
        await ws.accept()
        client = Client(ws)
        self.clients.add(client)
        return client

    async def disconnect(self, client: Client) -> None:
        self.clients.discard(client)
        await self.presence()

    async def _send(self, client: Client, text: str) -> bool:
        try:
            await asyncio.wait_for(client.ws.send_text(text), timeout=10)
            return True
        except Exception:                                 # connexion morte : retirée sans bruit
            self.clients.discard(client)
            return False

    async def send(self, client: Client, message: dict) -> None:
        await self._send(client, json.dumps(message, ensure_ascii=False))

    async def broadcast(self, message: dict, only=None) -> None:
        text = json.dumps(message, ensure_ascii=False)
        targets = [c for c in list(self.clients) if only is None or only(c)]
        if targets:
            await asyncio.gather(*(self._send(c, text) for c in targets))

    async def chat(self, entry: dict) -> None:
        await self.broadcast({"type": "chat", "entry": entry})

    async def character(self, cid: str, rev: int, character: dict, sheet: dict, by: str, summary: dict) -> None:
        await self.broadcast({"type": "character", "id": cid, "rev": rev, "character": character, "sheet": sheet,
                              "by": by}, only=lambda c: cid in c.watch)
        await self.broadcast({"type": "lobby", "summary": summary})

    async def removed(self, cid: str) -> None:
        await self.broadcast({"type": "lobby_removed", "id": cid})

    async def presence(self) -> None:
        names = sorted({c.player for c in self.clients if c.player})
        await self.broadcast({"type": "presence", "count": len(self.clients), "players": names})

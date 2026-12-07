"""v55 — application web multijoueur (FastAPI + WebSockets + Firestore) : API, jets, chat, concurrence.

Utilise le stockage en mémoire (aucun accès réseau ni à Firebase). Ignoré si FastAPI n'est pas installé
(pip install -r requirements.txt)."""
import asyncio
import random
import unittest

try:
    from fastapi.testclient import TestClient
    HAVE_WEB = True
except ImportError:                                      # dépendances web absentes : tests ignorés
    HAVE_WEB = False


def _client(code="secret"):
    from web import main as M
    from web.config import Settings
    from web.firebase_service import MemoryBackend
    backend = MemoryBackend()
    M.setup(Settings(storage_backend="memory", table_code=code), backend)
    return TestClient(M.app), backend


H = {"X-Table-Code": "secret", "X-Player": "Fred"}


@unittest.skipUnless(HAVE_WEB, "FastAPI non installé")
class EncodageFirestoreTests(unittest.TestCase):
    def test_tableaux_imbriques_et_cles_vides(self):
        from web.firebase_service import decode, encode
        data = {"a": [[1, 2], [3]], "": {"x": [[]]}, "b": [{"c": [[4]]}]}
        enc = encode(data)
        self.assertEqual(enc["a"], [{"_liste": [1, 2]}, {"_liste": [3]}])
        self.assertIn("_vide", enc)
        self.assertEqual(decode(enc), data)


@unittest.skipUnless(HAVE_WEB, "FastAPI non installé")
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client, cls.backend = _client()
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def _create(self, **kw):
        params = {"nom": "Aragorn", "classe": "Guerrier", "edition": "2014", **kw}
        r = self.client.post("/api/characters", json=params, headers=H)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def test_pages_et_config(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/character/abc?detached=true").status_code, 200)
        cfg = self.client.get("/api/config").json()
        self.assertTrue(cfg["write_protected"])
        self.assertEqual(self.client.get("/healthz").json()["stockage"], "memory")

    def test_ecriture_refusee_sans_code(self):
        r = self.client.post("/api/characters", json={"nom": "X"}, headers={"X-Table-Code": "faux"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.post("/api/auth", json={"code": "secret"}).status_code, 200)
        self.assertEqual(self.client.post("/api/auth", json={"code": "non"}).status_code, 401)

    def test_creation_lecture_et_lobby(self):
        cid = self._create(joueur="Fred", race="Elfe", historique="Acolyte")
        got = self.client.get("/api/characters/" + cid).json()
        self.assertEqual(got["character"]["nom"], "Aragorn")
        self.assertEqual(got["character"]["classes"][0]["nom"], "Guerrier")
        self.assertGreater(got["sheet"]["combat"]["pv_max"], 0)
        self.assertTrue(got["character"]["equipement"], "équipement de départ attendu")
        ids = [c["id"] for c in self.client.get("/api/characters").json()["characters"]]
        self.assertIn(cid, ids)
        # le document stocké reprend la structure de sauvegarde + _meta
        doc = self.backend.characters[cid]
        self.assertEqual(doc["nom"], "Aragorn")
        self.assertEqual(doc["_meta"]["rev"], 1)

    def test_operations_et_revision(self):
        cid = self._create()
        r = self.client.post("/api/characters/{}/ops".format(cid), headers=H,
                             json={"ops": [{"op": "damage", "amount": 3}]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["rev"], 2)
        pv = r.json()["character"]["pv_actuels"]
        self.assertEqual(pv, r.json()["sheet"]["combat"]["pv_max"] - 3)
        # une liste vide ne réécrit pas la fiche (quota Firestore)
        writes = self.backend.writes
        r = self.client.post("/api/characters/{}/ops".format(cid), headers=H, json={"ops": []})
        self.assertEqual(r.json()["rev"], 2)
        self.assertEqual(self.backend.writes, writes)

    def test_remplacement_refuse_si_fiche_modifiee(self):
        cid = self._create()
        got = self.client.get("/api/characters/" + cid).json()
        self.client.post("/api/characters/{}/ops".format(cid), headers=H, json={"ops": [{"op": "damage", "amount": 1}]})
        stale = dict(got["character"], nom="Ancien")
        r = self.client.put("/api/characters/" + cid, headers=H, json={"rev": got["rev"], "character": stale})
        self.assertEqual(r.status_code, 409)
        fresh = self.client.get("/api/characters/" + cid).json()
        r = self.client.put("/api/characters/" + cid, headers=H,
                            json={"rev": fresh["rev"], "character": dict(fresh["character"], nom="Nouveau")})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["character"]["nom"], "Nouveau")

    def test_conflit_avec_une_autre_instance(self):
        """Une autre instance écrit dans Firestore : les opérations sont réappliquées sur la version fraîche."""
        from web.firebase_service import join_doc, split_doc
        cid = self._create()
        self.client.get("/api/characters/" + cid)          # en cache, révision 1
        data, meta = split_doc(dict(self.backend.characters[cid]))
        data["notes"] = "écrit ailleurs"
        meta["rev"] = 5
        self.backend.characters[cid] = join_doc(data, meta)
        r = self.client.post("/api/characters/{}/ops".format(cid), headers=H,
                             json={"ops": [{"op": "set", "field": "traits", "value": "Brave"}]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["rev"], 6)
        self.assertEqual(r.json()["character"]["notes"], "écrit ailleurs")
        self.assertEqual(r.json()["character"]["traits"], "Brave")

    def test_jets_calcules_par_le_moteur(self):
        cid = self._create()
        for req in ({"kind": "skill", "skill": "Athlétisme"}, {"kind": "save", "ability": "Force"},
                    {"kind": "ability", "ability": "Dextérité", "mode": "avantage"},
                    {"kind": "weapon_attack", "key": "armes_cac", "index": 0},
                    {"kind": "weapon_damage", "key": "armes_cac", "index": 0, "crit": True},
                    {"kind": "free", "formula": "2d6+3"}, {"kind": "initiative"}):
            r = self.client.post("/api/characters/{}/roll".format(cid), headers=H, json=req)
            self.assertEqual(r.status_code, 200, (req, r.text))
            e = r.json()["entry"]
            self.assertEqual(e["type"], "dice")
            self.assertTrue(e["text"].startswith("[Aragorn] "), e["text"])
            self.assertIsInstance(e["total"], int)
        got = self.client.get("/api/characters/" + cid).json()
        self.assertNotEqual(got["character"]["initiative_jet"], 0)   # l'initiative est gardée sur la fiche
        chat = self.client.get("/api/chat").json()["entries"]
        self.assertTrue(any("Athlétisme" in e["text"] for e in chat))
        r = self.client.post("/api/characters/{}/roll".format(cid), headers=H, json={"kind": "death"})
        self.assertEqual(r.status_code, 422)                    # pas à 0 PV

    def test_format_du_jet(self):
        from core import dice as D
        from web.rolls import d20_entry
        spec = D.RollSpec("Jet d'Athlétisme", "competence", [D.Term("Modificateur de Force", 3),
                                                             D.Term("Maîtrise", 2)])
        entry, res = d20_entry(spec, "Aragorn", random.Random(1))
        self.assertEqual(entry["formula"], "1d20+5")
        self.assertEqual(entry["text"], "[Aragorn] Jet d'Athlétisme (1d20+5) : [{}] + 3 + 2 = {}".format(
            res.natural, res.natural + 5))

    def test_montee_de_niveau(self):
        cid = self._create()
        view = self.client.post("/api/characters/{}/levelup".format(cid), headers=H, json={"classe": "Guerrier"}).json()
        self.assertIn("Guerrier", view["titre"])
        ops = []
        if view["choix"].get("styles"):
            st = view["choix"]["styles"][0]
            ops.append({"op": "style", "slot": st["id"], "name": st["options"][0]["nom"]})
        r = self.client.post("/api/characters/{}/levelup".format(cid), headers=H,
                             json={"classe": "Guerrier", "ops": ops, "confirm": True})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["character"]["classes"][0]["niveau"], 2)

    def test_websocket_chat_jet_et_synchronisation(self):
        cid = self._create()
        with self.client.websocket_connect("/ws") as a, self.client.websocket_connect("/ws") as b:
            def until(ws, kind):
                for _ in range(20):
                    m = ws.receive_json()
                    if m["type"] == kind:
                        return m
                raise AssertionError(kind)

            a.send_json({"type": "hello", "code": "secret", "player": "Fred", "watch": [cid]})
            self.assertTrue(until(a, "welcome")["authorized"])
            b.send_json({"type": "hello", "code": "", "player": "Spectateur", "watch": [cid]})
            self.assertFalse(until(b, "welcome")["authorized"])

            a.send_json({"type": "chat", "text": "Bonjour la table"})
            self.assertEqual(until(b, "chat")["entry"]["text"], "Bonjour la table")
            a.send_json({"type": "roll", "character_id": cid, "roll": {"kind": "skill", "skill": "Perception"}})
            entry = until(b, "chat")["entry"]
            self.assertIn("Perception", entry["text"])
            b.send_json({"type": "chat", "text": "interdit"})
            self.assertIn("Code de table", until(b, "error")["message"])
            # une modification de fiche est poussée aux fenêtres abonnées
            self.client.post("/api/characters/{}/ops".format(cid), headers=H,
                             json={"ops": [{"op": "heal", "amount": 0}, {"op": "set", "field": "notes",
                                                                         "value": "sync"}]})
            msg = until(b, "character")
            self.assertEqual(msg["id"], cid)
            self.assertEqual(msg["character"]["notes"], "sync")


@unittest.skipUnless(HAVE_WEB, "FastAPI non installé")
class ConcurrenceTests(unittest.TestCase):
    def test_modifications_simultanees_non_ecrasees(self):
        """Deux fenêtres modifient la même fiche en même temps : les deux changements sont gardés."""
        from web import dnd_engine as E
        from web.firebase_service import MemoryBackend
        from web.state import CharacterStore

        async def scenario():
            store = CharacterStore(MemoryBackend(), "principale")
            data, _ = E.create_character({"nom": "Test", "classe": "Clerc", "equipement": False})
            cid, _ = await store.create(data, "A")

            def op(ops):
                return lambda d: (E.apply(d, ops)["character"], None)

            await asyncio.gather(store.update(cid, op([{"op": "set", "field": "notes", "value": "fenêtre 1"}]), "A"),
                                 store.update(cid, op([{"op": "set", "field": "traits", "value": "fenêtre 2"}]), "B"))
            final, meta = await store.get(cid)
            return final, meta

        final, meta = asyncio.run(scenario())
        self.assertEqual(final["notes"], "fenêtre 1")
        self.assertEqual(final["traits"], "fenêtre 2")
        self.assertEqual(meta["rev"], 3)


if __name__ == "__main__":
    unittest.main()

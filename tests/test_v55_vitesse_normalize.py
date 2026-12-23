"""Vitesse de `Engine.normalize()` : les calculs partagés entre ses étapes ne changent jamais le résultat."""
import copy
import unittest
from contextlib import contextmanager
from pathlib import Path

from core.character import Character
from core.data_loader import Database
from core.engine import Engine

DB = Database(Path(__file__).resolve().parent.parent / "data")


class SansPartage(Engine):
    """Référence : chaque étape recalcule tout, comme avant."""

    @contextmanager
    def _same_state_batch(self):
        yield


def fiche(classe: str, niveau: int, edition: str) -> dict:
    ch = Character()
    ch.edition_mode, ch.race, ch.historique = edition, "Humain", "Soldat"
    subs = DB.subclasses(classe)
    ch.classes = [{"nom": classe, "niveau": niveau, "sous_classe": subs[-1]["nom"] if subs else "", "pv_jets": []}]
    ch.objets_magiques = [{"nom": n, "bonus": 0, "equipe": True, "harmonise": True} for n in list(DB.magic_items)[::60]]
    ch.effets_actifs = ["benediction", "aide"]
    ch.ressources_utilisees = {k: 99 for k in ("rage", "ki", "sorcellerie", "conduit", "inconnue")}
    ch.emplacements_utilises, ch.pacte_utilises, ch.pv_actuels = [9] * 9, 9, 9999
    eng = Engine(DB, ch)
    eng.menagerie_add("loup")
    ch.menagerie[0]["pv"] = 9999
    return ch.to_dict()


class NormalizeTests(unittest.TestCase):
    def test_meme_resultat_que_sans_partage(self):
        for edition in ("2014", "2024"):
            for i, classe in enumerate(DB.class_names()):
                data = fiche(classe, 3 + i, edition)
                got = []
                for cls in (Engine, SansPartage):
                    ch = Character.from_dict(copy.deepcopy(data))
                    cls(DB, ch).normalize()
                    d = ch.to_dict()
                    for m in d["menagerie"]:             # identifiant tiré au hasard pour une créature ajoutée d'office
                        m["uid"] = "" if m.get("auto") else m["uid"]
                    got.append(d)
                self.assertEqual(got[0], got[1], (classe, edition))

    def test_lot_repris_seulement_si_la_fiche_est_identique(self):
        eng = Engine(DB, Character.from_dict(fiche("Magicien", 5, "2014")))
        eng.normalize()
        self.assertIsNone(eng._lot_garde)                # rien ne survit à normalize
        with eng._same_state_batch():
            before, memo = eng.hp_max(), eng._memo
        with eng._same_state_batch():
            self.assertIs(eng._memo, memo)
        eng.ch.pv_divers += 7
        with eng._same_state_batch():
            self.assertIsNot(eng._memo, memo)
            self.assertEqual(eng.hp_max(), before + 7)

    def test_analyse_d_objet_memorisee_sans_etre_modifiable(self):
        eng = Engine(DB, Character.from_dict(fiche("Guerrier", 5, "2014")))
        name = next(n for n in DB.magic_items if eng.item_passive_mech({"nom": n}, eng.magic_item(n)).get("resistances"))
        first = eng.item_passive_mech({"nom": name}, eng.magic_item(name))
        want = copy.deepcopy(first)
        first["resistances"].append("intrus")
        self.assertEqual(eng.item_passive_mech({"nom": name}, eng.magic_item(name)), want)


if __name__ == "__main__":
    unittest.main()

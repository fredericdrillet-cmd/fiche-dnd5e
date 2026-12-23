"""v57 — vérification des règles D&D 5e (2014 / 2024) demandée par l'utilisateur : sorts, armes, tables de classe."""
import json
import re
import unittest
from pathlib import Path

from core.data_loader import Database
from core.engine import Engine
from core.rules import norm
from core.spell_fixes import CORRECTIONS

DATA = Path(__file__).resolve().parent.parent / "data"
FULL = {1: [2], 2: [3], 3: [4, 2], 4: [4, 3], 5: [4, 3, 2], 6: [4, 3, 3], 7: [4, 3, 3, 1], 8: [4, 3, 3, 2],
        9: [4, 3, 3, 3, 1], 10: [4, 3, 3, 3, 2], 11: [4, 3, 3, 3, 2, 1], 13: [4, 3, 3, 3, 2, 1, 1],
        15: [4, 3, 3, 3, 2, 1, 1, 1], 17: [4, 3, 3, 3, 2, 1, 1, 1, 1], 18: [4, 3, 3, 3, 3, 1, 1, 1, 1],
        19: [4, 3, 3, 3, 3, 2, 1, 1, 1], 20: [4, 3, 3, 3, 3, 2, 2, 1, 1]}


class ReglesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Database(str(DATA))

    def engine(self, classe="Magicien", niveau=20, edition="2014"):
        ch = Engine.new_character(self.db)
        ch.edition_mode = edition
        ch.classes = [{"nom": classe, "niveau": niveau, "sous_classe": "", "pv_jets": [], "edition": int(edition)}]
        eng = Engine(self.db, ch)
        eng.normalize()
        return eng

    def test_corrections_portent_sur_des_sorts_connus(self):
        self.assertEqual([n for n in CORRECTIONS if n not in self.db.spells], [])

    def test_pas_de_js_pour_les_sorts_de_soutien(self):
        eng = self.engine()
        for n in ("Hâte", "Hâte (2024)", "Lueur d'espoir", "Protection contre le poison", "Cercle de pouvoir",
                  "Sanctuaire", "Aura sacrée", "Arme sacrée", "Fontaine de lune", "Danse irrésistible d'Otto"):
            self.assertEqual(eng.spell_resolution(n)["mode"], "aucun", n)

    def test_reussite_au_js_selon_le_texte(self):
        """« la moitié » dans la phrase du JS et des dégâts : la donnée le dit aussi, et inversement pour « aucun »."""
        eng = self.engine()
        for n, rule in (("Vague tonnante (2024)", "moitie"), ("Assassin imaginaire (2024)", "moitie"),
                        ("Châtiment courroucé (2024)", "toujours"), ("Métal brûlant (2024)", "toujours"),
                        ("Boule de feu", "moitie"), ("Désintégration", "aucun")):
            self.assertEqual(eng.spell_resolution(n)["succes"], rule, n)
        for n, sp in self.db.spells.items():
            text = norm(sp.get("description_complete") or "")
            if sp.get("test") in ("For", "Dex", "Con", "Int", "Sag", "Cha") and sp.get("degats") and \
                    re.search(r"(?:reussite|reussit)[^.]{0,40}(?:la moitie (?:de ces|des|de) degats|moitie moins de "
                              r"degats)", text) and n not in ("Tempête vengeresse", "Tempête vengeresse (2024)",
                                                              "Rupture de la réalité", "Poigne terreuse de Maximilien"):
                self.assertEqual(sp.get("js_succes", "moitie"), "moitie", n)

    def test_attaques_de_sort(self):
        eng = self.engine()
        for n in ("Rayon affaiblissant", "Contagion"):
            self.assertEqual(eng.spell_resolution(n)["mode"], "attaque", n)

    def test_niveaux_superieurs(self):
        eng = self.engine()
        self.assertEqual(eng.spell_values("Châtiment courroucé", 3)["degats"], "1d6")
        self.assertEqual(eng.spell_values("Onde pulsée", 5)["degats"], "8d6")
        self.assertEqual(eng.spell_values("Projectile magique de Jim", 3)["projectiles"], 5)
        for n in ("Cécité/Surdité", "Grande foulée", "Charme-monstre"):
            self.assertIn("cible supplémentaire", self.db.spells[n]["sup_texte"], n)

    def test_pas_de_degats_au_lancement(self):
        eng = self.engine()
        for n in ("Maléfice", "Marque du chasseur (2024)", "Interdiction", "Croissance d'épines",
                  "Chien de garde de Mordenkainen", "Téléportation (2024)"):
            res = eng.spell_resolution(n)
            self.assertEqual((res["mode"], res["degats"]), ("aucun", None), n)
            self.assertTrue(res["degats_plus_tard"].formula, n)
        self.assertEqual(eng.spell_resolution("Projectile magique")["mode"], "automatique")

    def test_armes_selon_l_edition(self):
        slot = lambda n: {"nom": n, "bonus": 0}
        for n, old, new in (("Trident", "1d8", "1d10"), ("Pic de guerre", "1d8", "1d10")):
            self.assertIn(old, self.engine("Guerrier", 1).weapon_stats(slot(n))["degats"], n)
            self.assertIn(new, self.engine("Guerrier", 1, "2024").weapon_stats(slot(n))["degats"], n)
        self.assertFalse(self.engine("Guerrier", 1).weapon_stats(slot("Pic de guerre"))["polyvalente"])
        self.assertIn("1d10", self.engine("Guerrier", 1, "2024").weapon_stats(slot("Lance d’arçon"))["degats"])

    def test_emplacements_et_maitrise(self):
        for niv in (1, 2, 3, 5, 9, 11, 17, 20):
            for ed in ("2014", "2024"):
                eng = self.engine("Magicien", niv, ed)
                self.assertEqual([x for x in eng.spell_slots() if x], FULL[niv], (niv, ed))
                self.assertEqual(eng.prof, 2 + (niv - 1) // 4)
                pal = [x for x in self.engine("Paladin", niv, ed).spell_slots() if x]
                self.assertEqual(pal, [] if niv == 1 and ed == "2014" else FULL.get((niv + 1) // 2, pal), (niv, ed))

    def test_monstres_pv_coherents(self):
        """PV moyens = dés de vie + Constitution, pour tout le bestiaire."""
        for m in json.loads((DATA / "bestiaire_mj.json").read_text(encoding="utf-8"))["bestiaire_mj"]["monstres"]:
            k, d, b = re.fullmatch(r"(\d+)d(\d+)([+-]\d+)?", m["pv"].replace(" ", "")).groups()
            self.assertEqual(int(b or 0), int(k) * ((m["stats"][2] - 10) // 2), m["nom"])
            self.assertEqual(m["pv_moy"], int(int(k) * (int(d) + 1) / 2 + int(b or 0)), m["nom"])


if __name__ == "__main__":
    unittest.main()

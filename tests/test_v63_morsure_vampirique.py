"""v63 — Morsure vampirique du dhampir : jet d'attaque, puis dégâts, puis renforcement."""
from __future__ import annotations

import unittest

from core.vampire_bite import BITE_HEAL, BITE_NEXT
from tests.test_v61_sorts_soutien import hero


class BiteTests(unittest.TestCase):
    def setUp(self):
        self.e = hero(lvl=5)
        self.e.ch.race = "Dhampir"
        self.e.ch.scores_achat.update({"Force": 10, "Dextérité": 10, "Constitution": 16})
        self.e.ch.pv_actuels = self.e.hp_max()

    def tile(self):
        return next(t for t in self.e.turn_actions() if t["id"] == "arme:morsure")

    def test_attaque_puis_degats(self):
        self.assertTrue(self.tile()["disponible"])
        self.assertFalse([t for t in self.e.turn_actions() if t["id"].startswith("classe:race:dhampir:morsure")])
        res = self.e.use_turn_action("arme:morsure")
        con = self.e.mod("Constitution")
        self.assertTrue(res["ok"], res["message"])
        self.assertEqual(sum(t.value for t in res["attaque"].terms), con + self.e.prof)
        self.assertEqual(res["degats"].formula, "1d4+{}".format(con))
        self.assertEqual(self.e.bite_uses_left(), self.e.prof)      # attaquer ne coûte pas d'utilisation

    def test_avantage_a_mi_vie(self):
        spec = lambda: self.e.weapon_attack_spec(self.e.bite_slot())
        self.assertFalse(spec().avantage)
        self.e.ch.pv_actuels = self.e.hp_max() // 2
        self.assertTrue(spec().avantage)

    def test_se_renforcer(self):
        slot, e = self.e.bite_slot(), self.e
        e.ch.pv_actuels = 1
        opts = e.on_hit_options(slot)
        e.apply_on_hit(opts, [BITE_HEAL, BITE_NEXT])
        self.assertEqual(e.bite_uses_left(), e.prof - 1)            # un seul des deux
        e.bite_result([BITE_HEAL], 6)
        self.assertEqual(e.ch.pv_actuels, 7)
        e.bite_result([BITE_NEXT], 5)
        e.normalize()                                                # le bonus en attente survit à un enregistrement
        base = self.e.mod("Constitution") + e.prof
        total = lambda: sum(t.value for t in e.weapon_attack_spec(slot).terms)
        self.assertEqual(total(), base + 5)
        e.record_roll("JS", "sauvegarde", 10)
        self.assertEqual(total(), base + 5)                          # une sauvegarde ne le prend pas
        e.record_roll("Athlétisme", "competence", 10)
        self.assertEqual(total(), base)
        e.set_resource_used(e.bite_resource(), e.prof)
        self.assertFalse([o for o in e.on_hit_options(slot) if o["key"].startswith("morsure:")])
        self.assertTrue(self.tile()["disponible"])                    # on peut toujours mordre


if __name__ == "__main__":
    unittest.main()

"""v54 — après un sort de convocation (Appel de familier, Animation des morts, Convocation de bête…) : choix de la
créature et du nombre, puis ajout à l'onglet Familiers / Invocations."""
from __future__ import annotations

from .dialogs import ask_choice, ask_int


def summon_flow(win, engine, spell_name: str, level: int = 0, source: str = "") -> list[dict]:
    """Propose les créatures du sort ; renvoie les instances ajoutées à la ménagerie ([] si rien)."""
    opts = engine.summon_options(spell_name, level)
    if not opts:
        return []
    title = source or spell_name
    labels = {}
    for o in opts:
        extra = [x for x in ("jusqu'à {}".format(o["nombre"]) if o["nombre"] > 1 else "",
                             "FP {}".format(o["fp"]) if o.get("fp") not in (None, "") else "", o["note"]) if x]
        labels["{}{}".format(o["nom"], " ({})".format(", ".join(extra)) if extra else "")] = o
    skip = "Ne rien ajouter"
    if len(opts) == 1:
        o = opts[0]
    else:
        picked = ask_choice(win, title, "Quelle créature apparaît ? Elle sera ajoutée à l'onglet Familiers / "
                                         "Invocations.", list(labels) + [skip])
        if not picked or picked == skip:
            return []
        o = labels[picked]
    count = o["nombre"]
    if count > 1:
        n = ask_int(win, title, "Nombre de « {} » (jusqu'à {}) :".format(o["nom"], count), count, 1, count)
        if not n:
            return []
        count = int(n)
    added = engine.summon_cast(spell_name, level, o["id"], count)
    if added and hasattr(win, "statusBar"):
        win.statusBar().showMessage("{} : {} ajouté{} à l'onglet Familiers / Invocations.".format(
            title, o["nom"] if count == 1 else "{} × {}".format(count, o["nom"]), "s" * (count > 1)), 8000)
    return added

# Rapport v54 — comparaison AideDD, inspiration bardique, limites connues

## 1. Comparaison avec les textes d'AideDD (règles 2014)

Les textes des 13 classes sont rangés dans `reference/aidedd/`. Comparaison automatique puis ciblée :
capacités de classe et de sous-classe (noms et niveaux), sorts de domaine / cercle / serment / patron, tables de
progression, manœuvres, métamagies, manifestations, disciplines élémentaires, objets de l'Artificier.

- **Écarts trouvés et corrigés** :
  - sort **« Écrire dans le ciel »** (Skywrite, Xanathar, niv. 2, rituel ; Artificier, Barde, Druide, Magicien)
    absent : ajouté au chargement (`core/edition_import.py`, `MISSING_SPELLS_2014`), sans réécrire `data/` ;
  - discipline **« Défense de la montagne éternelle »** : niveau 17 (était 11, `core/disciplines.py`). Une fiche
    de niveau inférieur qui l'avait choisie la perd automatiquement (les options sont filtrées par niveau).
- **Relecture des valeurs chiffrées** (dés, distances, durées, DD) de chaque capacité : aucun autre écart. Les
  signalements restants venaient de capacités découpées autrement dans la fiche (Chanson de repos par palier,
  Aspect de la bête par totem, Conduit divin par option).
- Les correspondances de noms AideDD → fiche sont listées dans `A_FAIRE_v54.md` (section 0).

## 2. Inspiration bardique reçue

`core/bardic.py` (`BardicInspirationMixin`), champ `inspiration_bardique` du personnage (anciennes sauvegardes :
vide). Décisions de l'auteur appliquées : bouton seulement si la fiche possède un dé, pas de nom du barde,
bouton « Recevoir » à côté du point d'inspiration, variantes de collège dès le départ.

- Recevoir : dé d6 → d12, collège (sans variante, Vaillance, Éloquence, Création — Charisme du barde demandé).
- Effet « Inspiration bardique » dans la barre d'états, compte à rebours 100 rounds (2014) ou 600 rounds (2024) ;
  le retirer de la barre fait perdre le dé.
- Fenêtre du d20 : « + Inspiration bardique (dN) » ajoute le dé au total. 2024 : rappel « quand le jet échoue ».
- Vaillance : bouton dans la fenêtre de dégâts, et « Ajouter le dé à la CA » depuis le bouton de l'onglet.
- Éloquence : « Raté quand même : garder le dé » rend l'inspiration.
- Création : deux dés (meilleur gardé) sur un test, note d'explosion de tonnerre sur une attaque, PV temporaires
  (dé + Charisme du barde) sur une sauvegarde.

## 3. Limites connues levées

| Limite (v53) | v54 |
|---|---|
| Magie sauvage n° 58 « Lenteur » non appliquée | `effet_d20` `["lenteur","hate"]` |
| Métamagies n° 64 / 95 / 96 seulement rappelées | coût réel calculé (`surge_metamagic_cost`) ; Sort jumeau 2014 : la baisse porte sur le niveau du sort |
| Effets « jusqu'au prochain repos long » gardés après le repos | retirés par le repos long |
| Outil + compétence (2024) | avantage proposé sur les tests d'outil |
| Fabrication sans or ni temps | paiement des matières et horloge avancée, sur confirmation |
| Arme de pacte à la mort | l'arme invoquée disparaît (3e échec, mort par dégâts, épuisement 6) |
| Déluge : 2d8 ajoutés aux 1d8 contre un géant | deux dégâts conditionnels exclusifs |
| Baguette des merveilles | une tuile, tirage d100 sur la table de la description, sort au DD 15 |
| Distance : armes à distance seulement | armes lancées (choix corps à corps / lancer) et attaques de sort à distance |

## 4. Restent à décider avec l'auteur

- Bonus propres aux instruments (aucune règle officielle).
- Armes lourdes à distance à la Dextérité (règle de la table, 2024) : confirmer.
- Multiclassage 2024 : vérifier la table complète (Canalisation divine Clerc + Paladin).
- Armes qui évoluent (éveillé / exalté) et Dents de Dahlver-Nar.
- Toujours hors périmètre : combat sous l'eau, flanquer, mode de vie, intermède, combat monté.
- Distance de l'arme de pacte (1,50 m pendant 1 minute) : reste à gérer à la main.

## 5. Tests

`tests/test_v54_inspiration.py` (inspiration, écarts AideDD) et `tests/test_v54_limites.py` (limites levées).

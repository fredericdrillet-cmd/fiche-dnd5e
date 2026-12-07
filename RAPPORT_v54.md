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

## 4. Décisions de l'auteur et multiclassage 2024

- Bonus propres aux instruments : **non**.
- Armes lourdes à distance : **Dextérité** < 13 pour une petite créature (déjà en place depuis la v53, test ajouté).
- **Multiclassage 2024 vérifié** sur le texte « En tant que personnage multiclassé » de chaque classe
  (`data/editions/classes_fr.json`) :
  - maîtrises : Guerrier, Paladin, Rôdeur ne donnent plus les armes courantes (toutes les classes 2024 les ont au
    départ), Occultiste : armures légères seulement — ajoutés à `MULTICLASS_PROFS_2024` ;
  - **bug corrigé** : le récapitulatif des maîtrises (et l'alerte « équipement non maîtrisé ») lisait toujours la
    table 2014 (ex. Magicien 2024 → Druide : armures intermédiaires accordées à tort) ;
  - déjà conformes : prérequis, emplacements (Paladin / Rôdeur 2024 arrondis au supérieur), Conduit divin Clerc +
    Paladin (le plus grand nombre d'utilisations, pas de cumul), Attaque supplémentaire non cumulée, Défense sans
    armure de la première classe seulement, compétence / instrument / outils de voleur.
- Toujours hors périmètre : combat sous l'eau, flanquer, mode de vie, intermède, combat monté ; distance de l'arme de
  pacte (1,50 m pendant 1 minute) à gérer à la main.

## 5. Objets qui évoluent, Dents de Dahlver-Nar, disciplines élémentaires

- **Sélecteur d'état** (`core/evolving.py`) pour les 19 objets qui évoluent : Bras des Traîtres et Vestiges de la
  Divergence (Wildemount : Dormant → Éveillé → Exalté) et objets de trésor de Fizban (Endormi → Agité → Éveillé →
  Ascendant). L'état se choisit à l'ajout, puis par clic droit dans l'inventaire (« 🌟 État de l'objet »). Les
  états sont cumulatifs : le bonus de l'arme (+1 → +3) ou de CA de l'armure suit l'état, et seules les capacités des
  états atteints donnent des tuiles, des dégâts au toucher et des effets passifs. L'état est affiché dans le nom
  (« Grovelthrash (Marteau de guerre) · Éveillé »).
- Arme de base des objets importés lue dans leur sous-type (Grovelthrash : marteau de guerre ; Volonté de la Serre :
  pic de guerre), au lieu de toute la liste des armes.
- **Dents de Dahlver-Nar retirées** du catalogue (décision de l'auteur) ; une ancienne sauvegarde qui les contient
  s'ouvre normalement, l'objet disparaît.
- Limite : les dégâts supplémentaires « du type du souffle du dragon » (Fizban) restent à ajouter à la main (le
  type dépend du dragon).
- **Disciplines élémentaires** (Moine, Voie des Quatre Éléments) : choisies dans l'assistant de montée de niveau
  (niveaux 3, 6, 11, 17) ou dans Options ; chacune a sa tuile (coût en ki, ki supplémentaire jusqu'au maximum).
  v54 : quand on en apprend une nouvelle, on peut aussi en remplacer une ancienne (règle du Manuel des joueurs).

## 6. Espèces relues avec Monstres du Multivers et Theros

Texte fourni par l'auteur (MotM : 33 espèces, Theros : Léonin), comparé trait par trait (dés, distances, vitesses,
vision, résistances, sorts et niveaux, utilisations, maîtrises) aux espèces de la fiche. Presque tout concorde.
Corrections au chargement (`core/race_fixes.py`, `data/` non réécrit) :

- **Aasimar de MotM ajouté** pour les fiches 2014 (« Aasimar (Multivers) ») : une fiche 2014 ne voyait que les trois
  Aasimar de Volo ; l'« Aasimar » de la base est celui de 2024. Révélation choisie au niveau 3 (Linceul nécrotique,
  Consumation radieuse, Âme radieuse) ; tuiles Mains guérisseuses et Révélation céleste, Lumière.
- **Gobelours** : Attaque surprise n'est plus limitée à une fois par combat (règle de Volo, pas de MotM).
- **Centaure** : Morphologie équine compte pour pousser ou tirer, pas pour soulever.
- **Elfe des mers** : +2/+1 ou +1/+1/+1 et Commun + une langue au choix (comme les autres espèces de MotM) ; Ami de la
  mer : Bêtes ayant une vitesse de nage (pas les Élémentaires ni les Créatures monstrueuses, qui sont pour le Triton).
- **Genasi de terre** : Passage sans trace au niveau 5 (il se débloquait au niveau 3) ; Marche sur la terre vaut pour
  tout terrain difficile au sol, pas seulement de terre ou de pierre.

## 7. Premier lancement : choix de l'édition

- Sans dernière fiche à rouvrir, le choix de l'édition puis l'assistant de création s'ouvrent **avant** la fenêtre
  principale (`ui/main_window.py`) ; elle s'affiche ensuite, avec le personnage créé ou la fiche vierge si l'on annule.
  Fenêtres sans parent dans ce cas (bouton dans la barre des tâches), sans voile flou (`run_creation`).
- `ui/rules_dialog.py` : `EditionChoiceDialog` remplace la question oui/non. Chiffres calculés par
  `core/edition_overview.py` avec les mêmes filtres que l'assistant : 2014 = 13 classes (Artificier compris,
  7 à 16 sous-classes), 92 espèces, 119 historiques, 138 dons, 519 sorts ; 2024 = 12 classes à 4 sous-classes,
  10 espèces, 16 historiques, 75 dons, 391 sorts.

## 8. Fenêtre des dés : sorts à jet de sauvegarde et réserve de PV

- `DamageSpec.save` (`core/dice.py`) : `{dd, carac, succes}` posé par `spell_resolution` sur les dégâts d'un sort à
  JS. `save_banner()` donne « DD 14 — jet de sauvegarde de Dextérité » (en tête de la fenêtre, couleur d'accent) ;
  `save_outcomes()` donne les dégâts sur un échec et sur une réussite (moitié arrondie à l'inférieur : 27 → 13).
  Mis à jour après Torrent arcanique ou inspiration bardique. Aussi pour le lien « 🎲 dégâts » de l'onglet Magie.
- Sommeil 2014 : 5d8 + 2d8 par niveau d'emplacement au-delà du 1er ; Couleurs dansantes : 6d10 + 2d10 (vérifié).
  La fenêtre explique l'ordre croissant des PV actuels et les créatures non affectées (morts-vivants et immunisés
  contre le charme ; inconscients et aveugles). Hauteur recalculée pour que les textes repliés ne chevauchent rien.
- Couverture vérifiée sur toute la base : 216 sorts à JS avec des dés passent par cette fenêtre (test
  `CoverageTests`) ; les 155 sorts à JS sans dégâts (Immobilisation de personne…) affichent le DD dans la fenêtre
  « Jet de sauvegarde » du lancement. Règle de réussite corrigée au chargement (`core/spell_fixes.py`,
  `SAVE_RULES`) : Force fantasmagorique et Malédiction (aucun dégât), Toile d'araignée et Vide vorace (dégâts
  indépendants du jet), Châtiment du ban 2024 (dégâts complets) — « moitié » par défaut était faux.
- Couteau de glace (2014 et 2024) : l'explosion (2d6 froid, JS de Dextérité, touché ou non, +1d6 par niveau) est
  lancée après l'attaque ; en 2024, le surclassement n'augmente plus les dégâts perforants.

## 9. Capacités de classe et de sous-classe à jet de sauvegarde

Toutes les classes et sous-classes (2014 et 2024) relues : chaque capacité qui impose un JS à une cible donne
maintenant le DD (calculé sur la bonne caractéristique du personnage, avec son calcul), l'effet d'un échec et
l'effet d'une réussite.

- Registre unique `core/save_effects.py` : 120 entrées de tuiles (dont variantes `@2024`), 24 actions (Renvoi
  des morts-vivants, Étincelle divine, Frappe rusée 2024, runes du Chevalier runique, tirs de l'Archer arcanique,
  manœuvres Attaque menaçante / repoussante, Croc-en-jambe, Désarmement, Provocation, Frappe étourdissante,
  Déchirer l'esprit), 20 options de Conduit divin, 6 effets au toucher. Règle des dégâts : moitié, aucun,
  toujours (le jet n'évite que l'effet), « réussite » (Paume vibratoire : un échec fait tomber à 0 PV) ou effets
  seuls. `Engine.action_save()` construit `{dd, carac, succes, echec, reussite, calcul, source}`.
- Codes de DD : caractéristique (8 + maîtrise + mod.), `SORT` (DD des sorts de la classe), `MANOEUVRE`
  (Force ou Dextérité, la meilleure). Corrections par édition : Présence intimidante 2024 sur la Force (2014 :
  Charisme, immunité 24 h sur une réussite) ; Échappatoire brumeuse, Combattant clairvoyant, Foulée des fées et
  Majesté souveraine 2024 avec leurs nouveaux effets.
- Ajouts : Étincelle divine (Clerc 2024, dégâts ou soins), Brûlure des morts-vivants (Renvoi 2024, niveau 5),
  Tempête déchaînée (Désert, Mer, Toundra — trois tuiles), JS déclaré pour Ange de la vengeance, Essaim et Lien
  élémentaire ; Radiance de l'aube lance ses dés (2d10 + niveau de clerc) ; les options de Conduit divin du
  Parjure et du Serment de la Couronne sont séparées (elles n'apparaissaient que sous « Conduit divin »).
- Au toucher (fenêtre « Quand vous touchez ») : Frappe étourdissante 2014 et 2024 (une fois par tour en 2024),
  Technique de la paume (renverser / repousser / pas de réaction, une seule par coup), Coup meurtrier 2014 /
  Frappe mortelle 2024, manœuvres. Le JS s'affiche dans la fenêtre des dés, ou dans une fenêtre d'information si
  plusieurs effets sont choisis.
- Interface : capacité avec des dés → la fenêtre des dés affiche « Croc-en-jambe : DD 14 — jet de sauvegarde de
  Force (DD : 8 + maîtrise + mod. de Force ou de Dextérité) » puis « Échec : 9 dégâts — à terre » / « Réussite :
  9 dégâts… ». Sans dés (ou dégâts fixes) → fenêtre « Jet de sauvegarde — DD 14 » avec les deux effets.
- Hors du registre (pas de JS imposé à une cible par le personnage, ou résolu ailleurs) : Grain de potentiel
  (inspiration d'un allié), tables des Récits d'outre-tombe, Parmi les morts (passif), modes de la Main de Bigby
  (sort).

## 10. Sorts de convocation : la créature rejoint l'onglet Familiers / Invocations

Avant : lancer Appel de familier, Animation des morts ou une Convocation dépensait l'emplacement, sans rien ajouter
à la ménagerie (il fallait le faire à la main). Maintenant, après le lancement, une fenêtre propose les créatures du
sort (liens `summon_info` de `data/Familiers_Invocations.json`), puis le nombre, et les ajoute à l'onglet.

- `Engine.summon_options(sort, niveau)` / `summon_cast()` (`core/companions.py`). Nombre « jusqu'à » selon
  l'emplacement : Animation des morts (1 + 2 par niveau au-delà du 3e), Création de mort-vivant (goules, blêmes,
  nécrophages, momies selon le niveau), Invocation d'animaux / d'élémentaires mineurs / d'êtres des bois (selon le
  FP, ×2, ×3, ×4 aux niveaux supérieurs). Les Convocations (Tasha) prennent le niveau de l'emplacement pour leur
  fiche (PV, CA, attaques).
- Formes du Pacte de la chaîne seulement avec ce pacte ; variantes « accord du MJ » signalées. Appel de destrier
  (2014) : cheval de guerre, poney, chameau, mâtin, élan. Noms de sorts différents des sources rapprochés (Convocation
  de rejeton d'ombre, d'artificiel, Invocation d'êtres sylvestres).
- Un nouvel Appel de familier remplace l'ancien familier ; une Convocation relancée remplace sa créature ; quand la
  concentration est rompue, les créatures de ce sort disparaissent de l'onglet. Animation des morts s'accumule.
- 2024 : Invocation d'animaux, d'élémentaires mineurs, d'êtres sylvestres, de fée et d'élémentaire n'appellent
  plus de créatures (esprit ou zone d'effet) ; rien n'est proposé. Appel de destrier 2024 (destrier d'outre-monde)
  n'a pas encore de profil dans la base.
- Compagnon sauvage (Druide) : la tuile propose aussi le familier.
- Créatures manquantes importées du bestiaire SRD 5.1 (CC BY 4.0) du projet GrimoireMJ
  (`tools/import_invocations_srd.py CHEMIN/data/srd/monstres.json`, `--check`) dans un fichier ajouté,
  `data/Invocations_SRD.json`, fusionné au chargement (aucun fichier existant réécrit) : 41 créatures (bêtes de FP
  1/4 à 2 pour Invocation d'animaux, fées, azer, magmatique, xorn, couatl, pégase, licorne, dretch, élan, griffon,
  rhinocéros…) et 10 liens vers des créatures existantes (montures, quasit, lutin, loup sanguinaire, tigre à dents
  de sabre). Sorts désormais couverts en plus : Invocation de céleste (licorne au niveau 9), Appel de destrier
  supérieur, Convocation de démons mineurs ; Appel de destrier gagne l'élan.
- Fiches écrites à la main (`data/Invocations_Manuelles.json`, clé `entites_manuelles`, chargée comme le SRD) :
  - Appel de destrier 2024 : destrier d'outre-monde céleste / fée / fiélon (CA 10 + niveau, PV 5 + 10 × niveau,
    Coup d'outre-monde 1d8 + niveau, action bonus propre à chaque lien) ; la version 2014 garde ses montures
    (sources marquées `"edition": 2024` filtrées selon l'édition de la fiche) ;
  - Convocation de démon majeur : barlgura et démon des ombres ;
  - Appel infernal : sort ajouté à la base au chargement (Magicien, Occultiste ; Xanathar), diables de FP ≤ 6
    existants plus le diablotin.
- Serviteurs morts-vivants (Nécromancien 2014, niveau 6) : Animation des morts anime une créature de plus ; les
  morts-vivants d'Animation des morts / Création de mort-vivant gagnent le niveau de magicien en PV max et le bonus
  de maîtrise aux dégâts de leurs attaques d'arme (rappel dans les traits de la fiche).

- Compagnon du rôdeur (Maître des bêtes 2014) : choisi à la montée de niveau 3 (option `compagnon_rodeur` :
  bête de FP 1/4 ou moins et de taille moyenne ou inférieure, ou bête primitive de Tasha si les options de Tasha
  s'appliquent), puis ajouté d'office à l'onglet Familiers / Invocations. La fiche de base n'est pas modifiée : la
  fiche calculée ajoute le bonus de maîtrise à la CA, aux attaques, aux dégâts, aux sauvegardes et compétences
  maîtrisées, prend PV max = max(PV normaux, 4 × niveau de rôdeur), et ajoute Entraînement exceptionnel (7), Fureur
  bestiale (11, deux attaques) et Partage des sorts (15). Les PV actuels suivent la hausse du maximum à chaque
  montée de niveau. En partie, l'ordre d'attaque prend votre action (action bonus pour le compagnon primal). Une
  ancienne fiche qui avait déjà ajouté une seule bête possible la garde comme compagnon.

- Bloc « Créatures » de l'onglet En partie (`ui/creature_bar.py`, moteur `creature_rows()` dans
  `core/companions.py`), sous les tuiles du personnage et masqué sans créature active :
  - une rangée par créature active ; les créatures d'un même sort sont regroupées (« Loup ×8 ») ;
  - PV de chaque créature modifiables, bouton Dégâts (PV temporaires d'abord) ; une créature de sort disparaît
    à 0 PV, un compagnon reste ;
  - CA, origine et moment d'action : sur votre ordre (compagnon : votre action en 2014, action bonus pour le
    compagnon primal ou 2024 — ses tuiles quittent la grille du personnage et dépensent toujours le coût),
    juste après vous (esprits des Convocations), sa propre initiative (autres) ;
  - attaques : jet animé puis dégâts (critique doublé, JS imposé affiché), ou tout le groupe d'un coup contre
    une CA (résultat groupé) ;
  - « Sauvegarde » : un jet direct, ou un jet par créature du groupe en un clic ; « Tests et compétences » :
    fenêtre des 6 caractéristiques (test, sauvegarde) et des compétences de la créature.

- Artificier : le défenseur d'acier (Forgeur d'armes, niveau 3) est ajouté d'office (Réparation 2d8 + BM) ; le
  serviteur homoncule l'était déjà par son infusion. La tuile Canon occulte demande le type (Lance-flammes, Baliste
  de force, Protecteur) et crée le canon dans le bloc Créatures (CA 18, PV 5 × niveau, 1 heure, disparaît à 0 PV) :
  un seul canon, deux au niveau 15 (le plus ancien disparaît au-delà) ; Canon explosif (niveau 9) : 3d8 ; Protecteur
  1d8 + Int (minimum +1). La tuile ne lance plus de dés à la création : le canon tire par son bloc, en dépensant
  l'action bonus. Corrigé : dégâts du canon 3d8 dès le niveau 9 (et non 15) sur la tuile.

- Audit des capacités de classe qui font apparaître une créature (2014 et 2024). Toutes passent désormais par
  le bloc Créatures :
  - créées par leur tuile (`FEATURE_CREATURES`, `core/companions.py`) : drake du Gardien de drake (essence au
    choix, +1d6 / +2d6 d'essence aux niveaux 7 / 15), spectre maudit (PV temporaires = moitié du niveau
    d'occultiste, obéit sans coûter d'action, disparaît au repos long), chien de mauvais augure (loup sanguinaire,
    PV temporaires = moitié du niveau d'ensorceleur), objet dansant du Collège de la Création (nouvelle fiche :
    PV 10 + 5 × niveau, Coup de force 1d10 + BM), zombi fongique du Cercle des Spores (nouvelle tuile Animation
    fongique, réaction, 1 PV), esprit du feu sauvage (n'est plus permanent : sa tuile le fait apparaître, puis
    lance les flammes de l'apparition) ;
  - d'office : défenseur d'acier, drone de l'Automaturge (nouvelle fiche ; la sous-classe de la communauté ne
    donne pas ses caractéristiques, valeurs indicatives), compagnon du Maître des bêtes ;
  - renforcements : Puissant invocateur (Cercle du Berger 6 : bêtes et fées convoquées +2 PV par dé de vie,
    armes naturelles magiques) ; Créatures fantasmagoriques (Illusionniste 2024 : la tuile lance Convocation de
    bête ou de fée sans emplacement, PV de moitié).
  - Non concernés (pas une créature avec des PV) : écho du Chevalier de l'Écho (ses tuiles), tentacule des
    profondeurs, essaim du Gardien de l'essaim, totem spirituel, Cavalcade mécanique, illusion de Duplicité.
  - Sorts lancés gratuitement par une capacité 2024 (Renforts féeriques, Compagnon draconique, Asservissement) :
    le sort lancé depuis l'onglet Magie appelle sa créature comme tout sort de convocation.

- Durées, monture, groupe (décisions du joueur) :
  - repos long : les créatures temporaires (convocations, canon, objet dansant, esprit du feu sauvage, zombis
    fongiques, chien, spectre) sont désinvoquées et une fenêtre les liste ; familier, destriers, drake et
    compagnons permanents restent ; rappel du contrôle de 24 heures des morts-vivants animés (qui restent) ;
  - Fin du combat et repos court : une fenêtre propose de retirer les créatures temporaires (une case chacune) ;
  - familier : pas d'attaque, sauf Pacte de la chaîne (à la place d'une de vos attaques, sa réaction) ;
  - sauvegarde de groupe : DD facultatif, chaque créature marquée réussite / échec ;
  - Automaturge : deuxième drone d'office au niveau 9 (Réseau maillé) ;
  - combat monté : bouton En selle sur les montures, les créatures d'Appel de destrier (supérieur) et le drake
    (niveau 7+), une seule monture à la fois ; contrôlée (par défaut : Foncer, Se désengager, Esquiver, ses
    attaques masquées) ou indépendante (garde ses attaques) ; monter ou descendre coûte la moitié de votre
    vitesse (1,5 m pour le Cavalier) ; en selle, la vitesse du tour est celle de la monture, tuile Descendre de
    selle, rappels du Cavalier (Né en selle) et du don Combattant monté.

## 11. Montée 1 → 20 de toutes les classes et sous-classes (lot 1 de la vérification)

Balayage de chaque classe et de chaque sous-classe, 2014 et 2024, à tous les niveaux de 1 à 20 (environ 4 800
fiches) : aucun plantage (PV, emplacements, compteurs, choix, tuiles, créatures), bonus de maîtrise et
emplacements conformes aux tables du Manuel des Joueurs (incantateurs complets, demi-incantateurs 2014 et 2024,
Artificier, Chevalier occulte et Arnaqueur arcanique). Sorts connus 2014 et sorts préparés 2024, compteurs
(rages, ki / concentration, points de sorcellerie, Formes sauvages, Second souffle, Conduit divin), niveaux
d'amélioration de caractéristiques (Guerrier 6 et 14, Roublard 10) et choix de l'assistant à chaque niveau
relus : conformes. Corrections :

- tuiles 2014 qui apparaissaient sur une fiche 2024 : Sérénité, Corps vide, Projection astrale (corps vide),
  Âme diamantée (le Moine 2024 a Survivant discipliné), Conscience primitive, Disparition, Camouflage
  (Rôdeur), Restauration de sorcellerie (Ensorceleur 2024 : Restauration d'ensorceleur au niveau 5), Contact
  purifiant (Paladin 2024 : Contact restaurateur) ;
- Paladin 2014 : la tuile « Toucher purifiant » faisait doublon avec « Contact purifiant » — retirée ;
- Rôdeur 2024 : deux compteurs pour Marque du chasseur sans emplacement — il n'en reste qu'un (celui de la
  tuile) ;
- option de Tasha qui remplace une aptitude (Voile de la nature, Conscience primordiale…) : la tuile de
  l'aptitude remplacée disparaît ;
- assistant de montée de niveau : deux choix en attente de même libellé (Champion 2014 au niveau 10 sans avoir
  choisi son premier style) n'en montraient qu'un.

## 12. Anciennes sauvegardes (lot 2 de la vérification)

912 fiches produites par les moteurs des versions 9, 51, 52 et 53 (code tiré de l'historique git ; les versions
10 à 50 n'y figurent pas) : toutes les classes, trois sous-classes chacune, niveaux 1, 3, 11 et 20, une
multiclasse par classe, options de classe, sorts, équipement ; 2014 et 2024 pour les v52 et v53. Rechargées avec
le moteur actuel : aucun plantage, rien de perdu (espèce, classes, sous-classes, sorts, équipement, options), tous
les noms retrouvés, aller-retour de sauvegarde identique ; PV, maîtrise, emplacements et modificateurs
inchangés. Seule la CA bouge, à la hausse, pour les espèces à armure naturelle (ajoutée en v53) et le Forgelier.

Corrigé : le Féral (Changeforme) gardait en permanence le +1 à la CA de la forme Peau de bête ; il n'est plus
compté hors métamorphose (règle générale : un trait d'espèce dont le texte décrit une activation ne donne pas de
bonus de CA permanent). La forme de métamorphose se choisit maintenant dans l'onglet Race (Peau de bête, Longues
dents, Pas rapides, Chasse sauvage) ; la tuile Métamorphose active son effet pour la durée (Peau de bête : +1 à la
CA et 2 × maîtrise + 1d6 PV temporaires lancés ; Pas rapides : +3 m) et un second clic y met fin. La morsure de
Longues dents n'est utilisable que pendant la métamorphose.

Même traitement pour les autres transformations d'espèce : la tuile active un effet (états actifs, durée en
rounds, bonus appliqués) et un second clic y met fin, sans coût.
- Aasimar (2024) : Révélation céleste — la forme se choisit à chaque transformation (liste sur la ligne de
  l'action ou fenêtre de choix) : Ailes célestes (vol égal à la vitesse), Rayonnement intérieur, Linceul
  nécrotique ; rappel des dégâts supplémentaires une fois par tour.
- Aasimar (Multivers) : la révélation se choisit une fois pour toutes dans l'onglet Race.
- Aasimar 2014 : Âme radieuse (vol 9 m), Consomption radiante, Voile nécrotique.
- Goliath (2024) : Forme de géant (avantage aux tests de Force, +3 m) ; Kitsune : Forme hybride (avantage en
  Tromperie et Persuasion) ; Drakéide chromatique : Protection chromatique ; Nain (2024) : Connaissance de la
  pierre (perception des vibrations 18 m), ces deux derniers en rappel.

Échantillon gardé dans `tests/anciennes_sauvegardes/` (92 fiches, valeurs calculées à l'époque) et rejoué par
`tests/test_v54_anciennes_sauvegardes.py`.

## 13. Dons (lot 3 de la vérification)

- **Textes officiels** : les dons 2014 de la base (résumés d'une ligne) prennent le texte officiel de
  `data/editions/dons_fr.json` au chargement (`data/*.json` n'est pas réécrit). Les 14 textes coupés après « : »
  (dons des géants, Dragonlance, Lame revenante) reçoivent la liste de leurs bénéfices. Aucun effet calculé ne
  change (comparaison don par don avant / après).
- **Doublons** : Résistant (= Résilient), Maîtrise des armures légères / intermédiaires / lourdes (= Protection
  légère / intermédiaire / lourde) et Agilité des courts-sur-pattes (= Trapu mais agile) ne sont plus proposés,
  sauf sur une fiche qui les a déjà.
- **Augmentation de caractéristique lue dans le texte** quand les données n'en donnent pas (« votre valeur de X ou
  de Y augmente de 1 ») : Cuir de dragon, Deuxième chance, Effacement, Flammes de Phlégéthos, Fureur orc, Peur du
  dragon, Précision elfique, Trapu mais agile, Téléportation féerique, Vigueur naine n'accordaient pas leur +1.
- **Effets ajoutés** (`core/feat_effects.py`, registre `REG`) :
  - Trapu mais agile : +1,5 m et Acrobaties ou Athlétisme ; Constitution infernale : résistance froid et poison ;
    Prodige : compétence, outil et expertise au choix ;
  - Deuxième chance, Effacement, Fureur orc : tuile et compteur (1 / repos court) ;
  - dons des géants (pierres, feu, givre, tempêtes, nuages) : pouvoir utilisable « bonus de maîtrise » fois par
    repos long, DD affiché (8 + maîtrise + caractéristique augmentée par le don), résistances de feu / froid,
    vision dans le noir 18 m (ou +18 m) de l'Adresse du géant des pierres ;
  - Chevaliers de Solamnie (Épée, Couronne, Rose), Don des dragons chromatiques (deux pouvoirs), diamantins,
    métalliques (Soins gratuit + Ailes protectrices) ;
  - sorts : Magie des elfes sylvestres, Magie svirfneblin, Favorisé des dieux (liste selon l'alignement), Initié
    de Strixhaven (collège → tours de magie et sort de niveau 1 de sa table), Initié de la Haute Sorcellerie
    (lune → sorts de sa table), Adeptes des Robes blanches / noires / rouges (sort de niveau 2 de leurs écoles,
    caractéristique d'incantation de l'Initié de la Haute Sorcellerie, Équilibre magique) ;
  - Magie rituelle (2024) : autant de sorts de rituel de niveau 1 que le bonus de maîtrise, toujours préparés, et
    Rituel rapide (1 / repos long).
- Linguiste comptait déjà ses trois langues au choix ; Cuir de dragon sa CA de 13 + Dex.
- **Dons non officiels** : 35 dons 2014 de la base n'existent dans aucun livre (source citée erronée : Agent
  secret, Audacieux, Maître des bêtes, Perceptif, Vigueur surhumaine…). Ils ne sont proposés qu'en mode libre,
  avec la mention « don non officiel » dans l'info-bulle ; une fiche qui en a déjà un le garde.
- Initié de la Haute Sorcellerie : ses deux sorts de niveau 1 se lancent une fois sans emplacement par repos long
  (comme le livre anglais ; le texte français de la base ne le dit pas).
- Restent décrits sans calcul : les effets situationnels (Sentinelle, Athlète, Combattant monté…).

`tests/test_v54_dons.py`.

## 14. Historiques (lot 4 de la vérification)

Comparés au jeu de référence (`data/editions/historiques_fr.json`) et à la table du Manuel des Joueurs 2024.
Corrections faites au chargement (`data/*.json` n'est pas réécrit) :
- « Duperie » reconnue comme Tromperie : le Charlatan (2014 et 2024), le Joueur et le Grinner n'avaient qu'une
  compétence sur deux.
- Variantes officielles complètes : Gladiateur, Marchand de guilde, Chevalier et Espion reprennent compétences,
  outils, langues, équipement, or et aptitude de leur historique parent (Gladiateur n'avait aucune compétence ;
  les quatre avaient 0 po).
- Guide (2024) : outils séparés de l'équipement, 3 po (et non 0).
- Compétences au choix : Hanté (deux parmi Arcanes, Investigation, Religion, Survie ; la base imposait Arcanes et
  Survie), Enquêteur (deux parmi trois), Agent de faction (Perspicacité + une compétence d'Intelligence, de
  Sagesse ou de Charisme). Le choix apparaît avec les autres choix et compte dans les choix manquants ; une
  ancienne fiche Hanté garde ses deux compétences, devenues son choix.
- Historiques 2014 officiels de la base : texte et aptitude officiels (Refuge des fidèles…) ; Sauvageon : une
  langue au choix (manquait) ; « Commun » en trop retiré (Artiste, Charlatan, Pirate).
- Don d'origine 2024 « Initié à la magie (clerc / druide / magicien) » : la liste est celle de l'historique
  (Acolyte, Guide, Sage) au lieu d'un choix libre.
- Les 16 historiques 2024 correspondent à la table du Manuel (compétences, caractéristiques, don, or).
- 66 historiques 2014 de la base n'existent dans aucun livre (Bâtard, Idiot du village, Sang bleu…) : gardés
  partout (choix confirmé), avec la mention « Non officiel » dans l'info-bulle.

`tests/test_v54_historiques.py`.

## 15. Multiclassage (lot 5 de la vérification)

Balayage de combinaisons 2014 et 2024 comparées au Manuel des Joueurs :
- Emplacements combinés justes : demi-incantateurs arrondis à l'inférieur en 2014 et au supérieur en 2024,
  artificier arrondi au supérieur, classe sans sorts à son niveau ignorée (Paladin 3 / Rôdeur 1 garde la table du
  paladin), Magie des pactes à part.
- Sorts connus, préparés, tours de magie et niveau de sort maximal calculés par classe ; les tours de magie
  progressent au niveau du personnage.
- PV (premier niveau au maximum pour la première classe seulement), sauvegardes de la première classe, maîtrises
  de multiclassage selon l'édition de chaque classe, prérequis, compétence ou instrument au choix : justes.
- Attaque supplémentaire, Défense sans armure (celle de la première classe) et Conduit divin (le meilleur nombre
  d'utilisations, sans cumul) ne se cumulent pas.
- Correction : la liste des maîtrises d'armures et d'armes ne répète plus une maîtrise donnée par deux classes et
  n'affiche plus « Aucune » (magicien, moine) quand une autre classe en apporte.

`tests/test_v54_multiclasse.py`.

## 16. États du personnage (lot 6 de la vérification)

Les 15 états et l'épuisement comparés aux règles 2014 et 2024 (avantage, désavantage, échec automatique aux JS,
vitesse, initiative 2024, concentration rompue, résistances, épuisement −2 par niveau en 2024, un niveau retiré
au repos long) : justes. Corrections :
- Étourdi 2024 : désavantage à l'initiative (l'état inclut Neutralisé), comme Paralysé ou Inconscient.
- Inconscient ajouté à la main : À terre est ajouté avec lui (c'était déjà le cas en tombant à 0 PV).
- Pétrifié : immunité à l'état Empoisonné (et à la maladie) ; un état Empoisonné présent est retiré.
- Neutralisé, Étourdi, Paralysé, Inconscient, Pétrifié : les tuiles d'action, d'action bonus et de réaction sont
  grisées (« ni action, ni action bonus, ni réaction »), les réactions défensives (Bouclier, Parade…) ne sont plus
  proposées quand on est touché et la Chute ralentie ne s'applique pas. Les tuiles gratuites restent.

Restent indicatifs (rappel dans l'info-bulle, pas de calcul) : échec aux tests liés à la vue ou à l'ouïe, désavantage
d'Effrayé seulement si la source est visible, avantage des attaques contre vous.

`tests/test_v54_etats.py`.

## 17. Vitesses spéciales des espèces (lot 7 de la vérification)

Vitesses de vol, de nage et d'escalade (et de marche) de toutes les espèces 2014 et 2024 comparées au jeu de
référence : justes pour l'Aarakocra, l'Owlin, la Fée, le Dhampir, le Tabaxi, le Hadozi, le Grung, le Triton, l'Elfe
des mers, le Génasi de l'eau, l'Homme-lézard, le Locathah, le Giff et l'Hybride Simic (selon l'amélioration).
Corrections :
- Drakéide diamantin : vitesse de marche de 9 m (l'import lisait « 1 minute » du Vol gemme et donnait 1 m).
- Vol interdit en armure : Aarakocra, Owlin et Fée ne volent plus en armure intermédiaire ou lourde.
- Tieffelin de la Côte des Épées (« Tieffelin féral ») : choix de la variante (Héritage infernal par défaut,
  Langue du diable, Feu infernal, Ailé). La fiche recevait jusqu'ici les sorts des quatre variantes et le vol ;
  Ailé donne le vol (9 m, sauf en armure lourde) sans sort. Une ancienne fiche garde l'Héritage infernal.
- Vols temporaires : la tuile Vol draconique (Drakéide 2024, niveau 5, 10 minutes) et Vol gemme (Drakéide
  diamantin, niveau 5, 1 minute) active un effet qui donne la vitesse de vol ; le Vol draconique cesse si l'on
  est neutralisé.

`tests/test_v54_vitesses.py`.

## 18. Retours : sorts à la montée de niveau, compétences à la création

- Montée de niveau : l'étape « Nouveaux sorts » se cochait dès les tours de magie choisis, car les sorts à
  préparer (tous les lanceurs 2024, Clerc, Druide, Paladin 2014) ne comptaient pas, et un manque déjà présent avant
  le niveau était ignoré. Désormais, tous les sorts de la classe montée — tours de magie, sorts connus, grimoire,
  sorts à préparer — doivent être faits avant de confirmer. Un bandeau rappelle ce qui reste (« Sorts de niveau
  1+ : 2 sorts à préparer »), et les onglets portent ⚠ ou ✔.
- Création niveau 1 (balayage de toutes les classes × espèces × historiques à compétences) : une compétence
  déjà accordée par un don (Doué), un choix d'espèce ou d'historique ou une aptitude pouvait être recochée comme
  choix de classe et comptait — un choix perdu sans avertissement. Elle ne compte plus, et l'onglet Compétences
  refuse ce clic avec un message. Le don Doué (et les dons à compétence) ne propose plus une compétence déjà
  maîtrisée (Escamotage du Charlatan).

`tests/test_v54_sorts_niveau.py`.

## 19. Rituels, état « En combat » et bilan de combat (bloc A de la vérification)

- **État « En combat » visible.** Une bascule en haut des tuiles d'En partie : « ☮ Hors combat » (cliquer lance
  l'initiative, ce qui démarre le combat) ou « ⚔ En combat — round N » (cliquer = 🏁 Fin du combat). Lancer
  l'initiative ou « ▶ Début de mon tour » démarre aussi le combat. Un badge « ⚔ En combat » reste dans la barre
  d'état sur tous les onglets (clic : En partie). Les tuiles restent utilisables hors combat.
- **Repos.** Un repos court ou long pendant un combat demande d'abord « Le combat est-il terminé ? » ; « Terminer le
  combat et me reposer » affiche le bilan puis lance le repos. Le moteur termine aussi le combat au repos.
- **Bilan de fin de combat.** Une fenêtre résume PV au début et à la fin, dégâts et soins reçus, jets d'attaque
  (dont critiques), dégâts et soins lancés, sorts lancés et ressources dépensées, puis le déroulé chronologique :
  initiative, rounds, jets (historique des lancers) et événements du journal depuis le début du combat. Bouton
  « 📋 Copier » (texte brut). Journal et lancers portent désormais un horodatage précis et strictement croissant.
- **Rituels** (`core/rituals.py`). Qui peut : en 2014, Magicien (grimoire, même non préparé), Clerc, Druide,
  Artificier (préparé), Barde (connu) ; en 2024, tout lanceur dont le sort est préparé, et le Magicien depuis son
  grimoire. Hors combat, lancer un sort rituel (onglet Magie ou tuile) demande « En rituel (+10 minutes, sans
  emplacement) » ou « Avec un emplacement » ; sans emplacement libre, seul le rituel est proposé (la tuile reste
  active). En combat, pas de question : le sort utilise un emplacement. Lancé en rituel : niveau de base, effets et
  concentration normaux, « (rituel) » dans le journal. Grimoire éveillé (Ordre des scribes) : rituel au temps
  d'incantation normal, aussi en combat si l'incantation tient en un round.
- **Rituels seulement.** Les rituels non préparés du grimoire restent visibles avec le filtre « Sorts préparés
  seulement », marqués « 📖 rituel seulement » ; eux et les rituels du Livre des secrets anciens sont impossibles en
  combat.
- **Sorts longs.** En combat, un sort dont l'incantation dépasse un round (1 minute, 10 minutes, 1 heure…) est
  refusé avec un message, rituel ou non.
- **Sorts non préparés.** Une classe qui prépare ses sorts ne peut plus lancer un sort non préparé (message) ; les
  sorts toujours préparés (domaine, serment…) et les lanceurs à sorts connus ne sont pas concernés.
- Correction : le journal écrivait « emplacement de niveau slot:1 » ; il écrit le niveau réel (ou « emplacement de
  Pacte »).

`tests/test_v54_rituels.py`.

## 20. CA, attaques et surclassement des sorts (bloc A de la vérification)

- **CA** : audit des calculs de CA de toutes les classes et sous-classes. Seul écart corrigé : la Résistance
  draconique de l'Ensorceleur 2024 vaut 10 + Dextérité + Charisme (2014 : Résilience draconique, 13 + Dextérité).
- **Moine** : le dé d'Arts martiaux remplace le dé d'une arme de moine plus petit (dague 1d4 → 1d6 au niveau 5),
  y compris à deux mains et pour une arme polyvalente ; en 2024, les armes de guerre légères comptent comme armes
  de moine (cimeterre).
- **Arme lancée** : style de combat Arme de lancer (+2 aux dégâts, seulement quand l'arme est lancée) ; la rage
  2014 ne s'applique pas à une arme lancée (attaque à distance), la rage 2024 si (attaque utilisant la Force).
- **Surclassement** : sorts 2014 sans règle de surclassement dans les données — règle déduite du texte quand le dé
  correspond aux dégâts de base (Grêle d'épines, Gravité amplifiée…) ; sorts 2024 « augmentent de XdY pour chaque
  niveau / tous les deux niveaux » lus correctement (Lame de feu 2024 : +1d6 par niveau, Main de Bigby : premier
  dé du texte) ; modificateur de caractéristique ajouté quand le texte 2024 le dit.

## 21. Armes lancées

- **Deux tuiles** pour une arme de corps à corps dotée de la propriété « lancer » (dague, hachette, javeline,
  lance, marteau léger, trident) : « ⚔ Attaque » au corps à corps et « 🎯 Lancer — Dague (×N) » (attaque à
  distance : question de distance, style Arme de lancer, rage selon l'édition). Plus de question « corps à corps ou
  lancer ? ». Fléchette et filet : la tuile d'arme à distance est elle-même un lancer. L'arme de la main secondaire
  a aussi sa tuile de lancer (action bonus).
- **L'arme quitte la main** après le jet : un exemplaire est retiré du sac (la quantité compte celui qui est en
  main). S'il en reste un qui n'est pas déjà tenu, il est dégainé et le compteur ×N baisse ; sinon la case est
  marquée « 🎯 lancée — à ramasser » : ses tuiles sont grisées, la main est libre (attaque à mains nues, arme
  polyvalente reprise à deux mains).
- **Ramasser** : tuile « ✋ Ramasser — Dague » (gratuite) ; l'exemplaire revient dans la main restée vide, sinon
  dans le sac. À la fin du combat (et à un repos), toutes les armes lancées sont ramassées ; le bilan l'indique
  (« Dague ×2 ramassées »).
- **Armes qui reviennent** (jamais marquées lancées) : arme de pacte, infusion Arme de retour, arme magique dont la
  description dit qu'elle revient dans la main (Marteau de lancer nain, dont la portée de lancer est lue dans sa
  description).

## 22. Armes improvisées

- **Deux tuiles** toujours présentes (sauf sous forme animale) : « Attaque — Arme improvisée » (dessin de chaise)
  et « Lancer — Objet improvisé » (chaise lancée, portée 6 / 18 m, question de distance). L'objet vient du décor
  (chaise, chope, pied de table…) : rien n'est pris dans le sac, rien à ramasser, les mains équipées ne changent pas.
  Chaque tuile compte comme une attaque de l'action Attaquer (Attaque supplémentaire).
- **Dégâts** : 1d4 + modificateur de Force ; le type (contondant, perforant ou tranchant) est demandé au lancer des
  dégâts. Le style Arme de lancer ne s'applique pas (l'objet n'a pas la propriété « lancer ») ; la rage suit
  l'édition comme pour une arme lancée.
- **Maîtrise** : seulement avec Bagarreur de tavernes (2014 ou 2024), sinon tuile « ⚠ non maîtrisée ».
- **Bagarreur de tavernes 2014** : frappe à mains nues d4 (oubli corrigé) ; après un coup réussi à mains nues ou
  avec une arme improvisée, proposition de lutte en action bonus (test de Force (Athlétisme)) si l'action bonus est
  libre. En 2024, le don ne donne que la maîtrise pour les armes improvisées (relance des 1 et poussée : mains nues).
- Non géré : l'objet qui ressemble à une arme compte comme cette arme — équiper l'arme correspondante.

## 23. Repos, dés de vie, mort et harmonisation (bloc B de la vérification)

- **Dés de vie au repos long (2014)** : la moitié du NOMBRE TOTAL de dés (minimum 1), les plus gros d'abord — un
  Guerrier 1 / Magicien 1 n'en récupère qu'un (avant : la moitié de chaque type, soit deux). 2024 : tous.
- **Dur à cuire (2014)** : le dé de vie compte au moins 2 × modificateur de Constitution (minimum 2), puis
  + Constitution. **Amulette de cicatrisation** : PV des dés de vie doublés.
- **Dégâts massifs à 0 PV** : des dégâts au moins égaux aux PV maximum tuent sur le coup (avant : un échec).
- **État « Stabilisé »** (3 réussites, trousse de soins) : plus de jets contre la mort ; bouton « 🩹 Stabilisé —
  reprendre 1 PV (1d4 h) » qui avance l'horloge. Des dégâts relancent les jets contre la mort (un échec) ; des soins
  réveillent.
- **Repos long à 0 PV** : il faut au moins 1 PV pour en profiter — réveil 1d4 heures plus tard à 1 PV (horloge
  avancée), puis le repos de 8 heures ; message d'explication.
- **Épuisement (2014)** : le repos long ne retire un niveau que si le personnage a mangé et bu — avec la règle de
  survie (Options), sans ration consommée, l'épuisement ne baisse pas. 2024 : toujours un niveau.
- **Harmonisation** : impossible en combat (un repos court d'une heure) ; hors combat, immédiate avec un rappel.
  Limite lue aussi dans le texte « jusqu'à quatre objets magiques ».
- Vérifiés sans écart : paliers d'épuisement 2014 / 2024, 20 et 1 naturels, inspiration 2014 / héroïque 2024,
  recharges « à l'aube » au repos long.

## 24. Spécifique 2024 : bottes d'arme, équipement de départ, sorts de sous-classe (bloc C de la vérification)

- **Noms des bottes** : Enchaînement (Cleave) et Écorchure (Graze) portaient d'anciens noms dans le moteur
  (« Entaille », « Effleurement ») — Écorchure ne s'appliquait jamais sur un raté et Enchaînement n'avait pas de
  rappel. Les données (botte de chaque arme) étaient conformes au Manuel des joueurs 2024.
- **Coup double** : l'attaque de la main secondaire se fait dans l'action Attaquer (tuile « Gratuit »), une fois par
  tour, sans action bonus. Une seule attaque supplémentaire (propriété Légère) par tour ; après un Coup double, le
  don Combattant à deux armes permet encore une attaque en action bonus.
- **Enchaînement** : après un coup réussi au corps à corps, la fiche propose d'attaquer une seconde créature à
  1,50 m (une fois par tour) : jet de toucher, puis dés de l'arme sans le modificateur de caractéristique (sauf
  s'il est négatif). Ouverture, Sape, Poussée, Ralentissement et Renversement (avec son DD) restent des rappels.
- **Équipement de départ 2024** : la fiche 2024 prenait le paquetage et l'or de classe 2014 et mettait des lignes
  « Choisissez A ou B : … » dans le sac. L'étape Équipement propose maintenant l'option de la classe (A / B, A / B / C
  pour le Guerrier) et celle de l'historique (A / B), montants d'or fixes, puis la boutique avec l'or obtenu. Les
  objets « de votre choix » (instrument, jeu, outils d'artisan) se choisissent dans une liste (l'outil maîtrisé en
  tête) ; les précisions sont gardées (« Livre (prières) », « Focaliseur arcanique (cristal) ») et l'objet pèse
  comme l'objet de base ; « parchemin (10 feuilles) » donne 10 parchemins. Noms 2024 rapprochés de la bibliothèque
  (Grande hache → Hache à deux mains, Sac d'exploration souterraine → Sac d'explorateur de donjon…). Le bouton
  « Équipement de l'historique » de l'Inventaire demande A ou B sur une fiche 2024. Les fiches 2014 sont inchangées.
- **Sorts de sous-classe 2024** : les 24 sous-classes à sorts toujours préparés vérifiées contre le Manuel ; seul le
  Cercle de la Lune perdait *Volute stellaire* (« Poussière d'étoile » dans le catalogue) — corrigé.

## 25. Création, suite : langues, doublons, équipement de départ 2014, vêtements (bloc D de la vérification)

- **Langues au choix** : les historiques « Commun, +1 » (27 historiques), « deux langues, dont une exotique », « celle de la tribu… » comptent enfin leurs langues à choisir ; une origine 2024 donne Commun + **deux** langues au choix (au lieu d'une).
- **Bourse de l'historique** : « une bourse contenant 15 po » devient l'objet *Bourse* plus 15 po dans la bourse du personnage (une quarantaine d'historiques ; le Bâtard récupère ses 20 po). Le bouton d'équipement de l'historique suit la même lecture.
- **Reconnaissance des objets** : articles (« Une plume d'écriture »), « ensemble de », « … et une couverture » et synonymes de vêtements (habits courants, uniforme, habits de bonne qualité, tenue de voyage, habit de cérémonie) retrouvent l'objet du catalogue.
- **Maîtrises en double** (Manuel des joueurs, p. 125) : une compétence donnée à la fois par l'espèce et l'historique (Demi-orque soldat : Intimidation, 201 cas en 2014), ou un outil donné par la classe et l'historique (Roublard criminel : outils de voleur), ouvre un choix « Compétence / Outil de remplacement » dans l'onglet Compétences et dans les choix manquants.
- **Équipement de départ 2014 ligne par ligne** : dans l'assistant, chaque ligne « (a) … ou (b) … » de la classe se choisit (13 classes), et les objets génériques (« une arme de guerre », « un instrument ») se précisent dans une liste ; par défaut, la première option.
- **Case Vêtements** du mannequin : à droite (vêtements, ceinture, bottes, deux anneaux), à gauche (tête, amulette, cape ou manteau, armure, gants), armes et instrument sur une rangée du bas. Elle reçoit les vêtements ordinaires du sac (nouveau catalogue : vêtements courants, habits de cérémonie, robe) ou un vêtement magique (robes…), qui remplace alors le vêtement ordinaire.
- **Un vêtement n'est pas une armure** : Défense sans armure (moine, barbare), Armure de mage et Chant de la lame restent actifs avec une robe magique. La *Robe de l'archimage* donne enfin sa CA de base de 15 + Dex sans armure.
- **Objet sur mesure** : nouveau champ « Case » (automatique d'après le nom, tête, amulette, cape, vêtements, gants, ceinture, bottes, anneau, tatouage, aucune).

## 26. Encombrement, compagnons, retour au niveau inférieur (bloc E de la vérification)

- **Surcharge** : au-delà de la capacité de charge (Force × 7,5 kg, doublée par Puissante carrure), la vitesse tombe enfin à 1,50 m ; au-delà du double, à 0. Le détail de la vitesse l'indique.
- **Encombrement détaillé** : nouvelle règle de table « Encombrement détaillé (variante) », désactivée par défaut dans les deux éditions. Active : encombré au-delà de Force × 2,5 kg (vitesse -3 m), lourdement encombré au-delà de Force × 5 kg (vitesse -6 m, désavantage aux tests, jets d'attaque et jets de sauvegarde de Force, Dextérité et Constitution). Désactivée, la jauge ne signale plus ces seuils.
- **Poids des objets magiques** : une arme, une armure ou un bouclier magique pèse comme son objet de base (*Épée longue +1* : 1,5 kg) ; les autres objets prennent le poids connu de leur genre (Sac sans fond 7,5 kg, havresac 2,5 kg, bâton 2 kg, sceptre 1 kg, baguette 0,5 kg, potion 0,25 kg, robe 2 kg, bottes et cape 0,5 kg, livre ou manuel 2,5 kg…), 0 sinon ; un objet sur mesure garde le poids saisi.
- **Convocation de dragon (2024)** : le sort appelle l'*Esprit draconique (2024)* — une seule forme, résistant aux cinq types, CA 14 + niveau du sort, PV 50 + 10 par niveau au-delà du 5, Déchirures (moitié du niveau du sort) et Souffle.
- **Annuler la montée de niveau** : bouton « ↶ Annuler la montée » à côté de « ▲ Niveau supérieur » (après confirmation). La fiche revient exactement à l'état d'avant la montée (classes, sous-classe, améliorations et dons, sorts, compétences, langues, choix, nouveautés, PV maximum) ; l'état de jeu actuel est conservé (inventaire, argent, objets magiques, ressources et emplacements dépensés, effets, journal). Les PV actuels reviennent à leur valeur d'avant si rien n'a été joué depuis, sinon ils sont ramenés au nouveau maximum. Plusieurs montées s'annulent l'une après l'autre (20 au plus) ; un niveau changé à la main en mode libre coupe la pile. Vérifié sur toutes les classes 2014 et plusieurs classes 2024, niveaux 2 à 8 : aucun écart.
- **Tieffelin féral, variante Ailé** : le vol de 9 m apparaît dès le choix (le calcul des effets passifs ne tenait pas compte des choix d'espèce).
- **Export PDF** : encart « Compagnons » en page 2 pour les créatures permanentes (familier, compagnon de rôdeur, destrier, morts-vivants animés) — CA, PV, vitesses, attaques avec bonus et dégâts, traits ; les créatures temporaires restent sur l'écran. Les armes et armures magiques portent leur nom complet (*Épée longue +1*).

## 27. Performances (bloc F de la vérification)

Mesures sur un personnage lourd (niveau 20 en trois classes, 80 sorts, 25 objets magiques, 80 objets) : chargement de la base 0,4 s ; un clic en partie (recalcul complet et onglet « En partie ») 0,09 s ; chaque autre onglet moins de 0,04 s ; première ouverture d'un onglet 0,25 à 0,3 s. Les choix de construction (`build_option_sets`, appelés environ 2000 fois par rafraîchissement) sont désormais mémorisés pendant un lot de rafraîchissement : l'onglet « En partie » passe de 0,059 à 0,035 s. La pile d'annulation des montées de niveau pèse 39 Ko pour 15 montées.

Le démarrage de l'exécutable (décompression du fichier unique à chaque lancement) reste le principal délai ressenti ; le format en un seul `.exe` est conservé par choix (plus pratique à copier que le format dossier).

## 28. Retours de test : outils, fenêtre des dés, passe anti-bugs

- **Fenêtre des dés** : elle plantait à son premier affichage (« erreur inattendue ») — test d'outil (*Matériel de contrefaçon*), initiative du bouton de lancement de combat, et tout autre jet de d20. La hauteur se recalcule maintenant à la largeur réelle pour toutes les fenêtres de jets. L'impression que l'outil lançait le combat venait de ce plantage : un test d'outil ne lance pas le combat.
- **Maîtrises d'outils au choix, limitées** : les textes des historiques sont lus élément par élément (« Un type de jeu au choix », « Deux au choix parmi… », « Véhicules (terrestres) ou véhicules (marins) »…) ; les outils fixes sont maîtrisés directement, les choix deviennent des listes déroulantes avec leur nombre (« Historique : Type de jeu — 0 / 1 »). Même chose pour les espèces (Nain : outils de forgeron, matériel de brasseur ou outils de maçon ; Satyre : un instrument ; Autognome : deux outils ; Forgelier, Humain de la marque de la fabrication : un outil d'artisan ; Vedalken : un outil). Un texte générique (« Choisissez un type d'outils d'artisan ») n'apparaît plus comme un outil maîtrisé. Les choix restants s'affichent dans l'encart, dans « Choix restants » et bloquent l'étape Compétences de l'assistant. La source de chaque outil est indiquée (Classe, Historique, Espèce, Ajouté).
- **Ajout libre d'outils** : seulement en Mode libre ; en Mode guidé, un texte l'indique ; absent de l'assistant de création.
- **Mise en page** : l'encart « Outils et véhicules » passe sous les jets de sauvegarde (plus besoin de défiler) ; dans l'assistant, plus de colonne d20 pour les outils.
- **Passe anti-bugs dans le vrai Qt** (fenêtre hors écran, toutes les fenêtres validées automatiquement) : toutes les tuiles « En partie » de toutes les classes, jusqu'à 8 sous-classes chacune, au niveau 11, en 2014 et en 2024 ; tous les boutons visibles des onglets et 520 clics de cellules de tableaux (sorts, inventaire, compétences, ménagerie…) pour six personnages types. Seule erreur trouvée : celle de la fenêtre des dés, corrigée. Les tests sans affichage (faux PyQt6) ne pouvaient pas la voir : elle ne survenait qu'à l'affichage réel.

## 29. Retours de test : Tieffelin, familiers, vêtements

- **Assistant, étape Race** : les choix d'espèce (variante du Tieffelin, héritage fiélon 2024, lignées…) n'apparaissent plus deux fois — la fiche Race réutilisée par l'assistant n'affiche plus son propre sélecteur.
- **Créatures, onglet En partie** : chaque créature active montre ses attaques (bouton de jet). Un familier d'*Appel de familier* ne peut pas attaquer (2014 comme 2024) : il n'a plus d'attaque, mais ses actions — Aider, Se cacher, Chercher, Interagir / utiliser un objet, Esquiver, Se désengager, Foncer, Transmettre un sort de contact (réaction) — chacune avec son effet en infobulle (Se cacher et Chercher ouvrent ses tests) ; avec le Pacte de la chaîne, il garde aussi son attaque (à la place d'une de vos attaques). Le compagnon du Maître des bêtes (2014 et 2024) attaque, sur votre ordre. L'encart Créatures et la zone « Ce tour-ci » ne peuvent plus être écrasés en hauteur.
- **Vêtements de départ** : tout personnage créé reçoit des Vêtements courants (s'il n'en a pas déjà) et la tenue de son historique, qu'il porte dans la case « Vêtements » du mannequin (`BACKGROUND_CLOTHES` : une tenue cohérente pour chacun des 135 historiques, 2014 et 2024 — Sauvageon et Primitif : tenue de sauvage ; Pirate : tenue de pirate ; Marin : tenue de marin ; Noble : vêtements de noble ; étudiants de Strixhaven : uniforme de leur collège…) ; les vêtements courants et ceux de l'équipement de l'historique (Beaux habits…) restent dans le sac.
- **Vêtements de jeu de rôle** : 144 vêtements sans effet de règle ajoutés au catalogue au chargement (catégorie « Vêtements », nouvelle catégorie du catalogue d'équipement) — condition sociale (guenilles, vêtements en mauvais état, de paysan, de bourgeois, de noble, tenue de cour, de prisonnier…), hors-la-loi (bandit, contrebandier, pirate, espion…), métiers des villes, artisans (un par outil d'artisan ou presque), campagne et nature, mer et voyage, uniformes (sans valeur d'armure), spectacle, religion et savoir, cultures. Tous se portent dans la case Vêtements.
- **Inventaire, encart « Maîtrises d'outils »** : il liste toutes les maîtrises avec leur source ; l'ajout et le retrait ne sont possibles qu'en Mode libre (même règle que l'onglet Carac / Compétences), et il renvoie aux choix restants.

## 30. Passe d'affichage en 1366 × 768

Contrôle en vrai Qt (thème Porte de Baldur, police 14) de tous les onglets de quatre fiches (Magicien 2014, Guerrier 2024, Druide 2014, Occultiste 2014 avec familier) et des huit pages de l'assistant en 2014 et 2024 : textes coupés en largeur ou en hauteur, débordements. Le contrôle repère aussi les pages plus larges que leur zone défilante et les éléments qui sortent de leur encart. Résultat : de 81 défauts à 0 en 1366 × 768, et 0 en 1920 × 1080.

- **En partie** : les tuiles se répartissent selon la largeur (6 à 14 par rangée) ; en 1366, plus de défilement horizontal, ni de dernière tuile ou de bouton « On m'attaque ! » / « Fin du combat » coupés. Le déplacement restant s'affiche en court (« Reste 6 cases (9 m) »), la vitesse dans l'infobulle.
- **Inventaire** : boutons « 🛒 Catalogue », « ✦ Magiques », « ✨ Infusions » ; filtres du sac sur trois rangées ; réglages d'arme sur leur propre ligne (bonus, maîtrise, munition compacte) et compétences d'arme réparties sur plusieurs lignes (nom long abrégé, nom complet en infobulle) ; cases du bas du mannequin (mains, distance, instrument) : icône + nom de l'objet, l'intitulé passe à l'infobulle.
- **Race, Historique, Langues** : la colonne Race défile ; le portrait ne recouvre plus la source et les traits.
- **Assistant** : page Espèce (Tieffelin 2024 : choix d'héritage fiélon écrasés, portrait sur le texte) et page Historique (liste des langues écrasée en 2024) défilent au lieu de se chevaucher ; page Caractéristiques : le compteur « Points dépensés » passe sur la ligne des boutons (il élargissait la page, 3ᵉ colonne de cartes coupée, même en 1920) ; page Classe : libellé « Sous-classe visée » raccourci (explication en infobulle), plus de carte « Ensorceleur » ni de liste de sous-classes coupées ; « Historique Acolyte (2024) (2024) » n'affiche plus l'édition en double.
- **En partie, « À ne pas oublier »** : le texte prend la hauteur dont il a besoin.
- **Classes** : les encarts Points de vie, Ressources, Incantation et Maîtrises — armes et armures défilent au lieu d'être coupés (multiclassage).
- **Caractéristiques** : le badge ⭐ [Principale] / ✦ [Secondaire] prend toute la largeur de la carte ; l'abréviation (FOR, DEX…) n'est plus rognée.
- **Histoire, Portrait** : cadre photo 252 × 336 (3:4) ; boutons et alignement restent dans l'encart.

## 31. Retours de test : 1920 × 1080, « En partie » condensé, dés, objets, mort

Contrôle en vrai Qt en 1920 × 1080 et 1366 × 768 (onglet « En partie », huit pages de l'assistant) : plus aucun texte coupé, aucun débordement, aucun vide inutile.

- **Assistant, page Historique** : le grand vide entre la fiche de l'historique et le résumé disparaît ; les cartes et la colonne fiche + langues se partagent la largeur (5 cartes par rangée en 1920).
- **En partie, bandeau** : Perception, Investigation et Perspicacité passives côte à côte, avant Vision, présentées comme les autres chiffres. En grand écran (1700 px et plus), l'inspiration, « Recevoir une inspiration bardique » et l'épuisement passent à droite de Vision : la 2ᵉ ligne ne sert plus qu'aux jets contre la mort. En 1366, ils restent sur la 2ᵉ ligne, bandeau resserré.
- **En partie, tuiles** : le nombre de tuiles par rangée suit la largeur réelle (onglet moins la colonne de gauche, tuile la plus large) : 17 en 1920 au lieu de 14, 11 en 1366, sans défilement horizontal.
- **En partie, pied de tour** : Début de mon tour, Fin de mon tour, On m'attaque, Environnement et Fin du combat sur une seule ligne sous « Pied de tour » en grand écran (deux lignes en 1366).
- **Début de mon tour** hors combat lance d'abord l'initiative (le combat démarre) ; annuler le jet annule le tour.
- **Outils** : curseur main sur le tableau des outils ; le petit d20 s'éclaire (couleur d'accent) sous la souris, dans les tableaux (compétences, sauvegardes, outils) comme sur les boutons d20.
- **Désavantage** : un désavantage ajouté après la préparation du jet (arme improvisée à longue portée, arc au contact) lance bien deux d20 (`core/dice.sync_mode`, appelé par la fenêtre des dés).
- **Armes à distance** : un arc, une arbalète ou une fronde (arme à distance sans propriété « lancer ») tire des munitions et reste en main : plus de « ramasser l'arme ». Seules les armes lancées (javeline, dague, fléchette…) quittent la main.
- **Tir mobile** : coûte l'action, une fois par repos court ; il ignore le désavantage d'un ennemi au contact.
- **Textes** : « Action d&#x27;arme » (repos court) s'affiche « Action d'arme » ; les libellés qui contiennent une entité HTML passent en texte enrichi, et les textes échappés de la fenêtre des dés et de l'échange de sorts gardent leurs apostrophes.
- **Parchemin de sort** ajouté depuis Inventaire > Objets magiques : le sort est demandé (liste du niveau, édition de la fiche), comme avec le clic droit « Ajouter un parchemin de sort ».
- **Potion de résistance** : le type de dégâts choisi à l'ajout est appliqué quand on la boit (tuile ou inventaire), sans redemander ; tant qu'elle n'est pas bue, elle ne donne aucune résistance.
- **Mort** : mort instantanée (dégâts massifs) ou trois échecs aux jets contre la mort → fenêtre « Personnage mort » (une seule fois ; Ctrl+Z reste possible). Une fiche ouverte déjà morte ne la déclenche pas.
- **Icônes de vêtements** : nouvelle icône de tunique pour les 144 tenues et tous les vêtements du catalogue, avant la recherche par mots-clés (« Tenue d'archéologue » n'a plus l'icône d'un arc).
- **Montures et créatures** : leurs jets (tests, sauvegardes, attaques) n'ont plus les bonus du héros (avantages sous condition de l'espèce, Chanceux, Présage, inspiration) : un cheval de guerre monté par un Yuan-Ti ne profite plus de sa résistance à la magie.
- **Fenêtre « L'attaque touche-t-elle ? »** plus large (620 px ; textes longs des questions Oui / Non sur 600 px).
- **Multiclassage** : la compétence gagnée en prenant Rôdeur (ou Roublard, Barde) comme classe secondaire n'est plus signalée comme incohérence (« N cochées pour M autorisées » tient compte du multiclassage et des choix libres de l'espèce).

- **Balayage multiclassage et montées de niveau** : toutes les paires de classes (2014 et 2024), montées par l'assistant (sous-classe au bon niveau, sorts et compétences remplis), puis 3 classes jusqu'au niveau 20 — 8 064 montées : aucun plantage, aucune incohérence, jets de sauvegarde (classe de départ seulement), bonus de maîtrise et sorts cohérents. Deux défauts trouvés et corrigés :
  - **Paladin et Rôdeur 2024 au niveau 1** (seuls ou en multiclassage) : ils ont 2 emplacements mais aucun sort de niveau 1 n'était proposé (niveau de sort maximal lu dans la table 2014 des demi-lanceurs) ; « 2 sorts à préparer » restait impossible à faire.
  - **Sort de domaine d'une autre classe** : un sort préparé par le Paladin n'est plus à « remplacer » parce que le domaine du Clerc le donne (deux classes peuvent connaître le même sort) ; seul un sort de sa propre sous-classe reste signalé.

## 32. Retours de test : hors combat, onglet Caractéristiques, bandeau, icônes, créatures

- **Hors combat, pas de round de 6 secondes** : tant qu'aucun combat n'est lancé (initiative), action, action bonus, réaction, attaques et déplacement sont rendus après chaque usage (`Engine.relax_economy()`, appelé par `turn_state()` et donc par les tuiles) : plus de tuiles grisées « déjà utilisée ce tour ». Seules les ressources limitent (emplacements, utilisations par repos, charges). En combat, rien ne change ; les voyants du pied de tour l'expliquent hors combat.
- **Onglet Caractéristiques sans défilement** : le texte des maîtrises de classe ne prend plus la hauteur libre (grand vide au-dessus) ; « Valeurs passives » passe sous la table des compétences, sur une ligne ; la légende va sous les outils. Vérifié en vrai Qt à 1913 × 1007 avec trois instruments de Barde : tout tient.
- **Bandeau « En partie » aligné** : chaque chiffre (PV et boutons compris) est un bloc intitulé sur deux lignes puis valeur, tous calés en haut ; les valeurs partagent une même ligne (vitesse avec escalade sur deux lignes comprise). L'épuisement a son intitulé au-dessus sur grand écran (gain de largeur : plus de défilement horizontal à 1913 px).
- **Icônes du sac** : « cuir », « cotte », « harnois »… ne désignent une armure qu'en tête du nom — « une balle en cuir » (historique Athlète) n'a plus l'icône d'armure.
- **Créatures sur une ligne** : nom, PV et Dégâts sur la ligne du titre, puis tous les boutons (attaques, sauvegarde, tests, actions du familier) sur une seule ligne, avec retour à la ligne seulement si la largeur manque (recalculé au redimensionnement) ; libellés abrégés (« Tests », « Interagir », « Sort de contact »), texte complet en infobulle.
- **d20 survolé aux couleurs du thème** : tous les d20 cliquables (compétences, outils, jets de sauvegarde, initiative, attaques) prennent au survol la couleur des boutons du thème — rouge en BG3 — éclaircie en gardant sa saturation pour rester visible (≥ 3:1) ; si elle se confond avec l'or du dé au repos (Diablo), l'accent du thème prend le relais (`Theme.dice_hot`). Les boutons d20 sont redessinés au changement de thème (`refresh_d20_icons`).
- **Dégâts propres des actions d'arme** : Frappe du pommeau = 1d4 + modificateur de l'arme, contondant (et non plus les dés de l'arme) ; Coup cinglant = 1d4 tranchant ; Ténacité (+1d4), Arrêt-cœur (+1d6) et Préparation (+1d6) ajoutent enfin leur dé aux dégâts de l'arme (`weapon_action_damage_spec`).
- **Entrée valide Dégâts / Soins / PV temporaires** : le bouton d'application est le bouton par défaut (Entrée cliquait sur « Annuler »).
- **Parchemins et sorts d'objets** : lire un parchemin (ou lancer le sort d'une baguette, d'un bâton…) passe par le lancement habituel, sans emplacement ni composante : l'état du sort (Invisibilité, Hâte, Vol…) s'inscrit dans les états actifs, la concentration est suivie, la créature appelée apparaît. Cible annulée : le parchemin n'est pas consommé. Les potions posaient déjà leur état (vérifiées une à une).
- **Plus aucun consommable « à gérer à la main »** : *Potion de forme aqueuse* (résistance aux dégâts non magiques, avantage aux JS de Force, Dextérité et Constitution, nage 9 m) ; *Huile éthérée* (état Forme éthérée, 1 heure) ; *Huile d'affûtage* (+3 attaque et dégâts sur l'arme tranchante ou perforante choisie, refusée sans telle arme — `sharpening_bonus`) ; *Potion de majesté des dragons* (espèce de l'écaille demandée ; pour les 10 dragons adultes du SRD — chromatiques et métalliques, `core/dragons.py` — vraie transformation façon Métamorphose : caractéristiques, PV tampon, CA, JS et compétences maîtrisés, morsure / griffes / queue en tuiles avec trois attaques par action, morsure avec son dé élémentaire, souffle et Présence terrifiante en traits ; fin de forme à 0 PV, au bout d'une heure ou en retirant l'état. Dragons de gemme : état et immunité au type du souffle seulement) ; *Potion de puissance maximale* (le premier sort de dégâts de niveau 4 ou moins lance ses dés au maximum, puis l'état disparaît — `DamageSpec.maximise`, `apply_max_damage` ; le Pic de magie sauvage « dégâts maximaux » en profite aussi) ; *Potion de possibilités* (2 fragments, 8 heures : bouton « 🔮 Fragment » dans la fenêtre des jets — un d20 de plus, on garde le meilleur — et option « Fragment » contre une attaque, sans réaction) ; *Élixir de jouvence* (1d6 + 6 ans de moins, puis 10 % de risque cumulatif de vieillir à chaque nouvelle dose, résultat ajouté à la fin des notes de campagne, sans toucher au texte existant).

## 33. Audit : objets, objets sur mesure, économie d'action

- **Catalogue complet** : les 698 objets magiques s'ajoutent, s'équipent et s'utilisent sans erreur ; les 147 armes, armures et boucliers magiques appliquent leur bonus. Corrigé : bonus lu dans le nom des objets nommés (« Reszur (dague +1) », « Bouclier +1 à pignon » — `NAMED_TIER`) ; *Anneau de feuille morte* porté ou *Jeton plume* transporté cochent la chute ralentie ; *Armure d'adamantium* signalée contre un critique ; manuels et traités (+2 à la caractéristique et à son maximum, consommés) ; *Perceur* (dés de vie au maximum) ; *Lame sanguinaire* (+ modificateur de Constitution, 1 minimum) ; *Anneau de renvoi des sorts* (avantage aux JS contre les sorts, condition bien lue).
- **Objets sur mesure** : arme (+N, dégâts en plus), armure, bouclier, objet merveilleux (CA, JS, résistances, immunités, états, avantages et désavantages, sort à charges limité), harmonisation et rechargement de la fiche vérifiés.
- **Économie d'action** : en combat, action, action bonus et réaction décomptées pour toutes les tuiles ; hors combat, tout est libre — y compris les limites « une fois par tour » (Châtiment 2024), qui ne valent plus qu'en combat (`per_turn_used`).
- **Multiclassage** : parcours aléatoires de montée 1 → 20 en multiclasse (2014 et 2024), toutes les tuiles utilisées en combat, invariants vérifiés (PV, emplacements, maîtrise, sorts).

## 34. Tests

`tests/test_v54_inspiration.py` (inspiration, écarts AideDD), `tests/test_v54_limites.py` (limites levées,
multiclassage 2024) `tests/test_v54_evolution.py` (objets qui évoluent, disciplines) `tests/test_v54_especes.py`
(espèces) `tests/test_v54_demarrage.py` (fenêtre de choix d'édition, ordre du démarrage) et
`tests/test_v54_anciennes_sauvegardes.py` (sauvegardes v9 à v53), `tests/test_v54_dons.py` (dons), `tests/test_v54_historiques.py` (historiques), `tests/test_v54_multiclasse.py` (multiclassage), `tests/test_v54_etats.py` (états), `tests/test_v54_vitesses.py` (vitesses spéciales), `tests/test_v54_sorts_niveau.py` (sorts de la montée de niveau, compétences de la création), `tests/test_v54_rituels.py` (rituels, état En combat, bilan de combat), `tests/test_v54_bloc_a.py` (CA draconique, arts martiaux, arme lancée, surclassement), `tests/test_v54_armes_lancees.py` (tuiles de lancer, arme qui quitte la main, ramassage, armes qui reviennent), `tests/test_v54_armes_improvisees.py` (tuiles, type de dégâts, Bagarreur de tavernes, chaise), `tests/test_v54_bloc_b.py` (dés de vie, mort, stabilisé, repos à 0 PV, épuisement, harmonisation), `tests/test_v54_bloc_c.py` (noms des bottes, Coup double, Enchaînement, équipement de départ 2024, Cercle de la Lune), `tests/test_v54_bloc_d.py` (langues au choix, bourse, doublons, équipement de départ 2014, case Vêtements, Robe de l'archimage), `tests/test_v54_affichage.py` (passe d'affichage en 1366 × 768), `tests/test_v54_retours_c.py` (actions à volonté hors combat, ressources décomptées, d20 survolé selon le thème, icônes du sac, passifs, bandeau, créatures sur une ligne), `tests/test_v54_retours_b.py` (deux d20 au désavantage ajouté, arcs jamais lancés, Tir mobile, potion de résistance, parchemin du catalogue, multiclassage Rôdeur, jets de créature, mort, Début de mon tour, icônes de vêtements, passifs, tuiles en 1920), `tests/test_v54_retours_vetements.py` (choix d'espèce uniques dans l'assistant, actions du familier, attaque du compagnon du Maître des bêtes, vêtements de départ portés, catalogue de vêtements), `tests/test_v54_retours_outils.py` (lecture des textes d'outils des historiques, choix d'historique et d'espèce, ajout libre en Mode libre, fenêtre des dés), `tests/test_v54_bloc_e.py` (encombrement, poids des objets magiques, Convocation de dragon, annulation de la montée de niveau, Tieffelin ailé, compagnons du PDF), `tests/test_v54_progression.py` (montée 1 → 20, tables de référence écrites à la main, tuiles par édition), `tests/test_v54_sorts_js.py` (DD et demi-dégâts, réserve de PV), `tests/test_v54_capacites_js.py` (registre
couvrant toutes les tuiles à JS, DD par caractéristique, variantes 2024, Conduit divin, effets au toucher,
fenêtres, toutes les classes et sous-classes au niveau 20 en 2014 et 2024) et `tests/test_v54_invocations.py`
(créatures des sorts de convocation, nombres, concentration, 2024), `tests/test_v54_audit_objets.py` (audit des objets, objets sur mesure, « une fois par tour » hors combat).

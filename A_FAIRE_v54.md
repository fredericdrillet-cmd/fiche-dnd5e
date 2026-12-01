# À faire — prochaine itération (v54)

Liste tenue avec l'auteur à la fin de la v53 (branche `claude/v53-ergonomie`). Rien n'est engagé ; l'ordre est une
proposition. Les points « limite connue » viennent des passes de la v53.

## 0. ⚠ À rappeler à l'auteur en début d'itération

- **L'auteur va partager les textes des classes d'AideDD** (aidedd.org) : les comparer, classe par classe et
  sous-classe par sous-classe, à ce que la fiche prend en compte (aptitudes, tuiles, passifs, choix de montée de
  niveau) et lister les écarts. **Le lui rappeler** s'il ne les a pas encore envoyés.
- **Textes déjà reçus** (rangés dans `reference/aidedd/`, règles 2014) : Artificier, Barbare, Barde, Clerc, Druide.
  Restent à recevoir : Ensorceleur, Guerrier, Magicien, Moine, Occultiste, Paladin, Rôdeur, Roublard (le lui
  rappeler).
- **Attention aux noms** : AideDD et la fiche n'utilisent pas toujours la même traduction (aptitudes, sous-classes
  et surtout **sorts** — ex. « Terreur » / Peur, « Trait guidé » / Éclair traçant, « Phare d'espoir » / Lueur
  d'espoir ; aptitudes : les « Infusions » d'objet de l'Artificier s'appellent « Imprégnation » sur AideDD). Comparer sur le sens et l'effet, pas seulement sur le nom ; s'appuyer sur les alias existants
  (`ITEM_SPELL_ALIASES` dans core/magic_gear.py, renommages des sous-classes, `nom_en` des données) et noter
  chaque correspondance trouvée plutôt que signaler un faux « manquant ».

## 1. Inspiration bardique — donner, recevoir, utiliser (à concevoir avec l'auteur)

État actuel : le Barde a une tuile qui dépense une utilisation (d6 → d12, repos long puis court au niveau 5) ;
l'effet « Inspiration bardique » existe mais n'est relié à aucun jet ; une fiche non barde ne peut pas la recevoir.

Proposition :
- **Donner** (fiche du barde, action bonus) : la tuile demande le nom de l'allié (journal de session) ; dé et
  utilisations décomptés comme aujourd'hui. 2014 : le barde ne peut pas s'inspirer lui-même.
- **Recevoir** (n'importe quelle fiche) : bouton à côté du point d'inspiration (voir décisions ci-dessous) — taille
  du dé (d6 / d8 / d10 / d12) et collège du barde si sa variante change l'usage (Vaillance, Éloquence, Création…).
  La fiche garde un seul dé à la fois (une nouvelle inspiration remplace l'ancienne), affiché dans la barre d'états
  avec sa durée : 10 minutes (2014) ou 1 heure (2024), décomptée en rounds puis retirée.
- **Utiliser** : dans la fenêtre du d20 (test, attaque, sauvegarde), bouton « + Inspiration bardique (d8) » proposé
  APRÈS avoir vu le d20 (2014 : avant que le MJ annonce le résultat ; 2024 : quand le jet échoue). Le dé est lancé,
  ajouté au total, l'inspiration est consommée.
- Variantes de collège reçues : Vaillance (ajouter le dé aux dégâts d'une attaque qui touche, ou à la CA contre une
  attaque par une réaction), Création 2014 (Note de potentiel : effets selon le jet), Éloquence (le dé n'est pas
  perdu si l'ajout ne suffit pas). Mots cinglants (Savoir) : réaction du barde contre un jet ennemi — déjà en tuile ?
  à vérifier.
- Plus tard, avec la plateforme de table : l'inspiration donnée apparaît directement sur la fiche de l'allié.

**Décisions de l'auteur (fin v53) :**
- Le bouton « + Inspiration bardique » apparaît **à chaque jet** (test, attaque, sauvegarde), mais **seulement si
  la fiche possède une inspiration bardique**.
- **Pas besoin de garder le nom du barde.**
- **Recevoir** : un bouton « Recevoir une inspiration bardique » **à côté de l'emplacement du point d'inspiration**
  (onglet En partie — ou là où c'est le plus pertinent) ; on y choisit la **valeur du dé reçu** (d6 / d8 / d10 /
  d12), utilisable plus tard dans les jets.
- **Variantes de collège gérées dès le départ** (Vaillance, Éloquence, Création…).

## 2. Limites connues relevées pendant la v53

- **Magie sauvage (table maison)** : métamagies allégées (n° 64, 95, 96) seulement rappelées (coût non baissé) ;
  n° 58 « Lenteur » non appliquée ; effets narratifs à jouer à la main.
- **Outils** : avantage outil + compétence sur le même test (règle 2024) non géré ; la fabrication ne déduit pas
  l'or ni le temps.
- **Instruments** : pas de bonus propres à chaque instrument (aucune règle officielle) — à décider si on en veut.
- **Arme de pacte** : disparition automatique (distance, mort) non suivie.
- **Multiclassage 2024** : seuls les écarts sûrs (Druide, Moine, Barbare) sont repris ; vérifier la table 2024
  complète ; Canalisation divine Clerc + Paladin en 2024 à vérifier.
- **Objets magiques** : Baguette des merveilles (table), états éveillé / exalté des armes qui évoluent, Dents de
  Dahlver-Nar ; Déluge : les 2d8 contre un géant s'ajoutent aux 1d8 au lieu de les remplacer.
- **Attaques à distance** : la fenêtre de distance ne concerne que les armes à distance (pas les armes lancées ni les
  sorts d'attaque à distance).
- **Armes lourdes à distance** : la règle de la table utilise la Dextérité (2024) — confirmer avec l'auteur.
- **Combat sous l'eau, flanquer, mode de vie, intermède, combat monté** : non traités (laissés de côté).

## 3. Vérifications à faire en jeu (piste 2)

- Ouvrir les vrais personnages de la table et comparer chaque valeur au livre ou à l'attendu.
- Vérifier à l'écran les nouveautés v53 jamais vues en vrai : icônes des jeux, section « Outils et véhicules »,
  sphères de sorcellerie dans « En partie », fenêtre de distance, menus clic droit des parchemins.

## 4. Plus tard (voir IDEES_A_VENIR.md)

- Version web sur téléphone, puis plateforme de table en ligne (fiches de tous les joueurs, chat, dés partagés).

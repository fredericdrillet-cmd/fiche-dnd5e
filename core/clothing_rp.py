"""v54 — Vêtements de jeu de rôle : sans effet de règle, ils se portent dans la case « Vêtements » du mannequin et
décrivent le personnage (condition sociale, métier, culture). Ajoutés au catalogue au chargement (catégorie
« Vêtements ») s'ils manquent ; les fichiers JSON ne sont pas réécrits.

Chaque entrée : (nom, prix, poids, description). Les noms commencent tous par un mot reconnu comme vêtement
(`core.equipment.CLOTHING_WORDS`) pour pouvoir être portés."""
from __future__ import annotations

_RP = "Vêtement de jeu de rôle, sans effet de règle."

CLOTHING_RP: list[tuple[str, str, str, str]] = [
    # --- condition sociale
    ("Guenilles", "1 pc", "1 kg", "Haillons déchirés et sales, à peine de quoi se couvrir."),
    ("Haillons de mendiant", "1 pc", "1 kg", "Loques rapiécées de toutes parts, d'une couleur indéfinissable."),
    ("Vêtements en mauvais état", "1 pa", "1,5 kg", "Vêtements ordinaires usés, troués, délavés et mal ravaudés."),
    ("Vêtements de paysan", "2 pa", "1,5 kg", "Tunique de toile, braies ou jupe de laine, sabots ou pieds nus."),
    ("Vêtements de bourgeois", "5 po", "2 kg", "Habits de bonne laine, propres et bien coupés, d'un citadin aisé."),
    ("Vêtements de noble", "15 po", "3 kg", "Soie, velours, broderies et bijoux discrets : la tenue d'un noble au "
                                             "quotidien."),
    ("Tenue de cour", "50 po", "3 kg", "Habit d'apparat somptueux, aux couleurs de la maison, pour paraître à la "
                                       "cour."),
    ("Tenue de bal", "30 po", "2,5 kg", "Robe ou pourpoint de fête, étoffes précieuses et parures."),
    ("Tenue de prisonnier", "1 pa", "1 kg", "Bure grossière, parfois marquée d'un numéro ou d'une couleur infamante."),
    ("Tenue de bagnard", "1 pa", "1,5 kg", "Toile épaisse et usée, traces de fers aux chevilles."),
    ("Tenue d'esclave affranchi", "2 pa", "1 kg", "Tunique simple et sandales ; parfois le collier brisé gardé en "
                                                   "souvenir."),
    ("Tenue de serviteur", "5 pa", "1,5 kg", "Vêtements propres et sobres de domestique."),
    ("Livrée de valet", "2 po", "2 kg", "Habit aux couleurs et aux armoiries d'une maison noble."),
    ("Tenue de deuil", "2 po", "2 kg", "Vêtements sombres et voile, portés pour un deuil."),
    ("Tenue de mariage", "10 po", "2,5 kg", "Vêtements de fête des noces, selon les coutumes de la région."),
    ("Tenue de fête", "2 po", "2 kg", "Vêtements colorés des jours de foire et de festival."),
    ("Vêtements de nuit", "5 pa", "0,5 kg", "Chemise de nuit, bonnet et chaussons."),
    # --- hors-la-loi et ombre
    ("Tenue de bandit", "5 pa", "2 kg", "Cuir usé, foulard pour masquer le visage, capuchon et bottes boueuses."),
    ("Tenue de brigand des routes", "1 po", "2 kg", "Manteau de voyage râpé, chapeau large, ceinture garnie de "
                                                    "fourreaux vides."),
    ("Tenue de contrebandier", "1 po", "2 kg", "Vêtements sombres aux poches cachées, ciré de marin."),
    ("Tenue de cambrioleur", "2 po", "1,5 kg", "Vêtements sombres et ajustés qui ne font aucun bruit."),
    ("Tenue de pirate", "2 po", "2 kg", "Chemise bouffante, gilet, ceinture de tissu, foulard ou tricorne."),
    ("Tenue de truand", "5 pa", "1,5 kg", "Vêtements voyants et usés d'un homme de main des bas quartiers."),
    ("Tenue d'espion", "5 po", "1,5 kg", "Vêtements passe-partout, réversibles, d'une couleur qui ne se remarque pas."),
    # --- métiers des villes
    ("Tenue de marchand", "3 po", "2 kg", "Vêtements de bonne qualité, bourse à la ceinture, bonnet de feutre."),
    ("Tenue de marchand ambulant", "5 pa", "2 kg", "Vêtements pratiques et poussiéreux, à nombreuses poches."),
    ("Tenue d'aubergiste", "5 pa", "1,5 kg", "Vêtements simples et tablier taché de bière."),
    ("Tenue de cuisinier", "5 pa", "1,5 kg", "Toque ou bonnet, tablier et manches retroussées."),
    ("Tenue de boulanger", "5 pa", "1,5 kg", "Vêtements clairs blanchis de farine, tablier."),
    ("Tenue de boucher", "5 pa", "1,5 kg", "Tablier de cuir épais, manches de toile."),
    ("Tenue de scribe", "1 po", "1,5 kg", "Robe sobre, manchettes tachées d'encre, écritoire à la ceinture."),
    ("Tenue de notaire", "3 po", "2 kg", "Robe noire et toque de l'homme de loi."),
    ("Toge de magistrat", "10 po", "2,5 kg", "Toge et chaperon d'un juge ou d'un magistrat."),
    ("Tenue de banquier", "10 po", "2 kg", "Vêtements riches mais sobres, chaîne d'office."),
    ("Tenue d'usurier", "3 po", "2 kg", "Vêtements sombres de bonne étoffe, bagues nombreuses."),
    ("Tenue de crieur public", "5 pa", "1,5 kg", "Tabard aux couleurs de la ville et cloche à la ceinture."),
    ("Tenue de messager", "1 po", "1,5 kg", "Vêtements légers de coursier, sacoche et insigne de la poste."),
    ("Tenue de héraut", "5 po", "2 kg", "Tabard aux armoiries de son seigneur, chaperon et bâton."),
    ("Tenue de ramoneur", "1 pa", "1 kg", "Vêtements noircis de suie, bonnet et brosse."),
    ("Tenue de fossoyeur", "2 pa", "1,5 kg", "Vêtements de toile sombre, sabots crottés de terre."),
    ("Tenue d'embaumeur", "1 po", "1,5 kg", "Robe sombre et tablier, odeur tenace d'onguents."),
    ("Tenue de bourreau", "1 po", "1,5 kg", "Vêtements noirs et cagoule."),
    ("Tenue de geôlier", "5 pa", "2 kg", "Cuir épais, trousseau de clés à la ceinture."),
    ("Tenue de rat des égouts", "1 pa", "1,5 kg", "Vêtements de cuir graissés, bottes hautes, odeur indélébile."),
    # --- artisans
    ("Tenue d'artisan", "1 po", "2 kg", "Vêtements solides et tablier de cuir de l'artisan."),
    ("Tenue de forgeron", "1 po", "2,5 kg", "Tablier de cuir épais, gants de forge, chemise roussie."),
    ("Tenue de charpentier", "5 pa", "2 kg", "Vêtements robustes, ceinture à outils."),
    ("Tenue de maçon", "5 pa", "2 kg", "Vêtements couverts de poussière de pierre, tablier."),
    ("Tenue de tanneur", "5 pa", "2 kg", "Tablier et gants de cuir, odeur âcre."),
    ("Tenue de tisserand", "5 pa", "1,5 kg", "Vêtements de laine fine, faits de ses propres mains."),
    ("Tenue de tailleur", "2 po", "1,5 kg", "Vêtements impeccables, ruban à mesurer autour du cou."),
    ("Tenue de cordonnier", "5 pa", "1,5 kg", "Tablier de cuir et alène à la ceinture."),
    ("Tenue de brasseur", "5 pa", "1,5 kg", "Tablier, manches tachées de moût."),
    ("Tenue d'orfèvre", "5 po", "1,5 kg", "Vêtements soignés, loupe pendue au cou."),
    ("Tenue de verrier", "1 po", "2 kg", "Tablier épais et lunettes de protection."),
    ("Tenue de potier", "5 pa", "1,5 kg", "Vêtements tachés d'argile séchée."),
    ("Tenue de cartographe", "2 po", "1,5 kg", "Vêtements pratiques à poches pour les plumes et les rouleaux."),
    ("Tenue d'alchimiste", "2 po", "2 kg", "Robe tachée et brûlée par endroits, gants et lunettes."),
    ("Tenue d'herboriste", "1 po", "1,5 kg", "Vêtements simples et besace pleine de plantes séchées."),
    ("Tenue d'apothicaire", "2 po", "1,5 kg", "Robe propre, tablier et petits flacons à la ceinture."),
    ("Tenue de guérisseur", "1 po", "1,5 kg", "Vêtements clairs et propres, sacoche de soins."),
    ("Tenue de barbier-chirurgien", "1 po", "1,5 kg", "Tablier taché, rasoirs et pinces à la ceinture."),
    # --- campagne et nature
    ("Tenue de fermier", "2 pa", "1,5 kg", "Chemise de toile, salopette, chapeau de paille."),
    ("Tenue de berger", "3 pa", "2 kg", "Manteau de laine épaisse, houlette, besace."),
    ("Tenue de bûcheron", "5 pa", "2 kg", "Chemise épaisse, gilet de cuir, bottes solides."),
    ("Tenue de chasseur", "1 po", "2 kg", "Cuir et laine aux couleurs de la forêt, carnier."),
    ("Tenue de trappeur", "1 po", "2,5 kg", "Fourrures et peaux cousues, bonnet de fourrure."),
    ("Tenue de forestier", "1 po", "2 kg", "Vêtements verts et bruns, capuchon, insigne du garde-forêt."),
    ("Tenue de pêcheur", "3 pa", "2 kg", "Ciré, bottes hautes et bonnet de laine."),
    ("Tenue de mineur", "5 pa", "2 kg", "Vêtements épais noircis, casque de cuir, lampe."),
    ("Tenue de guide", "1 po", "2 kg", "Vêtements de voyage pratiques et usés par les routes."),
    ("Tenue d'explorateur", "3 po", "2,5 kg", "Vêtements renforcés, nombreuses poches, chapeau à larges bords."),
    ("Tenue de nomade", "1 po", "2 kg", "Vêtements amples en couches, turban ou capuche, pour le soleil et le vent."),
    ("Tenue du désert", "1 po", "1,5 kg", "Robe claire et ample, voile protégeant le visage du sable."),
    ("Vêtements d'hiver", "2 po", "3 kg", "Manteau fourré, moufles et bonnet : le froid extrême reste une règle à "
                                          "part (sans effet de jeu ici)."),
    ("Vêtements de fourrure", "3 po", "3,5 kg", "Peaux et fourrures cousues des peuples du grand nord."),
    ("Tenue d'ermite", "1 pa", "1 kg", "Robe de bure usée, pieds nus ou sandales."),
    ("Tenue de pèlerin", "5 pa", "1,5 kg", "Manteau, chapeau à coquille, bourdon et besace."),
    # --- mer et voyage
    ("Tenue de marin", "5 pa", "1,5 kg", "Chemise rayée, pantalon de toile retroussé, pieds nus."),
    ("Uniforme d'officier de marine", "10 po", "2 kg", "Veste à boutons dorés, tricorne, épée de parade."),
    ("Tenue de capitaine de navire", "15 po", "2,5 kg", "Long manteau, bottes, chapeau à plume."),
    ("Tenue de cavalier", "2 po", "2 kg", "Culotte de cheval, bottes hautes, gants de cuir."),
    ("Tenue de cocher", "1 po", "2 kg", "Manteau à pèlerine et chapeau, fouet à la main."),
    # --- armes et ordres (sans valeur d'armure)
    ("Uniforme de soldat", "2 po", "2 kg", "Tunique aux couleurs de l'armée ; ce n'est pas une armure."),
    ("Uniforme de garde du guet", "2 po", "2 kg", "Tabard du guet de la ville et insigne ; ce n'est pas une armure."),
    ("Uniforme de garde royal", "10 po", "2,5 kg", "Tabard brodé aux armes du royaume ; ce n'est pas une armure."),
    ("Uniforme de mercenaire", "1 po", "2 kg", "Tenue aux couleurs de la compagnie ; ce n'est pas une armure."),
    ("Tabard aux armoiries", "5 pa", "0,5 kg", "Tunique sans manches portée sur l'armure, aux couleurs d'un "
                                               "seigneur ou d'un ordre."),
    ("Tenue de chevalier", "20 po", "3 kg", "Vêtements de qualité aux couleurs de l'ordre, portés hors de "
                                            "l'armure."),
    ("Tenue d'écuyer", "2 po", "2 kg", "Vêtements pratiques aux couleurs de son chevalier."),
    ("Tenue de gladiateur", "1 po", "1,5 kg", "Pagne, sandales, brassards décoratifs ; ce n'est pas une armure."),
    # --- arts et spectacle
    ("Tenue de ménestrel", "3 po", "2 kg", "Vêtements colorés, chapeau à plume, cape courte."),
    ("Costume de bouffon", "3 po", "2 kg", "Habit bariolé et bonnet à grelots."),
    ("Costume de saltimbanque", "2 po", "2 kg", "Vêtements bigarrés de théâtre ambulant."),
    ("Tenue d'acrobate", "1 po", "1 kg", "Vêtements ajustés et souples aux couleurs vives."),
    ("Tenue de danseur", "2 po", "1 kg", "Vêtements légers, voiles et clochettes."),
    ("Tenue de conteur", "1 po", "1,5 kg", "Manteau à poches, chapeau, nombreux souvenirs de voyage."),
    # --- religion et savoir
    ("Robe d'acolyte", "5 pa", "2 kg", "Robe simple au symbole de la divinité."),
    ("Robe de prêtre", "5 po", "2,5 kg", "Habit sacerdotal aux couleurs et au symbole du culte."),
    ("Bure de moine", "5 pa", "2 kg", "Robe de laine grossière serrée d'une corde."),
    ("Habit de novice", "5 pa", "1,5 kg", "Robe sans ornement des novices d'un temple ou d'un monastère."),
    ("Robe de cultiste", "1 po", "2 kg", "Robe à capuche aux symboles inquiétants."),
    ("Robe d'érudit", "3 po", "2 kg", "Robe d'étude, chaperon et manches amples."),
    ("Robe de mage", "5 po", "2 kg", "Robe longue brodée de symboles ; sans pouvoir magique."),
    ("Robe d'astrologue", "5 po", "2 kg", "Robe sombre brodée d'étoiles et de constellations."),
    ("Toge de professeur", "5 po", "2 kg", "Toge et coiffe d'un maître d'une académie."),
    # --- cultures et peuples
    ("Tenue elfique", "10 po", "1,5 kg", "Étoffes fines et légères aux motifs végétaux."),
    ("Tenue naine de clan", "5 po", "3 kg", "Laine épaisse et cuir, fermoirs aux runes du clan."),
    ("Tenue halfeline", "1 po", "1 kg", "Vêtements confortables et colorés, gilet à boutons."),
    ("Tenue gnome", "2 po", "1 kg", "Vêtements pratiques à poches multiples, lunettes sur le front."),
    ("Tenue tribale", "5 pa", "1,5 kg", "Peaux, perles, os et pigments d'un peuple des terres sauvages."),
    ("Tenue barbare", "5 pa", "2 kg", "Peaux de bêtes, fourrures et cuir ; ce n'est pas une armure."),
    ("Tenue orientale", "10 po", "2 kg", "Soie brodée et ceinture large des terres lointaines."),
    # --- v54 : tenues des historiques (une par historique, voir BACKGROUND_CLOTHES)
    ("Tenue de sauvage", "2 pc", "1,5 kg", "Peaux grossièrement nouées, pieds nus, cheveux hirsutes : la tenue de "
                                           "celui qui a grandi loin de toute ville."),
    ("Tenue d'agent de faction", "2 po", "1,5 kg", "Vêtements discrets portant, caché, l'insigne de sa faction."),
    ("Tenue d'agent de maison", "5 po", "2 kg", "Vêtements soignés aux couleurs et à l'emblème d'une maison "
                                                "marquée."),
    ("Tenue de volstrucker", "2 po", "2 kg", "Vêtements noirs et sobres, manteau long : la tenue des agents de "
                                             "l'ombre de l'Empire."),
    ("Tenue d'assassin", "2 po", "1,5 kg", "Vêtements sombres et ajustés, capuche et masque d'étoffe."),
    ("Tenue d'athlète", "1 po", "1 kg", "Vêtements légers et souples, bandages aux poignets, couleurs de son "
                                        "équipe."),
    ("Tenue de charlatan", "3 po", "2 kg", "Habits voyants qui imitent la richesse, faux bijoux et sourire assorti."),
    ("Tenue de chasseur de primes", "2 po", "2 kg", "Cuir usé, manteau long, menottes et avis de recherche en "
                                                    "poche."),
    ("Tenue d'enquêteur", "2 po", "2 kg", "Manteau à larges poches, chapeau, carnet et loupe."),
    ("Tenue de graveur de runes", "2 po", "2 kg", "Vêtements de travail couverts de runes brodées, tablier de "
                                                  "cuir."),
    ("Tenue de grinner", "1 po", "1,5 kg", "Vêtements de troubadour et masque souriant des rebelles grinners."),
    ("Tenue d'homme-médecine", "1 po", "2 kg", "Peaux, plumes, amulettes et sachets d'herbes du guérisseur tribal."),
    ("Tenue d'inquisiteur", "5 po", "2,5 kg", "Robe sombre au symbole de l'ordre, manteau à col haut."),
    ("Tenue de flambeur", "3 po", "1,5 kg", "Gilet brodé, chapeau à plume, dés et cartes dans toutes les poches."),
    ("Tenue de journalier", "2 pa", "1,5 kg", "Vêtements de toile solides et usés par le travail de force."),
    ("Tenue de médecin", "3 po", "2 kg", "Robe sombre, tablier et sacoche d'instruments."),
    ("Tenue de naturaliste", "2 po", "2 kg", "Vêtements de terrain, chapeau, filet et carnet de croquis."),
    ("Tenue d'anthropologue", "2 po", "2 kg", "Vêtements de voyage mêlant les tenues des peuples étudiés, carnets."),
    ("Tenue d'archéologue", "2 po", "2 kg", "Vêtements renforcés aux genoux, chapeau, pinceaux et petite pioche."),
    ("Uniforme d'officier", "10 po", "2,5 kg", "Uniforme à galons et insignes du grade ; ce n'est pas une armure."),
    ("Tenue de palefrenier", "3 pa", "1,5 kg", "Vêtements de travail sentant le cheval, bottes et brosse."),
    ("Uniforme de patrouilleur", "2 po", "2 kg", "Tenue de patrouille aux couleurs du domaine, manteau de pluie ; "
                                                 "ce n'est pas une armure."),
    ("Tenue de prédicateur", "1 po", "2 kg", "Robe simple, symbole sacré bien visible, recueil de prêches."),
    ("Tenue de pénitent", "5 pc", "1,5 kg", "Robe de bure grossière, corde à la taille, pieds nus."),
    ("Tenue de serveur", "5 pa", "1,5 kg", "Chemise propre, tablier et plateau d'une taverne."),
    ("Tenue d'éclaireur", "1 po", "1,5 kg", "Vêtements légers aux couleurs du terrain, capuche."),
    ("Uniforme de Lorehold", "5 po", "2 kg", "Uniforme d'étudiant de Strixhaven aux couleurs du collège Lorehold "
                                             "(rouge et blanc)."),
    ("Uniforme de Prismari", "5 po", "2 kg", "Uniforme d'étudiant de Strixhaven aux couleurs du collège Prismari "
                                             "(rouge et bleu)."),
    ("Uniforme de Quandrix", "5 po", "2 kg", "Uniforme d'étudiant de Strixhaven aux couleurs du collège Quandrix "
                                             "(vert et bleu)."),
    ("Uniforme de Silverquill", "5 po", "2 kg", "Uniforme d'étudiant de Strixhaven aux couleurs du collège "
                                                "Silverquill (blanc et noir)."),
    ("Uniforme de Witherbloom", "5 po", "2 kg", "Uniforme d'étudiant de Strixhaven aux couleurs du collège "
                                                "Witherbloom (vert et noir)."),
]

# v54 — vêtement donné (et porté) à la création selon l'historique ; clé = nom de base (sans « (2024) »)
BACKGROUND_CLOTHES: dict[str, str] = {
    "Acolyte": "Robe d'acolyte", "Agent de faction": "Tenue d'agent de faction",
    "Agent de maison": "Tenue d'agent de maison", "Agent volstrucker": "Tenue de volstrucker",
    "Anthropologue": "Tenue d'anthropologue", "Archéologue": "Tenue d'archéologue", "Artisan": "Tenue d'artisan",
    "Artisan de clan": "Tenue naine de clan", "Artisan de guilde": "Tenue d'artisan",
    "Artisan local": "Tenue d'artisan", "Artiste": "Tenue de ménestrel", "Assassin": "Tenue d'assassin",
    "Athlète": "Tenue d'athlète", "Bandit de grand chemin": "Tenue de brigand des routes",
    "Brigand": "Tenue de bandit", "Bâtard": "Vêtements de bourgeois", "Cambrioleur": "Tenue de cambrioleur",
    "Captif": "Tenue de prisonnier", "Charlatan": "Tenue de charlatan", "Chasseur": "Tenue de chasseur",
    "Chasseur de primes": "Tenue de chasseur de primes", "Chasseur de primes urbain": "Tenue de chasseur de primes",
    "Chevalier": "Tenue de chevalier", "Chevalier de Solamnie": "Tabard aux armoiries",
    "Chevalier de l'ordre": "Tenue de chevalier", "Colporteur": "Tenue de marchand ambulant",
    "Commerçant": "Tenue de marchand", "Courtisan": "Tenue de cour", "Crapule": "Tenue de truand",
    "Criminel": "Tenue de cambrioleur", "Cuisinier": "Tenue de cuisinier", "Dévot": "Habit de novice",
    "Enfant des rues": "Guenilles", "Enfant trouvé des géants": "Tenue de sauvage", "Enquêteur": "Tenue d'enquêteur",
    "Ermite": "Tenue d'ermite", "Escroc": "Tenue de charlatan", "Espion": "Tenue d'espion",
    "Explorateur": "Tenue d'explorateur", "Fermier": "Tenue de fermier", "Fugitif": "Vêtements en mauvais état",
    "Garde": "Uniforme de garde du guet", "Garde de la cité": "Uniforme de garde du guet",
    "Garde de la cité (variante : Enquêteur)": "Tenue d'enquêteur", "Gardien tribal": "Tenue tribale",
    "Gens du voyage": "Tenue de nomade", "Gladiateur": "Tenue de gladiateur",
    "Graveur de runes": "Tenue de graveur de runes", "Grinner": "Tenue de grinner", "Guide": "Tenue de guide",
    "Habitant de la forêt": "Tenue de forestier", "Hanté": "Tenue de deuil", "Homme de Loi": "Tenue d'enquêteur",
    "Homme-médecine": "Tenue d'homme-médecine", "Héritier": "Vêtements de noble",
    "Héros du peuple": "Vêtements de paysan", "Idiot du village": "Vêtements en mauvais état",
    "Initié": "Habit de novice", "Inquisiteur": "Tenue d'inquisiteur", "Itinérant": "Tenue de pèlerin",
    "Joueur": "Tenue de flambeur", "Journalier": "Tenue de journalier", "Juriste": "Tenue de notaire",
    "Laboureur": "Tenue de fermier", "Limier": "Tenue de chasseur de primes",
    "Mage de la Haute Sorcellerie": "Robe de mage", "Manouvrier": "Tenue de journalier",
    "Marchand": "Tenue de marchand", "Marchand de guilde": "Tenue de marchand",
    "Marchand failli": "Vêtements en mauvais état", "Marin": "Tenue de marin", "Matelot": "Tenue de marin",
    "Membre de guilde": "Tenue d'artisan", "Membre de tribu uthgardt": "Tenue barbare",
    "Mendiant": "Haillons de mendiant", "Mercenaire": "Uniforme de mercenaire", "Militaire": "Uniforme de soldat",
    "Miséreux": "Guenilles", "Médecin": "Tenue de médecin", "Naturaliste": "Tenue de naturaliste",
    "Noble": "Vêtements de noble", "Noble waterdhavien": "Vêtements de noble",
    "Noblesse d'épée": "Vêtements de noble", "Noblesse de robe": "Toge de magistrat",
    "Officier": "Uniforme d'officier", "Orphelin": "Guenilles", "Palefrenier": "Tenue de palefrenier",
    "Patrouilleur": "Uniforme de patrouilleur", "Pilleur de ruines": "Tenue d'explorateur",
    "Pirate": "Tenue de pirate", "Plaignant": "Vêtements de paysan", "Primitif": "Tenue de sauvage",
    "Précepteur": "Robe d'érudit", "Prédicateur": "Tenue de prédicateur", "Rebouteux": "Tenue de guérisseur",
    "Rejeton d'aventurier célèbre": "Tenue d'explorateur", "Repenti": "Tenue de pénitent", "Sage": "Robe d'érudit",
    "Saltimbanque": "Costume de saltimbanque", "Sang bleu": "Vêtements de noble", "Sauvageon": "Tenue de sauvage",
    "Scribe": "Tenue de scribe", "Serveur": "Tenue de serveur", "Serviteur": "Tenue de serviteur",
    "Soldat": "Uniforme de soldat", "Solitaire": "Tenue de trappeur", "Stagiaire rival": "Vêtements de bourgeois",
    "Trappeur": "Tenue de trappeur", "Vagabond": "Vêtements en mauvais état", "Villageois": "Vêtements de paysan",
    "Voleur à la tire": "Tenue de truand", "Voyageur": "Tenue de pèlerin", "Voyageur lointain": "Tenue orientale",
    "Vétéran mercenaire": "Uniforme de mercenaire", "Éclaireur": "Tenue d'éclaireur", "Érudit": "Robe d'érudit",
    "Érudit cloîtré": "Robe d'érudit", "Étudiant de Lorehold": "Uniforme de Lorehold",
    "Étudiant de Prismari": "Uniforme de Prismari", "Étudiant de Quandrix": "Uniforme de Quandrix",
    "Étudiant de Silverquill": "Uniforme de Silverquill", "Étudiant de Witherbloom": "Uniforme de Witherbloom",
}


def background_clothes(background: str) -> str:
    """Vêtement de l'historique (« Soldat (2024) » -> « Uniforme de soldat ») ; "" s'il n'est pas connu."""
    base = (background or "").replace(" (2024)", "").strip()
    return BACKGROUND_CLOTHES.get(base, "")


_OUTFITS: set[str] | None = None


def is_outfit(name: str) -> bool:
    """v54 : nom d'une tenue de ce catalogue (icône de vêtement dans le sac)."""
    global _OUTFITS
    if _OUTFITS is None:
        from .rules import norm
        _OUTFITS = {norm(n) for n, *_ in CLOTHING_RP}
    from .rules import norm
    return norm(name or "") in _OUTFITS

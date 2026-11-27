# odil-data-aug-check-app

Application Flask pour la recette des appariements entre les images sources (base Images,
ahloma) et les canvases IIIF candidats listés dans `manuscript_folios/*.json`. Le manuel
de la vacation de recette est dans
[vacation_documentation/manual-vacation.md](vacation_documentation/manual-vacation.md).

Les livraisons de `manuscript_folios/` peuvent mêler des canvases IIIF Presentation 2 et 3 :
l'app (comme `report_annotations.py` et `training/prepare_data.py`) lit les deux formats,
les canvases IIIF 3 étant normalisés au chargement. Rien ne dépend d'une livraison
particulière (bibliothèques, scores, nombre de candidats). Les verdicts, annotations et
commentaires portant sur des candidats absents d'une nouvelle livraison sont conservés
dans les fichiers TSV, mais ne sont plus affichés ni comptés dans les paires à vérifier.

Les noms des manuscrits (institution, cote et titre dans la base Images, cote
Biblissima) viennent de [metadata/manuscripts.csv](metadata/manuscripts.csv), copie de
`metadata/csv/manuscripts.csv` du dépôt de l'appariement (odil-data-augmentation) : pour
le mettre à jour, remplacer le fichier et relancer l'app (sans lui, l'app fonctionne,
sans les noms). Les identifiants `Q…` sont ceux de Biblissima : la page d'un folio renvoie
vers la notice (`https://data.biblissima.fr/w/Item:Q…`).

## Vocabulaire

- **Manuscrit** : un fichier JSON de `manuscript_folios/`, nommé d'après l'identifiant
  du manuscrit (ex. `Q100486`, parfois deux identifiants réunis comme `Q90255|Q90256`).
- **Folio** : une image source d'un manuscrit (`ahloma_…`, folio `12V` par exemple). Un
  folio a zéro, un ou plusieurs canvas IIIF candidats.
- **Sans candidat** : un folio pour lequel aucun canvas n'a été trouvé.
- **Paire** : un folio associé à l'un de ses candidats, l'unité qui reçoit un verdict
  (`valid` / `not_valid`, affichés « Valide » / « Non valide »). Un folio à 3 candidats
  donne 3 paires.
- **Folio lié** : un folio qui a au moins un liage validé (candidat `valid`, y compris
  ajouté à la main).
- **Folio traité** : chaque candidat a un verdict ; l'image source et les candidats
  valides ont un type de vue ; et le folio a au moins un candidat valide, ou il a été
  déclaré introuvable après recherche. Un manuscrit est traité quand tous ses folios le
  sont.

La page d'accueil donne l'avancement (folios traités, paires vérifiées) et le bouton
« Reprendre », qui ouvre le premier folio à traiter. Le panneau de gauche propose deux
filtres, mémorisés pour la session et réinitialisables :

- **Avancement** : tous les manuscrits, ceux à traiter, ou ceux traités ;
- **Bibliothèque numérique** : les manuscrits qui ont des candidats dans les
  bibliothèques cochées. Les bibliothèques sont tirées des manifestes de la livraison
  (moins de 5 manuscrits : « Autres bibliothèques » ; aucun candidat : « Aucun
  candidat proposé ») ; le bouton « Reprendre » et le bouton « Folio suivant à traiter » ne
  proposent que les manuscrits des bibliothèques cochées.

Sur les candidats trouvés par comparaison d'images, la page d'un folio dessine un cadre
pointillé : la position de l'image source dans la vue, d'après `matchResult.bbox` (coins
`x1, y1, x2, y2` de la source projetée dans le candidat réduit à 1 024 px de grand côté,
`MATCH_FRAME` dans `app.py`). Elle en déduit le cadrage (même cadrage, vue plus large,
ou vue partielle quand moins de 85 % de la source est visible, `PARTIAL_VIEW`) ; une vue
partielle est dézoomée pour montrer tout le cadre.

La liste des manuscrits donne pour chacun son nom (institution, cote, titre), ses folios
traités, ses folios liés (✓ quand tous le sont), ses paires vérifiées et ses folios sans
candidat. Elle est envoyée sous forme de lignes de données compactes, que le navigateur
dessine au fil du défilement (la recherche, sur l'identifiant, la cote ou le titre, porte
sur toutes) : l'accueil
s'affiche vite quel que soit le nombre de manuscrits. Un badge y signale les manuscrits
sans aucun candidat (« aucun candidat ») et ceux dont un manifeste n'a pas pu être testé
(« manifeste non testé » : manifeste listé dans `testedCanvasesIndices` sans aucun canvas
comparé).

La page d'un folio indique en haut ce qu'il reste à faire, mis à jour à chaque action, et
reste sur le folio après les verdicts : on passe au suivant avec « Folio suivant à
traiter ». Un sélecteur permet d'aller directement à un folio du manuscrit (✓ pour les
folios traités).

Sur la page d'un folio, le lien « Feuilleter le manuscrit » d'un candidat ouvre son
manifeste IIIF dans [Mirador](https://projectmirador.org/), directement sur la page du
candidat, pour parcourir tout le manuscrit.

La page « Paires rejetées » affiche en mosaïque les paires avec score jugées
`not_valid`, des scores les plus élevés aux plus bas ; un clic sur une paire ouvre la
page de son folio.

## Dossier `storage/`

Les fichiers écrits par l'app (`verifications.tsv`, `annotations.tsv`, `bookmarks.tsv`,
`manual_candidates.tsv`, `not_found.tsv`) sont rangés dans `storage/`. Au démarrage, l'app crée le
dossier s'il n'existe pas (avec un `.keepfile` vide, seul fichier du dossier suivi par
git), utilise les fichiers qui y sont déjà, y déplace ceux qu'elle trouve encore à la
racine du projet (anciennes versions), et crée les autres avec leur ligne d'en-tête.
Les sauvegardes des données (storage de prod et ancien storage local du 26/11/2026) sont
dans `backup/`, non versionné (voir `backup/README.md`).

## Enregistrement et ajout manuel de candidats

Chaque clic (verdict, type de vue, commentaire, introuvable) est enregistré aussitôt dans
son fichier TSV, sans recharger la page ni passer par « Suivant ». L'app relit les
fichiers modifiés à chaque requête et protège chaque écriture par un verrou
(`storage/.tsv.lock`) commun à ses processus : elle reste cohérente même lancée avec plusieurs
processus (par exemple `gunicorn -w 4`). Les pages ne sont jamais mises en cache.

Quand un folio n'a pas de bon candidat (ou aucun), ou qu'une meilleure vue existe, le
bloc « Chercher une autre vue » de sa page (ouvert d'office quand le folio n'a aucun
candidat valide) permet de feuilleter un manifeste IIIF dans Mirador — un des manifestes
du manuscrit, ou celui d'une autre numérisation : on peut y coller l'adresse d'un
manifeste, ou celle d'une page Gallica, Vaticane, Bodleian ou BSB, dont l'app déduit le
manifeste (et la page) — et d'ajouter la page affichée comme candidat, avec son type de
vue. Les manifestes proposés sont ceux qui donnent des candidats et ceux que
l'appariement a testés sans rien trouver (`testedCanvasesIndices`), avec leur nombre de
candidats ou la mention « aucun candidat » / « non testé » ; la visionneuse s'ouvre à la
page dont le libellé porte le numéro du folio source, quand elle existe. La paire est
enregistrée comme `valid`, et le candidat dans `storage/manual_candidates.tsv` (colonnes
`manuscript`, `source`, `canvas`, `manifest`, `label`, `image_iiif`, `width`, `height`,
`timestamp`) ; il s'affiche ensuite comme les autres, avec un bouton pour le retirer.
Dans `storage/verifications.tsv`, ses lignes ont `manual` à `true`, et son retrait ajoute une
ligne `removed`.
Mirador s'ouvre en vue simple page.

Si rien n'est trouvé, « Déclarer le folio introuvable » inscrit le folio dans
`storage/not_found.tsv` (colonnes `manuscript`, `source`, `folio`, `timestamp`) : l'image
de la base Images sera conservée. Ce n'est possible que sans candidat valide, et l'ajout
manuel d'un candidat annule la déclaration.

## Labels TIMEL et jeu d'entraînement

`gt_labels/GT_gahom_dataset.json` est la vérité terrain de l'indexation des images de la
base (thésaurus TIMEL, indexation GAHOM / ahloma) : pour chaque image, ses labels (feuille,
chemin dans le thésaurus, identifiants `tm-…`). Les images y portent leur ancien nom GAHOM
(`000001.jpg`), que [metadata/mapping_old_new_img_filename.tsv](metadata/mapping_old_new_img_filename.tsv)
(copie du dépôt de l'appariement) relie aux folios des livraisons (`ahloma_…`). Les deux
fichiers sont facultatifs : sans eux, l'app fonctionne, sans labels. Ils sont lus au
démarrage (environ 1 s de plus, et 365 Mo de mémoire par processus au lieu de 240 ; avec
plusieurs processus gunicorn, `--preload` évite de relire les données dans chacun).

- La page d'un folio affiche les labels de l'image source, par racine du thésaurus (le
  chemin complet au survol).
- Le filtre « Seulement les manuscrits indexés » de l'accueil ne garde que les manuscrits
  dont des folios ont des labels (156 manuscrits, 5 857 folios dans la livraison du
  26/11/2026) : ceux dont la recette alimente le jeu d'entraînement ; « Reprendre » et
  « Folio suivant à traiter » le suivent.
- La page « Jeu d'entraînement » (`/dataset`) donne un aperçu du jeu obtenu : images
  indexées (dans la livraison et hors livraison), avec une vue validée, avec une vue
  utilisable ; couverture des labels les plus fréquents ; et les images avec leurs vues
  validées, filtrables par label, par liage et par utilisation. Les images indexées hors
  livraison (3 878 au 26/11/2026, de manuscrits sans manifeste IIIF, que l'appariement ne
  pouvait pas couvrir) y figurent aussi (filtre « Hors livraison »), avec leur folio et
  leur manuscrit tirés de [metadata/ahloma_images_metadata.tsv](metadata/ahloma_images_metadata.tsv)
  (copie du dépôt de l'appariement) et de `metadata/manuscripts.csv`. L'utilisation d'une vue suit des règles provisoires, dans
  `training_use()` (`app.py`) : avec la `bbox`, son cadrage (même cadrage : telle quelle ;
  vue plus large : à recadrer ; vue partielle : labels incertains) ; sans `bbox`, les
  types de vue de la source et de la vue. À adapter quand les règles seront arrêtées.

## Export du jeu de données documentaire

Le lien « ⇩ Export documentaire » (accueil et page « Jeu d'entraînement ») télécharge une
archive ZIP de tout le jeu, construite à partir des données de l'app (première version, à
enrichir) :

- `dataset.json` : pour chaque manuscrit, ses métadonnées (ligne de
  `metadata/manuscripts.csv`), ses notices Biblissima, ses manifestes connus et ses folios ;
  pour chaque folio, son image source (identifiant IIIF), son type de vue, ses labels
  TIMEL, son commentaire, s'il est traité ou introuvable, et ses candidats ; pour chaque
  candidat, canvas, manifeste, image, score, `bbox`, part visible de la source, cadrage,
  verdict et date, type de vue et, pour une vue validée, son utilisation pour
  l'entraînement (règles provisoires). Les liages sont les candidats au verdict `valid`.
- `links.csv` : un liage validé par ligne (tabulations).
- `README.md` : contenu et chiffres de l'export.

La même archive s'obtient en ligne de commande (sur le serveur, par exemple) :

```bash
uv run python export_dataset.py                  # odil_jeu_documentaire_<date>.zip
uv run python export_dataset.py chemin/archive.zip
```

## Ajouter des manuscrits

Tout est tiré des données, sans liste écrite en dur : pour ajouter des manuscrits (ou
passer à une nouvelle livraison),

1. déposer leurs fichiers JSON (même format que la livraison) dans `manuscript_folios/` ;
2. ajouter leurs lignes à `metadata/manuscripts.csv` (nom, cote, titre, Biblissima) et,
   s'ils sont indexés, leurs images à `metadata/mapping_old_new_img_filename.tsv` et à
   `gt_labels/GT_gahom_dataset.json` ;
3. relancer l'app.

Le `storage/` est gardé tel quel : les verdicts, types de vue et commentaires déjà saisis
restent, et ceux qui portent sur des candidats absents des nouvelles données restent dans
les fichiers sans être affichés. Filtres, bibliothèques, manuscrits sans candidat et
statistiques s'adaptent d'eux-mêmes. Pour le tableau de la reprise des manifestes :
`uv run python manifest_review/app.py build`.

## Configuration

L'accès est protégé par un identifiant et un mot de passe uniques, définis dans
`config.yml` (non versionné) :

```bash
cp config.example.yml config.yml   # puis changer username, password et secret_key
```

## Lancer

```bash
uv sync
uv run flask --app app run --debug
```

ou sans uv : `pip install -r requirements.txt && flask --app app run`.

Puis ouvrir <http://127.0.0.1:5000>.

## Résultats

Chaque validation est ajoutée à la fin de `storage/verifications.tsv`, qui garde donc tout
l'historique dans l'ordre chronologique : pour une paire validée plusieurs fois, c'est
la dernière ligne qui compte.

| colonne        | contenu                                  |
|----------------|------------------------------------------|
| `manuscript`   | nom du fichier JSON (ex. `Q100486`)      |
| `source`       | identifiant de l'image source (`ahloma_…`) |
| `target`       | `@id` du canvas IIIF candidat            |
| `score`        | score d'appariement (`matchResult.score`), vide s'il n'y en a pas |
| `verification` | `valid` ou `not_valid` ; `removed` quand un candidat ajouté à la main est retiré (la paire n'a alors plus de verdict) |
| `timestamp`    | date et heure de la validation (ISO 8601, ex. `2026-10-06T10:56:02+02:00`) |
| `manual`       | `true` si la cible est un candidat ajouté à la main, `false` sinon |

Pour repartir de zéro, ne garder que la ligne d'en-tête du fichier puis relancer l'app.

### Commentaires

Sur la page d'un folio, le bloc « Commentaire » (sous l'image source) enregistre un
commentaire signé des initiales de son auteur, mémorisées pour la session, au format
`recette@<initiales>=<commentaire>` (la convention de la recette), dans
`storage/bookmarks.tsv` (le fichier a gardé le nom des anciens marque-pages). La page
« Commentaires » les liste, avec un lien vers chaque folio.

| colonne      | contenu                                     |
|--------------|---------------------------------------------|
| `manuscript` | nom du fichier JSON                         |
| `source`     | identifiant de l'image source (`ahloma_…`)  |
| `folio`      | folio de l'image source (ex. `12V`)         |
| `note`       | `recette@<initiales>=<commentaire>` (ou note libre, pour les anciens marque-pages) |
| `timestamp`  | date et heure du commentaire (ISO 8601)     |

Un folio a un commentaire au plus : le modifier le replace en dernier, le supprimer
retire sa ligne.

### Types de vue (annotations des images)

Sous l'image source et sous chaque candidat, des boutons indiquent le type de vue :
« Folio entier » (`plain`), « Détail » (`detail`), « Double page » (`double_page`) et,
sous les candidats seulement, « Détail du détail » (`detail_zoom` : la source est un
détail et le candidat en recadre une partie ; proposé quand la source est typée
« Détail »). Une image a un type au plus : en choisir un retire l'autre, le choisir à
nouveau retire le type. Chaque clic est enregistré aussitôt dans
`storage/annotations.tsv`. L'annotation porte sur l'image : elle apparaît sur tous les
folios qui ont cette image. Le type est demandé pour l'image source et les candidats
valides (facultatif pour un candidat non valide).

Cocher le type d'un candidat **sans verdict** l'enregistre aussi comme valide sur ce folio
(une ligne `valid` de plus dans `storage/verifications.tsv`), pour économiser un clic. Un
verdict déjà donné est conservé (un candidat non valide le reste), et retirer le type ne
retire pas le verdict. Les boutons « ✓ Valide » / « ✕ Non valide » restent disponibles.

Pour une image source, l'identifiant enregistré est celui que la visionneuse a
réellement ouvert sur le serveur IIIF de l'École des chartes (la bonne extension :
`.jpg`, `.jpeg`…).

Le bloc « Statistiques » de l'accueil compte les types de vue des images sources et des
images candidates, et leur couverture.

| colonne      | contenu                                                        |
|--------------|----------------------------------------------------------------|
| `image_iiif` | identifiant IIIF de l'image (source ou `@id` du service image du candidat) |
| `annotation` | `plain`, `detail`, `double_page` ou `detail_zoom` (`folio`, ancien nom de `plain`, est converti à la lecture) |

Le fichier contient les annotations actuelles, la plus récente en dernier. Pour un
rapport rapide (nombre de chaque type pour les sources et les candidats, part,
couverture) :

```bash
uv run python report_annotations.py              # storage/annotations.tsv par défaut
uv run python report_annotations.py autre.tsv    # un autre fichier
```

## Dev

```bash
uv run ruff format . && uv run ruff check .
uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt
```

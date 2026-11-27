---
title: Manuel de la vacation — recette des appariements
---

# Recette des appariements — manuel de la vacation

Auteur : L. Terriel · Version du 17/11/2026

> Ce guide est perfectible et évoluera au fil de la recette. En cas de doute sur un
> folio, laissez un commentaire (§ 4.5) plutôt que de trancher au hasard.

**Sommaire**

1. [Contexte](#1-contexte)
2. [Ce que l'on attend de vous](#2-ce-que-lon-attend-de-vous)
3. [Prise en main de l'application](#3-prise-en-main-de-lapplication)
4. [Traiter un folio, pas à pas](#4-traiter-un-folio-pas-à-pas)
5. [Cas d'usage (exemplier)](#5-cas-dusage-exemplier)
6. [Récapitulatif des règles](#6-récapitulatif-des-règles)
7. [Questions fréquentes](#7-questions-fréquentes)
8. [Glossaire](#8-glossaire)

---

## 1. Contexte

Le projet ODIL (École des chartes – PSL / Biblissima+) produit des modèles d'indexation
automatique des enluminures, conformes au thésaurus TIMEL. Ces modèles sont entraînés sur
la **base Images de l'EHESS**, une base iconographique finement indexée (plus de 35 000
images), mais dont les images sont souvent de qualité médiocre.

Un travail de liage relie donc chaque image de la base Images aux vues des
**bibliothèques numériques** (principalement Gallica, la Vaticane et la Bodleian), pour
récupérer des images de meilleure qualité et des métadonnées complémentaires. Ces liages
(ou **appariements**) ont été proposés automatiquement par un prestataire.

**Votre mission : vérifier ces appariements (la « recette »).**

## 2. Ce que l'on attend de vous

Pour chaque image de la base Images (un **folio**), l'application vous montre les vues
des bibliothèques numériques proposées par le prestataire (les **candidats**). Vous
devez :

| | Tâche | Où, dans l'application |
|---|---|---|
| 1 | **Juger chaque candidat** : la vue montre-t-elle bien la même page ? | boutons « ✓ Valide » / « ✕ Non valide » |
| 2 | **Chercher une vue** quand aucun candidat n'est bon, ou quand une meilleure vue existe (folio entier, couleur, autre numérisation) | bloc « Chercher une autre vue » |
| 3 | **Indiquer le type de vue** de l'image source et de chaque vue valide | boutons « Type de vue » |
| 4 | **Commenter** les cas douteux ou particuliers | bloc « Commentaire » |

Quand rien de tout cela ne reste à faire, le folio est **traité ✓** et vous passez au
suivant. Si aucune vue n'existe, vous déclarez le folio **introuvable** : on conservera
alors l'image de la base Images.

## 3. Prise en main de l'application

### 3.1 Connexion

L'application est à l'adresse
[https://dev.chartes.psl.eu/odil-data-aug-check-app/](https://dev.chartes.psl.eu/odil-data-aug-check-app/).
Les identifiants de connexion vous sont communiqués séparément.

Chaque clic est enregistré **aussitôt** : il n'y a pas de bouton « Enregistrer » à
chercher, et vous pouvez fermer la page à tout moment sans rien perdre.

### 3.2 L'accueil

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ 9 / 24 854 folios traités  ▓░░░░░░░░░░░░░       [ Reprendre : folio suivant à traiter → ] │ ← avancement
├──────────────────┬───────────────────────────────────────────────────────────────┤
│ FILTRES          │ 3 654 manuscrits affichés          [ Rechercher un manuscrit ] │
│ Avancement       │ Manuscrit │ Bibliothèque │ Folios traités │ Paires vérifiées │…  │
│ ( ) Tous         │ Q100486   │ Vaticane     │ 0 / 105        │ 164 / 328        │   │
│ ( ) À traiter    │ Q109774   │ Gallica (BnF)│ 0 / 16         │ 16 / 16          │   │
│ ( ) Traités      │ …                                                             │
│ Bibliothèque     │                                                               │
│ [x] Vaticane …   │                                                               │
│ Statistiques ▸   │                                                               │
│ Définitions ▸    │                                                               │
└──────────────────┴───────────────────────────────────────────────────────────────┘
```

- **Reprendre : folio suivant à traiter →** ouvre directement le prochain folio qui
  reste à faire. C'est la façon la plus simple de travailler.
- **Filtres** (à gauche) :
  - *Avancement* : tous les manuscrits, ceux qui restent **à traiter**, ou ceux déjà
    **traités** ;
  - *Bibliothèque numérique* : décochez les bibliothèques sur lesquelles vous ne
    travaillez pas. « Reprendre » et « Folio suivant à traiter » ne proposent alors que
    les manuscrits des bibliothèques cochées. La ligne **Aucun candidat proposé** regroupe
    les manuscrits pour lesquels l'appariement automatique n'a rien trouvé (voir § 5.6).
  - *Jeu d'entraînement* : **Seulement les manuscrits indexés** ne garde que les
    manuscrits dont des folios ont des labels TIMEL. Ce sont ceux qui serviront à
    l'entraînement : traitez-les en priorité si on vous le demande.
  - Les filtres sont gardés pendant votre session ; « Réinitialiser les filtres » les
    annule.
- **Rechercher** : tapez une partie de l'identifiant (ex. `Q213471`), de la cote (ex.
  `Douce`) ou du titre d'un manuscrit. La recherche porte sur tous les manuscrits ; la liste, elle, se complète au fur et à
  mesure que vous la faites défiler.
- Chaque ligne donne le **nom du manuscrit** (institution, cote, titre), ses **folios
  traités**, ses **folios liés** (folios qui ont au moins un liage validé ; ✓ quand tous
  les folios du manuscrit en ont un), ses paires vérifiées et ses folios sans candidat.
- Dans la liste, un badge signale les manuscrits à traiter en priorité : **aucun
  candidat** (rien n'a été trouvé automatiquement) ou **manifeste non testé** (un de ses
  manifestes n'a pas pu être consulté par l'appariement).
- Un clic sur un manuscrit ouvre son premier folio à traiter.
- En haut à droite, **Commentaires** liste tous les commentaires laissés ;
  **Paires rejetées** montre les paires jugées non valides.

### 3.3 La page d'un folio

C'est là que se fait tout le travail.

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ← Manuscrits  Q213471  Folio [1R ▾] 1/150    ‹ Précédent  Suivant ›  [Folio suivant à traiter →] │ A
├──────────────────────────────────────────────────────────────────────────────────┤
│ À faire sur ce folio : ① Donner un verdict à 5 candidats  ② Choisir le type de vue… │ B
├────────────────────────────┬─────────────────────────────────────────────────────┤
│ IMAGE SOURCE               │ CANDIDATS PROPOSÉS (6)                              │
│ base Images (EHESS)        │ ┌ Candidat 1 · fol. 1r ┐  ┌ Candidat 2 · [1]r ┐     │
│                            │ │ Bodleian · score 0,90│  │ Bodleian · 0,90    │     │ D
│   [image zoomable]         │ │   [image zoomable]   │  │  [image zoomable]  │     │
│                            │ │ VERDICT ✓ Valide ✕ … │  │ VERDICT …          │     │
│ TYPE DE VUE ( )( )( )      │ │ TYPE DE VUE ( )( )…  │  │ TYPE DE VUE …      │     │
│                            │ └──────────────────────┘  └────────────────────┘     │
│ ▸ Commentaire              │ ▸ Chercher une autre vue (ajouter à la main)        │ E
└────────────────────────────┴─────────────────────────────────────────────────────┘
              C
```

| Zone | Rôle |
|---|---|
| **A. Navigation** (reste en haut de l'écran) | Revenir aux manuscrits ; aller à un folio du manuscrit (le menu marque d'un ✓ les folios traités) ; folio précédent / suivant ; **Folio suivant à traiter →**, qui passe au vert quand le folio est traité. |
| **B. À faire sur ce folio** | Ce qu'il reste à faire, mis à jour à chaque clic. Devient vert : « ✓ Folio traité ». |
| **C. Image source** | L'image de la base Images (EHESS), sous le nom du manuscrit dont elle provient (institution, cote, titre) et sa cote Biblissima (↗ ouvre la notice), avec son type de vue, son **indexation TIMEL** (labels de la base, par grande catégorie ; le chemin complet au survol) et le commentaire du folio. Elle reste visible quand vous faites défiler les candidats. |
| **D. Candidats proposés** | Une carte par vue proposée : bibliothèque, score, position de l'image source, image, verdict, type de vue. La carte devient **verte** (Valide) ou **rouge** (Non valide). |
| **E. Chercher une autre vue** | Feuilleter un manuscrit numérisé pour ajouter une vue à la main, ou déclarer le folio introuvable. Ouvert d'office quand aucun candidat n'est valide. |

Dans les images : **molette** pour zoomer, **glisser** pour se déplacer, boutons pour
tourner l'image ou la voir en plein écran.

Sur la plupart des candidats, un **cadre pointillé jaune** montre où se trouve l'image
source dans la vue (calcul du prestataire). La ligne sous le titre du candidat le
résume :

- **Même cadrage que la source** : la vue montre la même chose que la source ;
- **Vue plus large que la source** : la vue contient la source (folio entier pour un
  détail, double page pour un folio) ; le cadre entoure la zone de la source ;
- **Ne montre qu'une partie de la source**, avec la part visible (ex. « 40 % ») : zoom
  plus serré, détail décalé, ou une seule page d'une double page. La vue est alors
  dézoomée pour montrer tout le cadre ; le bouton « maison » de la visionneuse revient à
  l'image.

Ce calcul est une aide : c'est votre œil qui tranche. Il manque pour les candidats
trouvés par leur seul libellé et pour les pages ajoutées à la main. La case **Montrer où
se trouve l'image source** (au-dessus des candidats) masque ou affiche les cadres. Sous chaque candidat, **Feuilleter le
manuscrit** ouvre le manuscrit numérisé (visionneuse Mirador) à la page du candidat,
pour voir les pages voisines.

## 4. Traiter un folio, pas à pas

### 4.1 Juger chaque candidat

Comparez l'image source (à gauche) à chaque candidat, puis cliquez :

- **✓ Valide** : le candidat montre **la même page, en tout ou en partie** : la page
  telle quelle ; une vue plus large qui la contient (le folio entier pour une source qui
  est un détail, la double page qui contient le folio) ; ou une partie seulement (détail
  plus serré ou décalé, l'une des deux pages d'une double page) ;
- **✕ Non valide** : autre page, autre manuscrit, ou ressemblance trompeuse (voir le cas
  de la transparence, § 5.4).

Validez **toutes** les vues correctes : un même folio peut avoir plusieurs vues valides
(détail, folio entier, double page, couleur, noir et blanc, autre numérisation). La
recette vise à valider **tous les liages possibles** ; le jeu de données d'entraînement
en sera tiré ensuite, grâce aux types de vue et à la position de la source.

Le **score** (de 0 à 1) mesure la ressemblance calculée par la machine. C'est un indice,
pas une preuve : un score élevé peut être faux, un score moyen peut être juste. Fiez-vous
à vos yeux (texte, décor, numéro de folio).

Vous pouvez changer un verdict à tout moment en cliquant sur l'autre bouton.

**Raccourci** : pour un candidat valide, il suffit de cocher son **type de vue** (§ 4.2) :
un candidat encore sans verdict devient aussitôt **Valide** (carte verte). Un candidat
déjà jugé « Non valide » le reste.

### 4.2 Indiquer le type de vue

Sous l'image source et sous chaque candidat, choisissez **un** type de vue :

| Type de vue | Quand le choisir | Code enregistré |
|---|---|---|
| **Folio entier** | La vue montre le folio complet (une seule page). | `plain` |
| **Détail** | La vue est un recadrage d'une partie du folio (miniature, initiale…). | `detail` |
| **Double page** | La vue montre deux pages en vis-à-vis. | `double_page` |
| **Détail du détail** | Sous un candidat seulement : l'image source est déjà un détail, et le candidat n'en montre qu'une partie (recadrage plus serré ou décalé). Ce bouton n'apparaît que lorsque l'image source est typée « Détail ». | `detail_zoom` |

- Le type de vue est **obligatoire pour l'image source et pour les candidats valides**,
  facultatif pour un candidat non valide (ses boutons sont alors grisés).
- Cocher le type d'un candidat **sans verdict le valide** du même coup : inutile de
  cliquer ensuite sur « ✓ Valide ». Retirer le type ne retire pas le verdict ; pour un
  candidat non valide, cocher un type ne change pas le verdict.
- Un seul type par image : en choisir un remplace le précédent ; cliquer à nouveau sur le
  type choisi le retire.
- Le type appartient à l'image : si une image apparaît sur plusieurs folios, il est déjà
  coché partout. Vérifiez simplement qu'il est juste.

### 4.3 Chercher une autre vue (ajout manuel)

Ouvrez le bloc **Chercher une autre vue** (sous les candidats) quand :

- le folio n'a **aucun candidat**, ou tous sont **non valides** ;
- une **meilleure vue** existe : le folio entier alors qu'on n'a qu'un détail, une vue
  **en couleur** alors qu'on n'a que du gris, la **page simple** alors qu'on n'a qu'une
  double page, une **autre numérisation** de meilleure qualité ;
- la source est une **double page**, ou un détail **à cheval sur deux folios**, et il
  manque l'une des deux pages.

Comment faire :

1. **Ouvrir un manuscrit numérisé**, de l'une de ces deux façons :
   - cliquez sur l'un des boutons **Manifestes de ce manuscrit** : les numérisations déjà
     connues pour ce manuscrit, avec le nombre de candidats qu'elles ont donnés, ou
     « aucun candidat » (testée sans résultat), ou « non testé » (l'appariement n'a pas
     pu la consulter : à vérifier à la main) ;
   - ou collez dans le champ l'adresse d'une **autre numérisation**, puis cliquez sur
     **Ouvrir**. Cela peut être l'adresse d'un manifeste IIIF, ou simplement celle d'une
     page de Gallica, de la Vaticane, de la Bodleian ou de la BSB (Munich), copiée depuis
     la barre d'adresse du navigateur. L'application retrouve alors le manifeste et,
     quand l'adresse l'indique, ouvre directement la bonne page. Par exemple,
     `https://www.digitale-sammlungen.de/en/view/bsb00162595?page=7` ouvre la page 7 de
     cette numérisation.
2. **Naviguer** jusqu'à la bonne page dans la visionneuse (flèches, ou vignettes en bas).
   Quand une page du manuscrit numérisé porte le numéro du folio source (par exemple
   « fol. 012v » pour le folio 12V), la visionneuse s'ouvre directement dessus ; c'est
   indiqué sous le champ (« ouvert à la page … »). La page affichée est rappelée sous la
   visionneuse : « Page affichée : … ».
3. Choisir son **type de vue**, puis cliquer sur **Ajouter cette page comme candidat
   valide**. La page s'ajoute aux candidats, déjà validée.
4. Recommencer pour chaque vue à ajouter (par exemple les deux pages d'une double page).

Une page ajoutée par erreur se retire avec **Retirer ce candidat ajouté à la main**, sous
sa carte.

> **Où trouver d'autres numérisations ?** Le portail
> [Biblissima](https://portail.biblissima.fr/) recense les numérisations d'un
> manuscrit (cherchez sa cote). Les sites des bibliothèques affichent aussi un lien vers
> le manifeste IIIF (souvent signalé par le logo IIIF).

### 4.4 Rien trouvé : déclarer le folio introuvable

Si, après recherche, aucune vue n'existe, cliquez sur **Déclarer le folio introuvable**
(en bas du bloc « Chercher une autre vue »). L'image de la base Images sera conservée, et
le folio compte comme traité.

- Ce bouton n'apparaît que si aucun candidat n'est valide.
- **Annuler** revient sur la déclaration. Ajouter plus tard une vue à la main l'annule
  aussi.

### 4.5 Commenter

Le bloc **Commentaire**, sous l'image source, sert à signaler ce qui mérite l'attention :
un doute, deux notices pour le même folio, le choix de la meilleure vue parmi plusieurs,
une image qui ne s'affiche pas…

1. Saisissez **vos initiales** : elles sont retenues pour la suite de la session.
2. Écrivez votre commentaire, puis cliquez sur **Enregistrer le commentaire**.

L'application enregistre le commentaire signé, sous la forme `recette@LC=votre commentaire`
(convention de la recette) : vous n'avez pas à taper ce préfixe. Un folio a un seul
commentaire, que vous pouvez modifier ou supprimer. La page **Commentaires** (en haut à
droite) les liste tous.

### 4.6 Passer au folio suivant

Les clics ne vous font pas changer de page : vous restez sur le folio tant que vous en
avez besoin (types de vue, recherche, commentaire). Quand le bandeau indique
**✓ Folio traité**, le bouton **Folio suivant à traiter →** passe au vert : cliquez-le.
Il saute les folios déjà traités.

## 5. Cas d'usage (exemplier)

Ces exemples viennent de la recette menée avec le prestataire. Les liens ouvrent
l'application. Les candidats proposés peuvent changer d'une livraison à l'autre : retenez
surtout **le type de situation** et **la conduite à tenir**.

| Cas | Situation | Conduite à tenir |
|---|---|---|
| 5.1 | Cas simples : même folio, ou folio entier pour un détail | Valide ; vérifier qu'il n'y a pas mieux |
| 5.2 | Doutes sur la source : meilleure version, double page, deux notices | Valide + ajouter ce qui manque ; commenter |
| 5.3 | Cas difficiles : détail, gris, double page en sortie | Valide + chercher le folio entier, la couleur, la page simple |
| 5.4 | Faux amis : transparence, page voisine | Non valide ; chercher la bonne page |
| 5.5 | Aucun candidat | Chercher ; sinon déclarer introuvable |
| 5.6 | Manuscrit sans aucun candidat, manifeste non testé | Chercher dans les manifestes proposés ; sinon déclarer introuvable |

### 5.1 Cas simples

**Folio entier → folio entier.** La source montre le folio complet, le candidat aussi :
**Valide** ; type « Folio entier » pour les deux. Vérifiez seulement qu'il n'existe pas
une meilleure version (couleur, définition), voir § 5.2.

**Détail → folio entier** —
[Q211775, folio 6V](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q211775/10)

- La source est un détail ; on récupère le folio entier qui le contient, et d'autres vues
  du même détail (trois versions de l'image).
- **Valider les trois vues** et les conserver.
- Types : source « Détail » ; folio entier « Folio entier » ; vues recadrées « Détail »
  (ou « Détail du détail » si le candidat recadre plus serré que la source).
- Le folio contient une autre image : l'indexation porte sans doute sur le seul détail.

### 5.2 Doutes sur l'image source

**Une meilleure version existe ailleurs** —
[Q263737, folio 1V](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q263737/0)

- Le candidat est juste, mais une **meilleure vue (en couleur)** existe dans une autre
  numérisation :
  [BSB, bsb00162595, page 7](https://www.digitale-sammlungen.de/en/view/bsb00162595?page=7).
- **Valider** le candidat, puis **ajouter** la meilleure vue (§ 4.3 : coller cette
  adresse dans le champ « Autre numérisation »).

**La source est une double page** —
[Q305189|Q305190, folio 13V_14](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q305189%7CQ305190/7)

- La source montre deux pages ; un seul folio ferait perdre du contexte.
- Chercher d'abord une vue de la **double page** ; sinon, il faut **les deux folios**
  (ici 13v et 14r) : les valider, ou ajouter celui qui manque.
- Types : source « Double page » ; chaque folio « Folio entier ».

**Un détail à cheval sur deux folios.** Même conduite : il faut les deux folios.

**Meilleur folio et meilleur détail plus loin dans la numérisation** —
[Q213471, folio 1R](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/1)

- Une meilleure vue du folio se trouve **trois images plus loin**, un meilleur détail
  **deux images plus loin** (utilisez « Feuilleter le manuscrit »).
- Valider les candidats justes et **ajouter** le meilleur folio et le meilleur détail.

**Deux notices pour un même folio** —
[Q213471, folio 1R (notice 1)](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/0)
et [notice 2](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/1)

- La base Images peut avoir **une notice par détail** d'un même folio : deux images
  sources différentes renvoient au même folio.
- Traiter chaque notice normalement, et **laisser un commentaire** (risque pour
  l'indexation).

### 5.3 Cas difficiles

**Détail → détail : chercher le folio entier** —
[Q213471, folio 149R](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/116) ·
[Q214631, folio 3R](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q214631/2)

- Source et candidat sont des détails. Cherchez une vue du **folio entier**, puis une
  autre numérisation du manuscrit.
- Si rien n'existe, le détail est le bon appariement : **Valide**.
- Dans le premier exemple, deux vues différentes du même détail existent : valider les
  deux.

**Folio entier → détail : ajouter le folio entier** —
[Q211230, folio 119R](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q211230/11) ·
[Q211230, folio 68V](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q211230/6)

- La source est un folio entier, le candidat un détail.
- **Valider** le détail, chercher le folio entier (il existe) et l'**ajouter** : on
  conserve les deux vues.

**Vue en gris : chercher la couleur** —
[Q49113, folio 61V](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q49113/13)

- Le candidat est en niveaux de gris. Une numérisation **en couleur** existe :
  [Gallica, btv1b84546920, vue 128](https://gallica.bnf.fr/ark:/12148/btv1b84546920/f128.item)
  (voir aussi la
  [notice Biblissima](https://portail.biblissima.fr/fr/ark:/43093/mdata087c3b48f4cd5860fae474380031068973f90839)).
- **Valider** la vue en gris et **ajouter** la vue en couleur.

**Détail → double page : chercher la page simple** —
[ms_003079819003675913, folio 244R](https://dev.chartes.psl.eu/odil-data-aug-check-app/ms_003079819003675913/122)

- La source est un détail, le candidat une double page : gênant, car l'indexation porte
  sur un seul folio.
- **Valider** la double page, chercher le **folio simple** (il existe) et l'**ajouter** :
  on conserve les deux vues.

**Double page en gris** —
[ms_004782184005707768, folio 22V](https://dev.chartes.psl.eu/odil-data-aug-check-app/ms_004782184005707768/10)

- Chercher une **version en couleur** du manuscrit et le **folio simple** ; conserver
  l'ensemble des vues trouvées.
- Indiquer dans le commentaire la meilleure version, ici
  [Gallica, btv1b52526878j, vue 48](https://gallica.bnf.fr/ark:/12148/btv1b52526878j/f48.item).

**Plusieurs vues valides ?** Conservez-les toutes. Si l'une est nettement la meilleure
(folio entier, couleur, définition), signalez-la dans le commentaire.

### 5.4 Faux amis

**La transparence** —
[Q305477, folio 213R](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q305477/202)

- Une page peut ressembler à la source parce que l'image de l'autre face du feuillet se
  voit **par transparence**. Vérifiez le texte (à l'endroit ou en miroir ?) et le numéro
  du folio.
- Lors des premières recettes, le candidat proposé pour ce folio était ainsi **Non
  valide**. Vérifiez de la même façon le candidat de la livraison actuelle.

**La page voisine.** Le candidat montre la page d'avant ou d'après : **Non valide**, puis
cherchez la bonne page avec « Chercher une autre vue » (elle est souvent juste à côté).

### 5.5 Aucun candidat

[Q305477, folio 134R](https://dev.chartes.psl.eu/odil-data-aug-check-app/Q305477/122)

- Lors des premières recettes, le candidat proposé était « clairement à côté » ; il a été
  retiré, et ce folio n'a plus de candidat.
- Le bloc « Chercher une autre vue » est ouvert d'office, sur le manifeste du manuscrit
  (bouton sous « Manifestes de ce manuscrit ») : cherchez-y la page, puis dans d'autres
  numérisations.
- Si rien n'existe : **Déclarer le folio introuvable**.

### 5.6 Manuscrits sans aucun candidat

Pour 36 manuscrits, l'appariement automatique n'a trouvé **aucun candidat**, alors que
leurs manifestes ont été testés. Le filtre **Aucun candidat proposé** (Bibliothèque
numérique) les regroupe, et un badge « aucun candidat » les signale dans la liste.

- Sur leurs folios, le bloc « Chercher une autre vue » est ouvert d'office, avec les
  manifestes testés par le prestataire : le premier est déjà chargé, à la page du folio
  quand son libellé la désigne.
- Cherchez la page, ajoutez-la comme candidat valide ; sinon, déclarez le folio
  introuvable.
- Deux manuscrits n'ont qu'un folio, sans image dans la base Images (Q274621,
  ms_005535205006606535) : rien ne peut être comparé, déclarez le folio introuvable.

**Manifeste non testé** — Q53023 : l'un de ses cinq manifestes
([Gallica, btv1b10077206p](https://gallica.bnf.fr/iiif/ark:/12148/btv1b10077206p/manifest.json))
n'a pas pu être consulté par l'appariement automatique. Son bouton, marqué « non testé »,
permet de l'ouvrir : vérifiez s'il contient des vues des folios de ce manuscrit.

## 6. Récapitulatif des règles

| Ce que montre le candidat | Verdict | À faire en plus |
|---|---|---|
| La même page (folio entier) | ✓ Valide | Vérifier qu'il n'existe pas mieux (couleur, définition) |
| Le folio entier qui contient le détail source | ✓ Valide | — |
| Un détail de la page | ✓ Valide | Chercher le folio entier et l'ajouter |
| Une vue en gris | ✓ Valide | Chercher une vue en couleur et l'ajouter |
| Une double page | ✓ Valide | Chercher le folio simple et l'ajouter (sauf si la source est elle-même une double page) |
| Un seul des deux folios d'une source double page | ✓ Valide | Ajouter l'autre folio (ou la double page) |
| Une partie seulement d'une source qui est un détail (zoom, détail décalé) | ✓ Valide | Type « Détail du détail » |
| Une autre page, un autre manuscrit, la transparence | ✕ Non valide | Chercher la bonne page |
| Aucun candidat, ou aucun valide | — | Chercher ; sinon déclarer le folio introuvable |

Dans tous les cas : un **type de vue** pour l'image source et pour chaque vue valide, et un
**commentaire** en cas de doute.

## 7. Questions fréquentes

**Une image reste noire ou affiche « Image introuvable ».** Le serveur de la bibliothèque
(ou celui de l'École des chartes pour l'image source) est lent ou indisponible.
Rechargez la page un peu plus tard. Si le problème persiste, laissez un commentaire et
passez au folio suivant ; le folio restera « à traiter ».

**Le cadre pointillé est absent, ou mal placé.** Il n'existe que pour les candidats
trouvés par comparaison d'images. Le calcul peut se tromper : fiez-vous à l'image, et
signalez le cas en commentaire s'il vous semble utile.

**Je me suis trompé de verdict.** Cliquez sur l'autre bouton : le dernier choix compte.

**J'ai coché un type de vue et le candidat est devenu vert.** C'est voulu : cocher le type
d'un candidat sans verdict le valide. S'il n'est pas bon, cliquez sur « ✕ Non valide ».

**J'ai ajouté une mauvaise page.** Cliquez sur « Retirer ce candidat ajouté à la main »,
sous sa carte.

**Un type de vue est déjà coché alors que je n'ai rien fait.** L'image apparaît sur un
autre folio, où elle a déjà été typée. Vérifiez qu'il est juste.

**Le bouton « Détail du détail » n'apparaît pas.** Il n'est proposé que lorsque l'image
source est typée « Détail ». Choisissez d'abord le type de l'image source.

**Ma session a expiré.** Reconnectez-vous : tout ce que vous aviez fait est enregistré.

**« Folio suivant à traiter » saute des folios.** C'est normal : il passe les folios déjà
traités, et les manuscrits des bibliothèques décochées dans les filtres de l'accueil.

## 8. Glossaire

| Terme | Définition |
|---|---|
| **Base Images (EHESS)** | Base iconographique indexée qui sert de vérité terrain ; ses images sont les images sources. |
| **Folio / image source** | Une image de la base Images, affichée à gauche (ex. folio 12V, identifiant `ahloma_…`). |
| **Candidat** | Une vue d'une bibliothèque numérique proposée pour le folio. |
| **Appariement / paire** | Le lien entre un folio et un candidat : c'est ce que vous jugez. |
| **Canvas IIIF** | Une page d'un manuscrit numérisé, dans le standard IIIF utilisé par les bibliothèques. |
| **Manifeste IIIF** | Le fichier qui décrit un manuscrit numérisé et la liste de ses pages ; c'est ce qu'ouvre la visionneuse. |
| **Mirador** | La visionneuse qui permet de feuilleter un manuscrit numérisé. |
| **Labels TIMEL** | L'indexation de l'image source dans la base Images (personnages, objets, lieux, thèmes…), selon le thésaurus TIMEL. Elle aide à comprendre ce que montre l'image, par exemple pour juger un détail. |
| **Score** | Ressemblance entre la source et le candidat calculée par la machine (de 0 à 1) : un indice, pas une preuve. |
| **Folio lié** | Un folio qui a au moins un liage validé (candidat jugé Valide, ou vue ajoutée à la main). |
| **Folio traité** | Chaque candidat a un verdict ; la source et les candidats valides ont un type de vue ; le folio a un candidat valide ou a été déclaré introuvable. |

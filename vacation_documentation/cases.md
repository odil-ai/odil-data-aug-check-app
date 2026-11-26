---
title: Untitled

---

## Cases

Définitions :

- crop : l’image est un crop d’un folio
- folio : l’image du folio entier
- double folio : l’image de la double pleine page


Cas faciles à valider :

|   | sortie | entrée |
|---|--------|--------| 
|a  |folio   |folio   |
|b  |folio   |crop    |


MAIS des doutes liés à l’image source :

- a1. le folio est-il le meilleur disponible ?
- a2. la source peut-être un double folio => on veut les 2 folios
- b1. le crop source peut-être à cheval sur 2 folios => on veut les 2 folios


MAIS risque pour la tache d’indexation :

- b2. la base image peut avoir 2 notices pour un même folio (une fiche d’indexation pour chaque crop)
- exemple: https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/0


Cas difficiles :

|   | sortie       | vérification                                                        |
|---|--------------|---------------------------------------------------------------------| 
|c  | crop         | existe-t-il un folio ?                                              |
|d  | folio gris   | existe-t-il un folio couleur ?                                      |
|e  | double folio | la source est-elle un double folio ? Sinon, existe-t-il un folio ?  |




En sortie, on se lie à :

- un détail => vérifier qu’il n’existe pas une vue du folio entier
- un double folio (pour un détail ou un folio) => vérifier qu’il n’existe pas une vue du folio simple
- on a du gris => vérifier qu’il n’existe pas une version couleur
- on a plusieurs vues (sur une ou plusieurs :
1. tout conserver
2. repérer la "meilleure" : folio entier, couleurs, définition





## a. folio

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q305477/122

- clairement à côté

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : NOT VALID (toujours a coté)
avec score à 0.46 : NOT VALID (retire le mauvais canvas)

## a. folio

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q211775/10

- on récupère le folio pour le crop ; le folio contient une autre image
- 3 versions de l’image
- conserver les 3 dans ce cas

RECETTE du 16/10/2026 :  VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID toujours OK

NB. l’indexation porte sans doute sur le seul détail

## a1. folio (folio > folio)

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q263737/0

- existe-t-il une meilleure version (couleurs) du folio ? Oui : dans une autre num
- https://www.digitale-sammlungen.de/en/view/bsb00162595?page=7
- meilleure vue dans une meilleure num


RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID toujours OK

## a2. folio (double folio > folio)

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q305189%7CQ305190/7

- la source est un double folio => on perd du contexte
- existe-t-il une vue du double folio ?
- sinon, sortir les 2 folios

RECETTE du 16/10/2026 :  NOT VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID toujours OK
- renvoyer les 2 folios !


## b. folio (crop > folio)

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/1

- existe-t-il une meilleure version du folio ? Oui : 3 images plus loin
- existe-t-il un crop de meilleure qualité ? Oui : 2 images plus loin

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID toujours OK
- meilleur folio
- meilleur détail


## c. crop (crop > crop)

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q213471/116

- rechercher le folio
- il n’existe pas => c’est le bon match

RECETTE du 16/10/2026 : VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID mais ramene du bruit
NB: cas étonnant => 2 vues différentes du même détail


## c. crop (crop > crop)

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q214631/2

- la source est un crop
- rechercher le folio => n’existe pas
- rechercher une autre version du ms => n’existe pas

RECETTE du 16/10/2026 : VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID

## c. crop (folio > crop)

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q211230/11
https://dev.chartes.psl.eu/odil-data-aug-check-app/Q211230/6

- la source est un folio !
- rechercher le folio => existe

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID
NB. on souhaite conserver les 2 vues (folio et crop)

## d. folio gris

https://dev.chartes.psl.eu/odil-data-aug-check-app/Q49113/13

- rechercher une num en couleur : existe (https://gallica.bnf.fr/ark:/12148/btv1b84546920/f128.item)
- cf https://portail.biblissima.fr/fr/ark:/43093/mdata087c3b48f4cd5860fae474380031068973f90839

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID

## e. double folio (crop > double folio)

https://dev.chartes.psl.eu/odil-data-aug-check-app/ms_003079819003675913/122

- la source est un crop, on otient un double folio
- pose pb car l’indexation porte sur un seul folio (sur les deux)
- trouver le folio : il existe

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : VALID
avec score à 0.46 : VALID
NB. On conserverait les 2 vues ?


## d+e. double folio gris

https://dev.chartes.psl.eu/odil-data-aug-check-app/ms_004782184005707768/10

- rechercher meilleure version du ms (une version couleur ?)
- rechercher le folio simple
- conserver l’ensemble des liages
- retenir la meilleure version : https://gallica.bnf.fr/ark:/12148/btv1b52526878j/f48.item.r=BnF

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : VALID 
avec score à 0.46 : VALID 

## Bad match pas évidents

- transparence : https://dev.chartes.psl.eu/odil-data-aug-check-app/Q305477/202

RECETTE du 16/10/2026 : NOT VALID
RECETTE du 06/11/2026 : NOT VALID (meme mss que 1)
avec score à 0.46 : VALID




On distingue l'image source (fourni par ahloma) qui s'affiche à gauche dans l'app de recette et la ou les images cibles (canvas IIIF) qui ont été appareillés. 

tags : 

plain 
plain_recto : seulement si l'image source est une double page
folio_verso : seulement si l'image source est une double page
detail
detail_zoom
double


Il reste :

- faire la total 
- relancer sur les mss manquants
- script de telechargement des images + doc
- recherche de silo de données (biblissima + data.bnf.fr + oai pmh + wikidata) + type de métadonnées qu'on peut trouver + script de récupération ? 

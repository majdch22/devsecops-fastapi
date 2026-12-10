# 1. Etat initial du projet (avant DevSecOps)

> Ce document fige l'etat de l'application **avant** toute intervention de
> securite. Il sert de point de comparaison : chaque vulnerabilite relevee dans
> [`03-findings.md`](03-findings.md) part de cet etat, et chaque correction
> apportee dans [`04-corrections.md`](04-corrections.md) y fait reference.

## 1.1 Origine du code

L'application support est l'API **FastAPI** developpee pendant les TP du module
*Plateforme collaborative et integration continue*. L'historique Git complet du
TP2 et du TP3 a ete conserve dans ce depot :

| Commit | Apport |
|---|---|
| `8522942` | Endpoint `/soustraction` + test unitaire + premier pipeline CI |
| `8fe6017` | Jobs `coverage` et `pylint` ajoutes au pipeline |
| `887b131` | Compte-rendu du TP3 |
| `cc345b6` | Correction du decompte pylint, seuil de couverture non masque |

Le projet DevSecOps **ajoute une couche de securite** par-dessus ce pipeline
d'integration continue existant ; il ne le remplace pas.

## 1.2 L'application

`main.py` : une API de calcul et de gestion d'items en memoire, 8 endpoints.

| Methode | Route | Role | Authentification |
|---|---|---|---|
| GET | `/` | Verifie que l'app tourne | aucune |
| GET | `/addition` | `a + b` | aucune |
| GET | `/soustraction` | `a - b` | aucune |
| GET | `/greeting` | Salutation + **hostname et IP du serveur** | aucune |
| POST | `/multiply` | `a * b` | aucune |
| POST | `/divide` | `a / b`, 400 si `b = 0` | aucune |
| GET | `/items` | Liste les items en memoire | aucune |
| DELETE | `/remove/{id}` | **Supprime** un item, 404 si absent | aucune |

Point notable des le depart : **aucun endpoint n'est authentifie**, y compris
l'operation destructrice `DELETE /remove/{id}`.

## 1.3 La chaine d'integration continue existante

`.github/workflows/ci.yml`, trois jobs :

| Job | Stage equivalent | Role |
|---|---|---|
| `pylint` | `code_quality` | Score de qualite du code — s'execute en premier |
| `run-test` | `test` | `pytest -v` + rapport JUnit XML en artefact |
| `calculate-coverage` | `test` | Couverture, seuil `--cov-fail-under=90` |

Resultats atteints au TP3 : **pylint 10.00/10**, **couverture >= 90 %**,
14 tests unitaires verts.

> **A retenir pour le rapport.** Ce pipeline mesure la *qualite* et la
> *correction fonctionnelle* du code. Il ne mesure **aucun** aspect de securite.
> Un score pylint de 10/10 coexiste sans aucune contradiction avec une
> configuration CORS permissive, une image de conteneur truffee de CVE et une
> API totalement ouverte. C'est precisement ce vide que le projet DevSecOps
> vient combler.

## 1.4 Surface d'attaque identifiee a la lecture

Avant meme de lancer un outil, une relecture manuelle signale quatre zones a
verifier. Les scanners confirmeront (ou non) chacune d'elles — c'est la
difference entre une intuition et une preuve.

| # | Zone | Hypothese a verifier | Outil attendu |
|---|---|---|---|
| A | `main.py` — middleware CORS | `allow_origins=["*"]` combine a `allow_credentials=True` | Semgrep (SAST) |
| B | `main.py` — `/greeting` | Divulgation du hostname et de l'IP interne du serveur | Revue manuelle / ZAP |
| C | `main.py` — `/remove/{id}` | Operation destructrice sans authentification | ZAP (DAST) |
| D | `requirements.txt` | Dependances **non epinglees** : build non reproductible | Trivy (SCA) |

## 1.5 Ce qui manquait pour pouvoir scanner

L'outillage DevSecOps a des prerequis que le TP3 n'avait pas :

| Manque | Consequence |
|---|---|
| Pas de `Dockerfile` | Trivy *image* n'a rien a scanner, ZAP n'a rien a attaquer |
| Pas de `.dockerignore` | `.git/` et les artefacts locaux partent dans l'image |
| Pas de `docker-compose.yml` | Impossible de lancer l'app dans le pipeline pour le DAST |
| `requirements.txt` non epingle | L'analyse de composition (SCA) est inoperante |

Un **`Dockerfile` v1 volontairement naif** a donc ete ecrit en premier : il
represente ce qu'un developpeur produit sans revue de securite (image complete,
execution en `root`, `COPY . .`, pas de `HEALTHCHECK`). Il n'est pas une
vulnerabilite inventee pour les besoins de la demonstration : c'est le point de
depart realiste que les scanners vont mesurer, puis que la version durcie
corrigera.

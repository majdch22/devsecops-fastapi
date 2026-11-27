# TP3 — Intégration Continue

Application **FastAPI** servant de support au TP3 du module *Plateforme
collaborative et intégration continue* (DevOps, ISIMS). Le TP3 part du code du
TP2 et y ajoute une fonctionnalité testée, la mesure de la couverture de code,
l'analyse de la qualité du code, et l'automatisation de l'ensemble dans un
pipeline d'intégration continue.

> **Note sur la plateforme.** L'énoncé décrit GitLab CI (`.gitlab-ci.yml`,
> *stages*, *merge requests*). Le projet de l'équipe étant hébergé sur GitHub,
> le pipeline est implémenté avec **GitHub Actions**
> (`.github/workflows/ci.yml`). Les notions se correspondent une à une :
> un *stage* devient un job, l'ordre entre stages est exprimé par `needs:`,
> et une *merge request* est une *pull request*.

## Endpoints

| Méthode | Route | Exemple | Réponse |
|---|---|---|---|
| GET | `/` | `/` | `{"message": "it works !"}` |
| GET | `/addition` | `/addition?a=7&b=5` | `{"result a+b=": 12, "developer": "Dev1"}` |
| GET | `/soustraction` | `/soustraction?a=5&b=3` | `{"result a-b=": 2, "developer": "Dev1"}` |
| GET | `/greeting` | `/greeting?name=Majd` | message + `developer`, `hostname`, `IP` |
| POST | `/multiply` | `{"a": 6, "b": 7}` | `{"result a*b=": 42.0, "developer": "Dev1"}` |
| POST | `/divide` | `{"a": 10, "b": 4}` | `{"result a/b=": 2.5, "developer": "Dev2"}` — `400` si `b = 0` |
| GET | `/items` | `/items` | liste des items en mémoire |
| DELETE | `/remove/{id}` | `/remove/1` | `{"deleted": 1, ...}` — `404` si absent |

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / macOS

pip install -r requirements.txt
```

## Lancer l'application

```bash
uvicorn main:app --reload
```

- API : <http://127.0.0.1:8000>
- Swagger UI : <http://127.0.0.1:8000/docs>

## Travail réalisé dans le TP3

### 1. Nouvelle fonctionnalité + test unitaire

L'endpoint `GET /soustraction` est construit sur le modèle de `/addition`
(branche `feature/soustraction-with-unit-tests`). Son test unitaire est écrit
avec le `TestClient` de FastAPI, comme indiqué dans la
[documentation officielle](https://fastapi.tiangolo.com/tutorial/testing/).

```bash
pytest -v
```

### 2. Couverture de code

```bash
# couverture dans le terminal
pytest -v --cov=main

# rapports XML + HTML (htmlcov/index.html montre les lignes non couvertes)
pytest -v --cov=main --cov-report=term --cov-report=xml:coverage.xml --cov-report=html
```

La suite couvre chaque route, **les deux branches** de `/divide` (quotient et
division par zéro) et de `/remove/{id}` (succès et 404), la validation d'un
paramètre invalide, ainsi que le repli de `current_ip()` sur `127.0.0.1`
lorsque la machine n'a pas d'accès réseau. Le pipeline échoue si la couverture
passe sous **90 %** (`--cov-fail-under=90`).

### 3. Qualité du code

```bash
pylint main.py test_main.py
```

Score de départ : **7.20/10**, soit 14 avertissements. Corrections appliquées
pour atteindre **10.00/10** :

| Code | Avertissement | Nombre |
|---|---|---|
| `C0114` | Docstring de module manquante | 2 |
| `C0115` | Docstring de classe manquante (`Operands`, `Item`) | 2 |
| `C0116` | Docstring de fonction manquante (8 dans `main.py`, 1 dans `test_main.py`) | 9 |
| `W0611` | Import inutilisé (`Query`) | 1 |

Le score maximal est obtenu **sans fichier de configuration ni directive
`# pylint: disable`** : tous les avertissements ont été corrigés dans le code.

### 4. Pipeline d'intégration continue

`.github/workflows/ci.yml` enchaîne trois jobs :

| Job | Équivalent *stage* | Rôle |
|---|---|---|
| `pylint` | `code_quality` | Score de qualité du code — s'exécute **en premier** |
| `run-test` | `test` | `pytest -v` + rapport JUnit XML publié en artefact |
| `calculate-coverage` | `test` | Couverture, seuil 90 %, rapports XML et HTML en artefacts |

`run-test` et `calculate-coverage` déclarent `needs: pylint` : les tests ne
tournent pas tant que la qualité du code n'est pas validée.

## Workflow collaboratif

```bash
git checkout -b feature/ma-fonctionnalite
# ... développer + tester en local ...
git add .
git commit -m "Décrire le changement"
git push -u origin feature/ma-fonctionnalite
# puis ouvrir une Pull Request et merger une fois le pipeline vert
```

Les tests, la couverture et l'analyse de qualité tournent automatiquement à
chaque `push` et à chaque *pull request* : c'est l'intégration continue.

# 4. Corrections apportees

> Chaque section reference l'identifiant du finding qu'elle ferme dans
> [`03-findings.md`](03-findings.md). Les corrections sont regroupees dans la
> branche `fix/durcissement-securite` et fusionnees par Pull Request, de sorte
> que **le pipeline de securite s'applique a la correction elle-meme**.

## 4.1 Tableau de suivi

| ID | Vulnerabilite | Correction | Verifie par |
|---|---|---|---|
| VULN-01 | CORS permissif avec credentials | Origines explicites, joker impossible | Semgrep + 3 tests |
| VULN-02 | Suppression sans authentification | Cle API obligatoire sur `DELETE` | Semgrep (regle maison) + 2 tests |
| VULN-03 | Divulgation hostname / IP | Champs retires de la reponse publique | Semgrep (regle maison) + 1 test |
| VULN-04 | Dependances non epinglees | Versions exactes, separation exec / dev | Trivy, pip-audit |
| VULN-05 | Conteneur en `root` | Utilisateur `appuser` non privilegie | Trivy config |
| VULN-06 | Outils de dev en production | Build multi-etapes | Trivy image |
| VULN-07 | Image de base complete | Base `slim` + multi-etapes | Trivy image, taille de l'image |
| VULN-08 | `COPY . .` embarquait `.git` | `COPY` cible + `.dockerignore` | Inspection de l'image |
| VULN-09 | Pas de `HEALTHCHECK` | `HEALTHCHECK` defini | Trivy config |
| VULN-10 | En-tetes de securite absents | Middleware dedie, 6 en-tetes | OWASP ZAP + 1 test |
| VULN-11 | `uv.lock` obsolete : 1 CVE critique | Source de verite unique : `uv.lock` supprime, deps retirees de `pyproject.toml` | Trivy fs |
| VULN-12 | Image de base en retard : 9 CVE HIGH | `apt-get upgrade` au build | Trivy image : **9 HIGH -> 0** |

---

## 4.2 VULN-01 — Politique CORS

### Avant

```python
allow_origins=["*"],
allow_credentials=True,
allow_methods=["*"],
allow_headers=["*"],
```

### Apres

```python
ORIGINES_AUTORISEES = [
    origine.strip()
    for origine in os.getenv(
        "CORS_ALLOW_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origine.strip() and origine.strip() != "*"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINES_AUTORISEES,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)
```

Trois choix meritent d'etre expliques :

1. **Le joker est filtre dans la comprehension de liste**, pas seulement absent
   de la valeur par defaut. La configuration passe par une variable
   d'environnement : sans ce filtre, un `CORS_ALLOW_ORIGINS="*"` pose en
   production reintroduirait la faille sans que rien ne l'empeche. La
   correction doit resister a une mauvaise configuration future, pas seulement
   corriger la valeur du jour.
2. **Les methodes et en-tetes sont enumeres** au lieu d'etre ouverts : seuls
   `GET`, `POST` et `DELETE` sont utilises par l'API.
3. **`allow_credentials=True` est conserve** : c'est le joker qui posait
   probleme, pas les credentials. Avec une liste d'origines explicite, la
   combinaison est sure.

---

## 4.3 VULN-02 — Authentification des operations destructrices

### Apres

```python
CLE_API = os.getenv("API_KEY") or secrets.token_urlsafe(32)


def verifier_cle_api(x_api_key: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_api_key, CLE_API):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cle API absente ou invalide",
            headers={"WWW-Authenticate": "ApiKey"},
        )


@app.delete("/remove/{item_id}", dependencies=[Depends(verifier_cle_api)])
def remove(item_id: int) -> dict:
    ...
```

Deux details qui font la difference entre une protection reelle et une
protection apparente :

**`secrets.compare_digest` et non `==`.** Une comparaison de chaines classique
s'arrete au premier caractere different. Le temps de reponse revele donc
combien de caracteres initiaux etaient corrects, et un attaquant reconstruit la
cle caractere par caractere en mesurant ce temps. `compare_digest` compare en
temps constant.

**Echec en mode ferme.** Si `API_KEY` n'est pas definie, une cle aleatoire est
generee au demarrage. L'application demarre et reste utilisable en lecture,
mais les operations destructrices sont inaccessibles tant qu'aucune cle n'est
configuree. Un oubli de configuration ne doit jamais se traduire par un acces
ouvert.

---

## 4.4 VULN-03 — Divulgation d'informations d'infrastructure

`GET /greeting` ne renvoie plus que la salutation. La fonction `current_ip()`
est conservee — elle reste utile pour la supervision — mais n'est plus appelee
par aucune route publique.

---

## 4.5 VULN-04 et VULN-06 — Dependances

`requirements.txt` ne contient plus que les dependances **d'execution**,
epinglees :

```
fastapi==0.162.0
uvicorn==0.54.0
```

`requirements-dev.txt` ajoute l'outillage de developpement, lui aussi epingle.
Seul `requirements.txt` est installe dans l'image.

Le benefice n'est pas seulement la reproductibilite : **c'est l'epinglage qui
rend l'analyse de composition possible**. Trivy et pip-audit comparent des
versions a une base de CVE ; sans version, il n'y a rien a comparer, et le
« 0 vulnerabilite » obtenu avant correction signifiait « analyse impossible ».

---

## 4.6 VULN-05 a VULN-09 — Le `Dockerfile`

### Avant (v1, 1.74 Go)

```dockerfile
FROM python:3.12
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Apres (v2 durci, build multi-etapes)

```dockerfile
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
RUN groupadd --system --gid 1001 appgroup \
 && useradd --system --uid 1001 --gid appgroup \
            --no-create-home --shell /usr/sbin/nologin appuser
WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=appuser:appgroup main.py .
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Mesure | Finding ferme | Effet |
|---|---|---|
| Base `slim` | VULN-07 | Supprime compilateurs, `git`, `curl` et les bibliotheques de developpement |
| Build multi-etapes | VULN-06 | `pip`, caches et outils de build restent dans l'etape jetable |
| `USER appuser` | VULN-05 | Le processus ne tourne plus en `root` |
| `COPY main.py` + `.dockerignore` | VULN-08 | `.git/` et les tests n'entrent plus dans l'image |
| `HEALTHCHECK` | VULN-09 | L'orchestrateur detecte une application figee |

Le compte `appuser` est cree **sans repertoire personnel et avec `nologin`** :
il ne sert qu'a executer le processus, et ne constitue pas un point d'entree
interactif supplementaire.

---

## 4.7 VULN-10 — En-tetes de securite HTTP

```python
@app.middleware("http")
async def ajouter_entetes_securite(request, call_next):
    reponse = await call_next(request)
    for nom, valeur in EN_TETES_SECURITE.items():
        reponse.headers[nom] = valeur
    return reponse
```

Six en-tetes sont ajoutes : `X-Content-Type-Options`, `X-Frame-Options`,
`Referrer-Policy`, `Content-Security-Policy`, `Strict-Transport-Security` et
`Permissions-Policy`.

**Un point d'ordre qui a son importance.** Ce middleware est enregistre
**apres** le middleware CORS. Dans Starlette, chaque middleware ajoute
enveloppe les precedents : le dernier enregistre est donc le plus externe, et
s'execute en premier. Les en-tetes de securite s'appliquent ainsi a *toutes*
les reponses — y compris aux reponses de pre-verification CORS (`OPTIONS`), que
le middleware CORS traite et renvoie sans jamais atteindre les routes. Dans
l'ordre inverse, ces reponses-la seraient sorties sans en-tetes.

---

## 4.8 Les tests de non-regression de securite

Sept tests ont ete ajoutes. Ils ne verifient pas que l'application *fonctionne*
— c'est le role des tests du TP3 — mais que les failles corrigees **ne peuvent
pas revenir** :

| Test | Verrouille |
|---|---|
| `test_remove_sans_cle_api_est_refuse` | 401 **et** l'item est toujours present |
| `test_remove_avec_mauvaise_cle_est_refuse` | Une cle invalide ne suffit pas |
| `test_greeting_ne_divulgue_plus_le_serveur` | `hostname` et `IP` absents de la reponse |
| `test_en_tetes_de_securite_presents` | Les six en-tetes sont renvoyes |
| `test_cors_refuse_une_origine_inconnue` | Pas d'autorisation pour une origine tierce |
| `test_cors_accepte_une_origine_declaree` | Non-regression metier : le front legitime fonctionne toujours |
| `test_cors_ne_contient_aucun_joker` | Le joker reste impossible, meme par variable d'environnement |

C'est le complement indispensable des scanners. **Un scanner detecte les
vulnerabilites connues ; un test de non-regression empeche celles qu'on a deja
corrigees de revenir.** Les deux visent des risques differents.

Les deux tests CORS sont volontairement symetriques : refuser une origine
inconnue *et* accepter l'origine legitime. Une correction de securite qui casse
la fonctionnalite finit toujours par etre annulee ; il faut donc prouver les
deux cotes.

## 4.9 Resultats

| Indicateur | Avant | Apres |
|---|---|---|
| Tests unitaires | 14 | **21** (+7 de securite) |
| Couverture de `main.py` | >= 90 % | **100 %** |
| Score pylint | 10.00/10 | **10.00/10** (sans directive `disable`) |
| Findings Semgrep | **3** (dont 2 par regles maison) | **0** |
| Misconfigurations Trivy (`Dockerfile`) | **2** dont 1 HIGH (`DS-0002`) | **0** |
| Avertissements Hadolint | 1 (`DL3042`) | **0** |

Sorties brutes : [`security/baseline/`](security/baseline/) et
[`security/after/`](security/after/).

### Detail des mesures avant / apres

| Controle | Avant | Apres | Preuve |
|---|---|---|---|
| Semgrep (packs publics + regles maison) | 3 findings bloquants | **0 finding** | `semgrep-baseline.txt` -> `semgrep-after.txt` |
| Trivy config sur le `Dockerfile` | `DS-0002` HIGH + `DS-0026` LOW | **0** | `trivy-config-baseline.txt` -> `trivy-config-after.txt` |
| Hadolint | `DL3042` | **0** | `hadolint-baseline.txt` -> `hadolint-after.txt` |
| Tests unitaires | 14 | **21** | rapport JUnit du pipeline |
| Couverture | >= 90 % | **100 %** | rapport de couverture |

Les CVE de l'image (Trivy image) et les alertes ZAP sont mesurees par le
pipeline, qui dispose du reseau et de la memoire necessaires : les rapports
correspondants sont publies en artefacts a chaque execution.

### Deux corrections nees des outils eux-memes

Le durcissement initial laissait deux avertissements Hadolint, qui ont ete
corriges a leur tour :

| Regle | Probleme | Correction |
|---|---|---|
| `DL3066` | `USER appuser` : un nom n'est resolvable qu'a l'interieur de l'image ; l'hote ne voit que des UID, et Kubernetes exige un UID numerique pour appliquer `runAsNonRoot` | `USER 1001:1001` |
| `DL3025` | `HEALTHCHECK` en forme shell : la commande passe par `/bin/sh`, ce qui ajoute un processus intermediaire et rend la gestion des signaux approximative | Notation JSON |

C'est la boucle DevSecOps en action : on corrige, on relance, l'outil trouve
autre chose, on corrige encore — jusqu'au vert.

# 3. Registre des vulnerabilites decouvertes

> **Campagne de mesure de l'etat initial.** Les resultats ci-dessous ont ete
> obtenus sur le code **avant toute correction**. Les sorties brutes des
> scanners sont archivees telles quelles dans
> [`security/baseline/`](security/baseline/) : elles constituent la preuve de
> l'existence de chaque faille, et ne seront plus reproductibles une fois les
> corrections appliquees.
>
> Chaque finding porte un identifiant `VULN-xx`, repris par le commit qui le
> corrige et par [`04-corrections.md`](04-corrections.md).

## 3.1 Tableau de synthese

| ID | Vulnerabilite | Severite | Detecte par | Statut |
|---|---|---|---|---|
| [VULN-01](#vuln-01) | CORS permissif avec credentials | **Elevee** | Semgrep (regle communautaire) | Ouvert |
| [VULN-02](#vuln-02) | Suppression de donnees sans authentification | **Elevee** | Semgrep (**regle personnalisee**) | Ouvert |
| [VULN-03](#vuln-03) | Divulgation du hostname et de l'IP interne | Moyenne | Semgrep (**regle personnalisee**) | Ouvert |
| [VULN-04](#vuln-04) | Dependances non epinglees — SCA inoperante | Moyenne | Constat + Trivy | Ouvert |
| [VULN-05](#vuln-05) | Conteneur execute en `root` | **Elevee** | Trivy config | Ouvert |
| [VULN-06](#vuln-06) | Outils de developpement livres en production | Moyenne | Constat | Ouvert |
| [VULN-07](#vuln-07) | Image de base complete : surface d'attaque massive | **Elevee** | Trivy image | Ouvert |
| [VULN-08](#vuln-08) | `COPY . .` sans `.dockerignore` — `.git` dans l'image | Moyenne | Constat + Trivy secret | Ouvert |
| [VULN-09](#vuln-09) | Absence de `HEALTHCHECK` | Faible | Trivy config | Ouvert |
| [VULN-10](#vuln-10) | En-tetes de securite HTTP absents | Moyenne | OWASP ZAP | Ouvert |

---

## VULN-01 — Politique CORS permissive combinee aux credentials {#vuln-01}

| | |
|---|---|
| **Severite** | Elevee |
| **Emplacement** | `main.py:22` |
| **Detecte par** | Semgrep — `python.fastapi.security.wildcard-cors.wildcard-cors` (*Blocking*) |
| **CWE** | CWE-942 — Permissive Cross-domain Policy with Untrusted Domains |
| **OWASP** | A05:2021 — Security Misconfiguration |
| **Preuve** | [`security/baseline/semgrep-baseline.txt`](security/baseline/semgrep-baseline.txt) |

### Le code en cause

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # <-- ligne 22, signalee par Semgrep
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Pourquoi c'est grave — verification dans le code de Starlette

Le danger ne vient pas du joker seul, mais de sa **combinaison avec
`allow_credentials=True`**. Verification faite directement dans la source de
Starlette 1.10.0 installee (`starlette/middleware/cors.py`) :

```python
# ligne 163
if origin is not None and self.allow_all_origins and self.allow_credentials:
    ...
# ligne 176
headers["Access-Control-Allow-Origin"] = origin
```

Autrement dit, quand les deux options sont activees, le middleware **ne renvoie
pas `Access-Control-Allow-Origin: *`** : il **renvoie l'origine de l'appelant**,
quelle qu'elle soit, accompagnee de `Access-Control-Allow-Credentials: true`.

C'est le pire des deux mondes. Le navigateur refuse `*` avec des credentials —
c'est une protection du standard. En renvoyant l'origine exacte, le serveur
**contourne cette protection** et autorise de fait **n'importe quel site web**
a effectuer des requetes authentifiees sur l'API avec les cookies de la victime,
et a en lire la reponse. C'est une porte ouverte au CSRF avec exfiltration.

### Exploitation

Un site malveillant visite par un utilisateur authentifie peut appeler
`DELETE /remove/{id}` ou lire `/items` depuis le navigateur de la victime, avec
ses cookies, et recuperer le resultat.

---

## VULN-02 — Operation destructrice sans authentification {#vuln-02}

| | |
|---|---|
| **Severite** | Elevee |
| **Emplacement** | `main.py:129` — `DELETE /remove/{item_id}` |
| **Detecte par** | Semgrep — **regle personnalisee** `fastapi-route-destructrice-sans-authentification` |
| **CWE** | CWE-306 — Missing Authentication for Critical Function |
| **OWASP** | A01:2021 — Broken Access Control |
| **Preuve** | [`security/baseline/semgrep-regles-custom-baseline.txt`](security/baseline/semgrep-regles-custom-baseline.txt) |

### Le code en cause

```python
@app.delete("/remove/{item_id}")
def remove(item_id: int) -> dict:
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item not found")
    del items[item_id]
    return {"deleted": item_id, "developer": "Dev1"}
```

### Pourquoi aucune regle communautaire ne le trouve

C'est le point interessant de ce finding. Les packs publics du Semgrep Registry
ne signalent rien ici, et c'est **normal** : « cette route doit etre
authentifiee » n'est pas un motif universel, c'est une **decision
d'architecture** propre a l'application. Un endpoint `DELETE` public est
parfaitement legitime dans certains contextes.

C'est precisement le role d'une regle maison. La regle ecrite pour ce projet
exige que toute route `DELETE` ou `PUT` declare une dependance de securite, soit
en parametre (`user = Depends(verifier)`), soit sur le decorateur
(`dependencies=[Depends(verifier)]`), et accepte ces deux formes comme
exceptions.

### Exploitation

`curl -X DELETE http://cible:8000/remove/1` — aucune authentification, aucune
trace, aucune limitation de debit. Un script detruit l'integralite de la
collection en quelques secondes.

---

## VULN-03 — Divulgation d'informations d'infrastructure {#vuln-03}

| | |
|---|---|
| **Severite** | Moyenne |
| **Emplacement** | `main.py:104` — `GET /greeting` |
| **Detecte par** | Semgrep — **regle personnalisee** `fastapi-divulgation-infos-serveur` |
| **CWE** | CWE-200 — Exposure of Sensitive Information to an Unauthorized Actor |
| **Preuve** | [`security/baseline/semgrep-regles-custom-baseline.txt`](security/baseline/semgrep-regles-custom-baseline.txt) |

### Le code en cause

```python
@app.get("/greeting")
def greeting(name: str) -> dict:
    return {
        "message": f"Hello, {name}",
        "developer": "Dev2",
        "hostname": socket.gethostname(),   # <-- ligne 104
        "IP": current_ip(),
    }
```

### Pourquoi c'est un probleme

Ce n'est pas exploitable directement, et c'est pour cela que la severite est
*moyenne* et non *elevee*. C'est de la **reconnaissance offerte** : un attaquant
obtient gratuitement le nom de la machine et son adresse IP interne, ce qui lui
revele la convention de nommage de l'infrastructure et le plan d'adressage du
reseau prive. Dans une chaine d'attaque reelle, cette information est
l'etape de cartographie qui precede le mouvement lateral.

Le champ `"developer": "Dev2"` releve de la meme logique : il renseigne sur
l'organisation de l'equipe sans aucun benefice pour le client.

---

## VULN-04 — Dependances non epinglees, analyse de composition inoperante {#vuln-04}

| | |
|---|---|
| **Severite** | Moyenne |
| **Emplacement** | `requirements.txt` |
| **Detecte par** | Constat direct, confirme par l'absence de resultats SCA de Trivy |

### Le fichier en cause

```
fastapi
uvicorn
httpx
pytest
pytest-cov
pylint
```

### Le probleme a deux niveaux

**1. Le build n'est pas reproductible.** `pip install -r requirements.txt`
installe la derniere version publiee *au moment du build*. Deux constructions
de la meme image, a deux dates differentes, produisent deux logiciels
differents. En cas d'incident, on ne sait pas ce qui tournait reellement.

**2. Le scan de dependances ne peut rien dire.** C'est la consequence la plus
importante, et elle est contre-intuitive : **un scan SCA qui ne remonte aucune
vulnerabilite sur ce fichier n'est pas une bonne nouvelle.** Trivy et pip-audit
comparent des *versions* a une base de CVE ; sans version, il n'y a rien a
comparer. Le resultat « 0 vulnerabilite » signifie ici « analyse impossible »,
pas « aucune faille ».

C'est un piege classique : on croit avoir un controle, on n'a qu'un controle
qui echoue silencieusement.

---

## VULN-05 — Le conteneur s'execute en `root` {#vuln-05}

| | |
|---|---|
| **Severite** | Elevee |
| **Emplacement** | `Dockerfile` — aucune directive `USER` |
| **Detecte par** | Trivy config — **`DS-0002`, severite HIGH** — et **pas** Hadolint, voir ci-dessous |
| **Preuve** | [`security/baseline/trivy-config-baseline.txt`](security/baseline/trivy-config-baseline.txt) |
| **CWE** | CWE-250 — Execution with Unnecessary Privileges |

En l'absence de directive `USER`, le processus `uvicorn` tourne en **`root`
(uid 0)** dans le conteneur. Toute execution de code arbitraire obtenue dans
l'application s'execute donc avec les privileges maximaux a l'interieur du
conteneur : installation d'outils, modification de n'importe quel fichier, et
surface nettement plus favorable a une evasion de conteneur en cas de faille du
noyau ou de montage mal configure.

C'est la mesure de durcissement au meilleur rapport cout/benefice : trois lignes
de `Dockerfile`, aucun impact fonctionnel.

### Un resultat instructif : Hadolint ne detecte pas ce probleme

Sur ce `Dockerfile`, Hadolint ne remonte **qu'un seul avertissement**, et ce
n'est pas celui-la (preuve :
[`security/baseline/hadolint-baseline.txt`](security/baseline/hadolint-baseline.txt)) :

```
-:12 DL3042 warning: Avoid use of cache directory with pip.
                     Use `pip install --no-cache-dir <package>`
```

La regle `DL3002` d'Hadolint ne se declenche que si `USER root` est **ecrit
explicitement**. Ici, il n'y a aucune directive `USER` du tout — Hadolint n'a
donc rien a signaler, alors que le resultat a l'execution est identique :
le conteneur tourne en `root`.

C'est une lecon concrete sur la **complementarite des outils**, et une mise en
garde contre la lecture naive d'un rapport : « Hadolint : 1 avertissement
mineur » pourrait laisser croire que le `Dockerfile` est sain. C'est Trivy
config, avec un modele de regles different, qui remonte le probleme reel. Un
seul outil par famille de controle ne suffit pas.

Mesure cote a cote sur le meme fichier :

| Outil | Resultat sur le `Dockerfile` v1 |
|---|---|
| Hadolint | 1 avertissement : `DL3042` (cache pip) |
| Trivy config | 2 echecs : **`DS-0002` HIGH** (execution en root), `DS-0026` LOW (pas de HEALTHCHECK) |

Le probleme le plus grave du fichier n'est visible que chez l'un des deux.

---

## VULN-06 — Outils de developpement livres dans l'image de production {#vuln-06}

| | |
|---|---|
| **Severite** | Moyenne |
| **Emplacement** | `Dockerfile` + `requirements.txt` |

L'image installe `requirements.txt`, qui contient `pytest`, `pytest-cov`,
`pylint` et `httpx` — des outils de **developpement**. Ils n'ont aucune utilite
a l'execution, mais ils :

- elargissent la surface d'attaque (chaque paquet est du code supplementaire,
  avec ses propres CVE potentielles) ;
- fournissent a un attaquant ayant obtenu un acces des outils prets a l'emploi ;
- alourdissent l'image et allongent les temps de deploiement.

Principe viole : **une image de production ne doit contenir que ce qui est
necessaire a l'execution**.

---

## VULN-07 — Image de base complete : surface d'attaque massive {#vuln-07}

| | |
|---|---|
| **Severite** | Elevee |
| **Emplacement** | `Dockerfile` — `FROM python:3.12` |
| **Detecte par** | Trivy image |
| **Mesure** | **Image construite : 1.74 Go** |

`python:3.12` embarque une distribution Debian complete : compilateurs, gestionnaires
de paquets, `curl`, `git`, bibliotheques de developpement. Pour executer une
application de 130 lignes, on livre 1.74 Go de logiciel tiers, dont la quasi-totalite
ne sera jamais utilisee — mais dont **chaque paquet compte dans le decompte des
CVE** et peut servir a un attaquant.

Le detail des CVE est dans [`security/baseline/`](security/baseline/).

---

## VULN-08 — `COPY . .` sans `.dockerignore` {#vuln-08}

| | |
|---|---|
| **Severite** | Moyenne |
| **Emplacement** | `Dockerfile` |

`COPY . .` copie **l'integralite du contexte de build** dans l'image, y compris
le repertoire **`.git/`**. Consequence : tout l'historique du projet part en
production. Si un secret a un jour ete commite puis retire, il reste present
dans l'historique — et donc dans l'image livree, accessible a quiconque obtient
l'image.

S'y ajoutent les fichiers de test, la documentation et les rapports de
couverture : autant d'informations sur la structure interne de l'application
offertes a un attaquant.

---

## VULN-09 — Absence de `HEALTHCHECK` {#vuln-09}

| | |
|---|---|
| **Severite** | Faible |
| **Emplacement** | `Dockerfile` |
| **Detecte par** | Trivy config — `DS-0026`, severite LOW |
| **Preuve** | [`security/baseline/trivy-config-baseline.txt`](security/baseline/trivy-config-baseline.txt) |

Sans `HEALTHCHECK`, l'orchestrateur considere le conteneur comme sain tant que
le processus principal vit. Une application figee ou ne repondant plus
continue donc de recevoir du trafic. L'impact est surtout une question de
disponibilite, d'ou la severite faible — mais la disponibilite fait partie des
trois piliers de la securite.

---

## VULN-10 — En-tetes de securite HTTP absents {#vuln-10}

| | |
|---|---|
| **Severite** | Moyenne |
| **Detecte par** | OWASP ZAP (DAST) |
| **Preuve** | rapport ZAP, [`security/baseline/`](security/baseline/) |

L'application ne renvoie aucun en-tete de securite. Attendus et absents :

| En-tete | Protege contre |
|---|---|
| `Content-Security-Policy` | Injection de contenu, XSS |
| `X-Content-Type-Options: nosniff` | Interpretation d'un type MIME devine |
| `Strict-Transport-Security` | Degradation de HTTPS vers HTTP |
| `X-Frame-Options` | Clickjacking |
| `Referrer-Policy` | Fuite d'URL vers des tiers |

**Pourquoi seul ZAP peut le voir.** Aucun analyseur statique ne peut detecter un
en-tete manquant : il n'y a pas de ligne de code a incriminer, l'absence n'est
visible que dans une **reponse HTTP reelle**. C'est l'illustration exacte de la
complementarite SAST / DAST defendue dans [`02-outils.md`](02-outils.md).

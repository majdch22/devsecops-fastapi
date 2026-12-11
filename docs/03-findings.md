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
| [VULN-04](#vuln-04) | Dependances non epinglees — Trivy n'analyse pas le fichier | Moyenne | Constat + Trivy (verifie) | Ouvert |
| [VULN-05](#vuln-05) | Conteneur execute en `root` | **Elevee** | Trivy config | Ouvert |
| [VULN-06](#vuln-06) | Outils de developpement livres en production | Moyenne | Constat | Ouvert |
| [VULN-07](#vuln-07) | Image de base complete : surface d'attaque massive | **Elevee** | Trivy image | Ouvert |
| [VULN-08](#vuln-08) | `COPY . .` sans `.dockerignore` — `.git` dans l'image | Moyenne | Constat + Trivy secret | Ouvert |
| [VULN-09](#vuln-09) | Absence de `HEALTHCHECK` | Faible | Trivy config | Ouvert |
| [VULN-10](#vuln-10) | En-tetes de securite HTTP absents | Moyenne | OWASP ZAP | Ouvert |
| [VULN-11](#vuln-11) | Fichier de verrouillage obsolete et orphelin : 1 CVE critique | **Critique** | Trivy fs | Ouvert |
| [VULN-12](#vuln-12) | Image de base en retard sur les correctifs Debian : 9 CVE HIGH | **Elevee** | Trivy image | Ouvert |

---

## 3.2 Le resultat le plus instructif : trois controles ont reussi sur du code vulnerable

La premiere execution du pipeline sur la branche de base a produit un resultat
qui n'etait pas prevu, et qui vaut plus que tous les autres.

Sur un code contenant dix vulnerabilites identifiees, voici ce que chaque
controle a repondu :

| Controle | Verdict | Lecture |
|---|---|---|
| Semgrep | **ECHEC** | A trouve les 3 findings attendus |
| Trivy filesystem | ECHEC | **Mais pas pour la bonne raison — voir 3.3** |
| Trivy image | ECHEC | **Mais pas pour la bonne raison — voir 3.3** |
| pylint | PASS | 10/10 — il mesure la qualite, pas la securite |
| **Bandit** | **PASS** | N'a rien trouve de ce que Semgrep a trouve |
| **pip-audit** | **PASS** | Voir VULN-04 |
| **Hadolint** | **PASS** | Alors que la CLI sort en code 1 sur ce fichier |
| **OWASP ZAP** | **PASS** | Alors qu'il avait remonte des alertes |
| **Barriere de securite** | **ECHEC** | Le pipeline est rouge : la chaine joue son role |

Quatre controles sur huit sont passes au vert sur du code deliberement
vulnerable (et deux autres, les jobs Trivy, affichaient un rouge trompeur :
voir la section 3.3). Chacun pour une raison differente, et chacune instructive :

**Hadolint — le seuil par defaut de l'action.** La CLI `hadolint` sort en code 1
des le premier avertissement ; l'action GitHub, elle, ne fait pas echouer le job
pour un simple `warning`. Le `DL3042` etait bien remonte dans le rapport, mais
le job etait vert. Corrige par un `failure-threshold: warning` explicite.

**OWASP ZAP — les regles sont en avertissement par defaut.**
`zap-api-scan.py` sort en code 0 tant qu'il n'y a que des avertissements. ZAP
avait bel et bien detecte les en-tetes de securite manquants : il les a
signales, puis a rendu un code de sortie 0. Corrige par
[`scripts/zap-verdict.py`](../scripts/zap-verdict.py), qui lit le rapport JSON
et applique **notre** seuil (echec a partir du risque Moyen).

**Bandit — il ne cherche pas les memes choses.** Bandit cible des motifs Python
dangereux (`eval`, `subprocess`, cryptographie faible, `assert` en production).
Une configuration CORS permissive ou une route non authentifiee ne font pas
partie de son modele. Ce n'est pas un defaut de l'outil, c'est la demonstration
qu'« avoir un SAST » ne veut rien dire : il faut savoir **lequel** et **ce
qu'il couvre**.

**pip-audit — il a bien analyse, mais pas ce qu'on livre.** Voir
[VULN-04](#vuln-04) : il resout les versions non epinglees et audite « la
derniere du jour », qui n'est pas forcement celle qui tourne en production.

### Ce qu'il faut en retenir

> **Un controle qui reussit silencieusement est pire qu'un controle absent.**

Un controle absent se voit : il manque une ligne dans le pipeline. Un controle
qui passe au vert sans rien verifier produit une **confiance injustifiee**, et
personne ne va le remettre en question — il est vert.

La consequence pratique : **le seuil de blocage de chaque outil doit etre une
decision explicite de l'equipe**, jamais un effet de bord de la configuration
par defaut. C'est exactement ce que la politique de
[`05-pipeline.md`](05-pipeline.md) formalise.

Et c'est la justification retrospective du choix d'architecture du pipeline :
la barriere `security_gate` lit le verdict de chaque controle **separement**.
Si l'on s'etait contente de regarder si « le pipeline est vert », les quatre
controles muets seraient passes inapercus.

---

## 3.3 Et le pipeline a trouve une faille... dans le pipeline

Le pipeline referencait `aquasecurity/trivy-action@0.36.0`. Ce tag **n'existe
pas** : le vrai est `v0.36.0`, avec un `v`.

Consequence : les **trois jobs Trivy** (filesystem, image, SBOM) echouaient a
l'etape « Set up job », c'est-a-dire **avant d'executer le moindre scan**. A
chaque execution, depuis le debut, y compris sur la branche de base.

### Pourquoi l'erreur a failli passer inapercue

Parce qu'un job qui n'arrive pas a demarrer s'affiche **en rouge**, exactement
comme un job qui a trouve des vulnerabilites.

Sur la branche de base, le tableau de bord montrait « Trivy filesystem :
echec » et « Trivy image : echec ». C'est precisement ce qu'on *attendait* d'un
code vulnerable. L'interpretation naturelle — « bien, Trivy fait son travail »
— etait fausse : Trivy n'avait jamais tourne.

C'est le symetrique exact du probleme de la section 3.2 :

| | Apparence | Realite |
|---|---|---|
| Section 3.2 | Vert | Le controle n'a rien verifie |
| Section 3.3 | Rouge | Le controle n'a jamais demarre |

**Dans les deux cas, la couleur du job ne dit rien de ce que le controle a
reellement fait.** Il faut lire *pourquoi* un job est rouge, pas seulement
constater qu'il l'est.

### Ce qui a quand meme fonctionne : l'echec en mode ferme

Un point rassurant dans cette histoire : la barriere `security_gate` a
correctement echoue. Elle lit `needs.trivy_fs.outputs.status`, qui vaut une
chaine vide quand le job n'a jamais atteint l'etape de scan — et tout ce qui
n'est pas exactement `success` est traite comme un echec.

C'est le principe de l'**echec en mode ferme** applique a la chaine elle-meme :
**un controle qui n'a pas pu s'executer ne doit jamais compter comme un
controle reussi.** Si la barriere avait teste « est-ce que le job a signale un
probleme ? » au lieu de « est-ce que le job a confirme son succes ? », trois
controles absents seraient passes pour trois controles satisfaits.

### Correction

Le tag est corrige, et [`scripts/verifier-actions.sh`](../scripts/verifier-actions.sh)
verifie desormais que **chaque** action referencee existe reellement, avant de
pousser. Les findings Trivy documentes dans ce registre ont tous ete obtenus en
executant Trivy en conteneur, avec les memes options que le pipeline ; les
sorties brutes sont archivees dans [`security/`](security/).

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
| **Detecte par** | Constat direct, **verifie experimentalement** (voir ci-dessous) |
| **Preuve** | [`security/baseline/trivy-epinglage-demonstration.txt`](security/baseline/trivy-epinglage-demonstration.txt) |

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
importante, et elle est contre-intuitive : **un scan SCA sans resultat sur ce
fichier n'est pas une bonne nouvelle.** Trivy compare des *versions* a une base
de CVE ; sans version, il n'y a rien a comparer.

### Verification experimentale

Meme outil, meme commande, memes paquets — seules les versions changent
(preuve complete :
[`security/baseline/trivy-epinglage-demonstration.txt`](security/baseline/trivy-epinglage-demonstration.txt)) :

```
--- SANS epinglage (fastapi, uvicorn, ...) ---
┌────────┬──────┬─────────────────┐
│ Target │ Type │ Vulnerabilities │
├────────┼──────┼─────────────────┤
│   -    │  -   │        -        │
└────────┴──────┴─────────────────┘

--- AVEC epinglage (fastapi==0.100.0, uvicorn==0.20.0) ---
┌──────────────────┬──────┬─────────────────┐
│      Target      │ Type │ Vulnerabilities │
├──────────────────┼──────┼─────────────────┤
│ requirements.txt │ pip  │        0        │
└──────────────────┴──────┴─────────────────┘

Legend:
- '-': Not scanned
- '0': Clean (no security findings detected)
```

**La legende de Trivy fait elle-meme la distinction.** Sans epinglage, le
resultat est `-`, c'est-a-dire **« Not scanned »** : le fichier n'est meme pas
analyse. Avec epinglage, il devient `0`, c'est-a-dire « analyse, rien trouve ».

Deux resultats qui se ressemblent dans un rapport survole — aucune ligne rouge
dans les deux cas — et qui veulent dire des choses opposees : « je n'ai pas
regarde » contre « j'ai regarde, tout va bien ».

### Et pip-audit ?

Le cas de pip-audit est different, et merite d'etre distingue plutot
qu'amalgame. Contrairement a Trivy, pip-audit **resout** les dependances non
epinglees : il demande a pip quelle version serait installee aujourd'hui, puis
audite ce resultat. Son analyse aboutit donc reellement — c'est pourquoi son
job est passe au vert sur la branche de base.

Le probleme qu'il reste est autre : il audite **la derniere version du jour**,
pas celle qui a ete construite et deployee. Le verdict ne decrit pas l'artefact
reellement en production, et deux executions a deux dates differentes peuvent
donner deux resultats differents sans qu'aucune ligne de code n'ait change.

C'est un piege classique : on croit avoir un controle, on a en realite un
controle qui ne regarde rien (Trivy) ou qui regarde autre chose que ce qu'on
livre (pip-audit).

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


---

## VULN-11 — Fichier de verrouillage obsolete, oublie et vulnerable {#vuln-11}

| | |
|---|---|
| **Severite** | **Critique** |
| **Emplacement** | `uv.lock`, herite du TP2 |
| **Detecte par** | Trivy filesystem, execute en conteneur avec les options du pipeline |
| **CWE** | CWE-1104 — Use of Unmaintained Third Party Components |

### Comment il a ete trouve

Celui-ci n'etait pas prevu. En reprenant en local le scan Trivy du pipeline sur
la branche **deja corrigee**, deux CVE sont apparues dans un fichier auquel
personne n'avait pense.

```
uv.lock (uv)
Total: 2 (HIGH: 1, CRITICAL: 1)

certifi    CVE-2026-144304  CRITICAL  2026.7.22  -> 2026.10.18
dnspython  CVE-2026-128089  HIGH      2.9.0      -> 2.9.2
```

### Pourquoi c'est le finding le plus realiste du projet

Le depot portait **trois declarations de dependances concurrentes** :

| Fichier | Contenu | Utilise par |
|---|---|---|
| `requirements.txt` | `fastapi==0.162.0`, `uvicorn==0.54.0` | le `Dockerfile` et le pipeline |
| `pyproject.toml` | `fastapi[standard]>=0.143.0` | **rien** |
| `uv.lock` | arbre complet fige au TP2 | **rien** |

`uv.lock` datait du TP2. Il n'etait installe par rien : ni le `Dockerfile`, ni
le pipeline, ni le `.dockerignore` ne le mentionnaient. Il etait donc
**invisible** — et c'est exactement pour cela qu'il n'avait jamais ete mis a
jour. Personne ne patche ce qu'il ignore expedier.

C'est le scenario d'incident le plus banal en entreprise : la faille n'est pas
dans le code qu'on relit, elle est dans un fichier oublie que plus personne ne
regarde. Aucune relecture humaine ne l'aurait trouve ; un scanner automatise
sur **l'integralite du depot** l'a trouve en quelques secondes.

### Correction

| Option | Retenue ? | Pourquoi |
|---|---|---|
| Ajouter `uv.lock` au `.trivyignore` | **Non** | Faire taire le scanner laisse les CVE en place. C'est precisement la mauvaise pratique que ce projet documente |
| Mettre a jour `uv.lock` (`uv lock --upgrade`) | Non | Corrigerait les CVE, mais laisserait **trois** sources de verite qui divergeront a nouveau |
| **Source de verite unique** | **Oui** | `uv.lock` supprime, declaration de dependances retiree de `pyproject.toml`. Il ne reste que `requirements.txt` et `requirements-dev.txt`, les seuls fichiers reellement installes |

> Nota : la suppression se justifie **parce que ce fichier n'etait la source de
> verite de rien**. Si le projet utilisait reellement `uv` pour construire, la
> bonne correction serait `uv lock --upgrade`, pas la suppression. Supprimer un
> fichier pour faire taire un scanner est une faute ; supprimer un doublon
> obsolete qui n'a jamais rien construit est du menage.

### La lecon

Un pipeline de securite ne doit pas scanner « le code de l'application » mais
**tout ce que le depot contient**. Le danger se loge dans ce qu'on a cesse de
regarder.


---

## VULN-12 — L'image de base accumule du retard sur les correctifs {#vuln-12}

| | |
|---|---|
| **Severite** | Elevee |
| **Emplacement** | `Dockerfile` — `FROM python:3.12-slim` |
| **Detecte par** | Trivy image, execute en conteneur sur l'image **deja durcie** |
| **Preuve** | [`security/after/trivy-image-progression.txt`](security/after/trivy-image-progression.txt) |

### Le finding que le durcissement n'avait pas resolu

Passer de `python:3.12` (1.74 Go) a `python:3.12-slim` avec un build
multi-etapes fait tomber l'image a **202 Mo**. On pouvait croire le sujet
clos — l'image est dix fois plus petite, tous les paquets Python sont a jour.

Trivy a montre que non :

```
devsecops-fastapi (debian 13.8)   Total: 9 (HIGH: 9, CRITICAL: 0)

libc-bin / libc6           CVE-2026-136270   2.41-12+deb13u5  -> u6
libssl3t64 / openssl /     CVE-2026-107494   3.5.9-1~deb13u1  -> 3.5.10-1~deb13u1
  openssl-provider-legacy
libzstd1                   CVE-2026-124851   1.5.7+dfsg-1     -> +deb13u1
```

Neuf vulnerabilites HIGH, dans OpenSSL, la glibc et zstd — et **toutes deja
corrigees en amont par Debian**. Il ne manquait que la mise a jour.

### La cause

Une image de base officielle n'est reconstruite que periodiquement. Entre deux
reconstructions, Debian publie ses correctifs de securite, et l'image prend du
retard. Au moment du scan, `python:3.12-slim` etait en retard de plusieurs
mises a jour.

**Choisir une image de base minimale reduit la surface d'attaque ; cela ne la
maintient pas a jour.** Ce sont deux problemes distincts, et le second est
souvent oublie parce que le premier donne l'impression d'avoir traite le sujet.

### Correction

```dockerfile
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 1001 appgroup \
 && useradd --system --uid 1001 --gid appgroup \
            --no-create-home --shell /usr/sbin/nologin appuser
```

Resultat verifie : **9 HIGH -> 0**.

| Etat de l'image | Taille | CVE HIGH/CRITICAL |
|---|---|---|
| v1 naive (`python:3.12`) | 1.74 Go | base complete |
| v2 durcie (slim + multi-etapes) | 202 Mo | **9 HIGH** |
| v3 + correctifs distribution | 243 Mo | **0** |

### L'arbitrage assume

`apt-get upgrade` rend le build **moins reproductible** : deux constructions a
deux dates differentes n'installent pas exactement les memes paquets. C'est
l'exact oppose de ce qu'on a exige pour les dependances Python en
[VULN-04](#vuln-04), et la contradiction merite d'etre assumee plutot que
masquee.

Pourquoi trancher differemment ici : les dependances applicatives sont du code
qu'on choisit et dont une montee de version peut casser le comportement ; les
correctifs de securite de la distribution sont des correctifs retro-compatibles
par construction, sur des composants exposes au reseau comme OpenSSL. Pour une
image exposee, la fraicheur des correctifs l'emporte sur la reproductibilite
parfaite.

Et la reproductibilite n'est pas perdue pour autant : le **SBOM** publie par le
pipeline a chaque build enregistre la liste exacte des paquets livres. On sait
toujours ce qui tourne, meme si on ne peut pas le reconstruire a l'identique.
C'est precisement a cela que sert un SBOM.

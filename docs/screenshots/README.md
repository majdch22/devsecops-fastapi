# Captures d'ecran — les 10 a prendre

**Depot :** <https://github.com/majdch22/devsecops-fastapi>

Dix captures suffisent. Elles sont organisees **par paires avant / apres** :
c'est la paire qui prouve quelque chose, jamais la capture isolee. Une capture
de terminal sans son pendant ne demontre rien.

Enregistrer chaque image dans ce dossier **sous le nom exact indique**, puis
relancer :

```powershell
python scripts/generer-rapport.py
```

Les images sont alors integrees automatiquement dans le PDF.

## Liens directs

| Page | URL |
|---|---|
| Executions du pipeline | <https://github.com/majdch22/devsecops-fastapi/actions> |
| Onglet Security | <https://github.com/majdch22/devsecops-fastapi/security/code-scanning> |
| Protection de branche | <https://github.com/majdch22/devsecops-fastapi/settings/branches> |

---

## Serie 1 — La branche vulnerable (`main`)

| # | Capture | Ou |
|---|---|---|
| `01-pipeline-rouge.png` | Le pipeline en echec : les 4 jobs, la barriere en rouge | Actions > derniere execution sur `main` |
| `02-barriere-rouge.png` | Le tableau de la barriere, 4 controles bloquants en ECHEC | la meme execution > onglet **Summary** |
| `03-semgrep-findings.png` | Le detail Semgrep : les 3 findings, dont `wildcard-cors` | la meme execution > job *2 - Securite : code* |
| `04-trivy-cve.png` | Les CVE de l'image remontees par Trivy | la meme execution > job *3 - Securite : image* |
| `05-zap-alertes.png` | Les alertes ZAP, en-tetes de securite manquants | Summary > section *Alertes ZAP* |
| `06-onglet-security.png` | Les alertes remontees dans l'onglet Security (SARIF) | Security > Code scanning |

## Serie 2 — La branche corrigee

| # | Capture | Ou |
|---|---|---|
| `07-pipeline-vert.png` | Le meme pipeline, tout au vert | Actions > derniere execution sur `fix/durcissement-securite` |
| `08-barriere-verte.png` | Le tableau de la barriere, tous les controles PASS | la meme execution > **Summary** |

> La paire `02` / `08` est la plus importante du rapport : **meme page, meme
> pipeline, deux branches.** Si le temps manque, ne prendre que celles-la.

## Serie 3 — L'application et le resultat

| # | Capture | Ou |
|---|---|---|
| `09-application.png` | L'application qui tourne, Swagger sur `/docs` | <http://localhost:8000/docs> |
| `10-taille-image.png` | `docker images` : 1,74 Go contre 243 Mo | terminal local |

---

## Comment lire un job rouge

Les sections 6.1 et 6.2 du rapport ont montre qu'un job rouge peut signifier
« le controle a trouve quelque chose » **ou** « le controle n'a pas demarre », et
qu'un job vert peut signifier « rien a signaler » **ou** « le controle n'a rien
verifie ».

Pour les captures du rapport, ouvrir le job et montrer **la sortie de l'outil**,
pas seulement la pastille de couleur.

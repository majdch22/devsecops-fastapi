# =============================================================================
#  Image de production durcie
# -----------------------------------------------------------------------------
#  Remplace le Dockerfile v1 naif. Chaque mesure corrige un finding identifie
#  dans docs/03-findings.md.
#
#    VULN-05  le conteneur tournait en root        -> utilisateur non privilegie
#    VULN-06  outils de dev livres en production   -> build multi-etapes
#    VULN-07  image de base complete (1.74 Go)     -> base slim
#    VULN-08  COPY . . embarquait .git             -> .dockerignore + COPY cible
#    VULN-09  pas de HEALTHCHECK                   -> HEALTHCHECK defini
# =============================================================================

# -----------------------------------------------------------------------------
#  Etape 1 : construction des dependances
# -----------------------------------------------------------------------------
#  Isoler l'installation dans une etape jetable garantit que rien de ce qui
#  sert a construire (pip, cache, outils de compilation) ne se retrouve dans
#  l'image finale.
FROM python:3.12-slim AS builder

WORKDIR /build

COPY requirements.txt .

# --no-cache-dir : pip conserve sinon une copie de chaque paquet telechargee
# dans une couche de l'image, pour rien (regle Hadolint DL3042).
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# -----------------------------------------------------------------------------
#  Etape 2 : image finale
# -----------------------------------------------------------------------------
FROM python:3.12-slim

# VULN-05 - Utilisateur non privilegie.
# Sans directive USER, uvicorn tourne en root (uid 0) : toute execution de code
# arbitraire obtenue dans l'application dispose alors des privileges maximaux
# dans le conteneur. Le compte est cree sans mot de passe et sans shell de
# connexion : il ne sert qu'a executer le processus.
# Application des correctifs de securite de la distribution, puis creation du
# compte de service -- en une seule couche.
#
# Pourquoi `apt-get upgrade` : l'image `python:3.12-slim` n'est reconstruite
# que periodiquement. Entre deux reconstructions, elle accumule le retard sur
# les mises a jour de securite Debian. Le scan de l'image durcie remontait
# ainsi 9 CVE de severite HIGH (openssl, glibc, libzstd), toutes DEJA
# corrigees en amont : il ne manquait que la mise a jour.
#
# Contrepartie assumee : le build devient moins reproductible, puisqu'il
# recupere les paquets du jour. C'est un arbitrage classique entre
# reproductibilite et fraicheur des correctifs ; pour une image exposee sur le
# reseau, la fraicheur l'emporte. L'horodatage exact de ce qui est livre reste
# tracable grace au SBOM publie par le pipeline.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 1001 appgroup \
 && useradd --system --uid 1001 --gid appgroup --no-create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

# Seules les dependances d'EXECUTION installees a l'etape 1 sont reprises :
# ni pip, ni pytest, ni pylint, ni cache de build (VULN-06).
COPY --from=builder /install /usr/local

# VULN-08 - `COPY . .` embarquait tout le contexte, dont `.git/` : l'historique
# complet du projet partait en production. Seuls les fichiers reellement
# necessaires a l'execution sont copies, et `.dockerignore` fournit une seconde
# barriere.
COPY --chown=appuser:appgroup main.py .

# UID numerique plutot que le nom `appuser` (regle Hadolint DL3066) : un nom
# n'est resolvable qu'a l'interieur de l'image. L'hote, lui, ne voit que des
# UID -- et Kubernetes exige un UID numerique pour appliquer `runAsNonRoot`.
USER 1001:1001

EXPOSE 8000

# VULN-09 - Sans HEALTHCHECK, l'orchestrateur juge le conteneur sain tant que
# le processus vit : une application figee continue de recevoir du trafic.
# Notation JSON (regle Hadolint DL3025) : la forme shell passerait la commande
# a /bin/sh, ce qui ajoute un processus intermediaire et rend la gestion des
# signaux approximative.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).status == 200 else 1)"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

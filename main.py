"""API Task Management du TP3 - Plateforme collaborative et integration continue.

Expose des endpoints de calcul (addition, soustraction, multiplication,
division), un endpoint de salutation et une petite collection d'items en
memoire, le tout servi par FastAPI.

Ce module a ete durci dans le cadre du projet DevSecOps. Chaque mesure porte
en commentaire l'identifiant du finding qu'elle corrige (voir
docs/03-findings.md).
"""

import os
import secrets
import socket
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Task Management API")


# ---------------------------------------------------------------------------
# Configuration de securite
# ---------------------------------------------------------------------------

# VULN-01 - Politique CORS.
#
# L'ancienne configuration combinait allow_origins=["*"] et
# allow_credentials=True. Verification faite dans starlette/middleware/cors.py
# (1.10.0, lignes 163-177) : dans ce cas le middleware ne renvoie PAS
# "Access-Control-Allow-Origin: *", il renvoie l'origine de l'appelant, quelle
# qu'elle soit, avec "Access-Control-Allow-Credentials: true". Le navigateur
# refuse le joker avec des credentials -- c'est une protection du standard --
# et renvoyer l'origine exacte la contourne. N'importe quel site pouvait donc
# appeler l'API avec les cookies de la victime et en lire la reponse.
#
# Les origines autorisees sont desormais explicites et configurables par
# variable d'environnement, sans joker possible.
ORIGINES_AUTORISEES = [
    origine.strip()
    for origine in os.getenv(
        "CORS_ALLOW_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origine.strip() and origine.strip() != "*"
]

# VULN-02 - Authentification des operations destructrices.
#
# La cle est lue dans l'environnement. Si elle est absente, une cle aleatoire
# est generee au demarrage : l'application reste utilisable en lecture, mais
# les operations destructrices deviennent inaccessibles tant qu'aucune cle
# n'est configuree. C'est un echec en mode ferme ("fail closed") : l'oubli de
# configuration ne doit jamais ouvrir l'acces.
CLE_API = os.getenv("API_KEY") or secrets.token_urlsafe(32)


def verifier_cle_api(x_api_key: str = Header(default="")) -> None:
    """Verifie la cle API presentee dans l'en-tete `X-API-Key`.

    La comparaison utilise `secrets.compare_digest` et non `==` : une
    comparaison naive s'arrete au premier caractere different, et le temps de
    reponse revele alors combien de caracteres initiaux etaient corrects. Un
    attaquant peut reconstruire la cle caractere par caractere par mesure du
    temps de reponse (attaque temporelle).
    """
    if not secrets.compare_digest(x_api_key, CLE_API):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cle API absente ou invalide",
            headers={"WWW-Authenticate": "ApiKey"},
        )


# VULN-10 - En-tetes de securite HTTP.
#
# Aucun analyseur statique ne peut detecter un en-tete manquant : il n'y a pas
# de ligne de code fautive, l'absence n'est visible que dans une reponse HTTP
# reelle. C'est OWASP ZAP (DAST) qui a remonte ces alertes.
EN_TETES_SECURITE = {
    # Empeche le navigateur de deviner un type MIME different de celui annonce.
    "X-Content-Type-Options": "nosniff",
    # Interdit l'inclusion de l'API dans une iframe (clickjacking).
    "X-Frame-Options": "DENY",
    # Ne divulgue pas l'URL de l'API aux sites tiers.
    "Referrer-Policy": "no-referrer",
    # Une API ne sert aucun contenu a rendre : tout est interdit par defaut.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    # Impose HTTPS pour les visites suivantes (effectif derriere un proxy TLS).
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    # Desactive les API navigateur dont une API REST n'a aucun usage.
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}


app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINES_AUTORISEES,
    allow_credentials=True,
    # Seules les methodes et en-tetes reellement utilises sont autorises.
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)


# Enregistre APRES le middleware CORS, donc execute en premier : dans Starlette
# chaque middleware ajoute enveloppe les precedents. Les en-tetes de securite
# s'appliquent ainsi a toutes les reponses, y compris aux reponses de
# pre-verification CORS (OPTIONS), que le middleware CORS traite et renvoie
# sans jamais atteindre les routes.
@app.middleware("http")
async def ajouter_entetes_securite(request, call_next):
    """Complete chaque reponse HTTP avec les en-tetes de securite."""
    reponse = await call_next(request)
    for nom, valeur in EN_TETES_SECURITE.items():
        reponse.headers[nom] = valeur
    return reponse


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Operands(BaseModel):
    """Couple d'operandes envoye dans le corps des requetes POST."""

    a: float
    b: float


class Item(BaseModel):
    """Item stocke en memoire, avec un nom et une description optionnelle."""

    name: str
    description: Optional[str] = None


items: Dict[int, Item] = {
    1: Item(name="item1", description="first item"),
    2: Item(name="item2", description="second item"),
    3: Item(name="item3", description="third item"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def current_ip() -> str:
    """Retourne l'IP de l'interface reseau connectee a Internet.

    Retombe sur l'adresse de loopback quand la machine n'a pas d'acces reseau.
    Conservee pour l'exploitation et la supervision : elle n'est plus exposee
    par aucune route publique (VULN-03).
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def root() -> dict:
    """Confirme que l'application est demarree."""
    return {"message": "it works !"}


@app.get("/addition")
def addition(a: int, b: int) -> dict:
    """Retourne la somme des deux operandes."""
    return {"result a+b=": a + b, "developer": "Dev1"}


@app.get("/soustraction")
def soustraction(a: int, b: int) -> dict:
    """Retourne la difference des deux operandes."""
    return {"result a-b=": a - b, "developer": "Dev1"}


@app.get("/greeting")
def greeting(name: str) -> dict:
    """Salue l'utilisateur.

    VULN-03 : cette route renvoyait aussi le hostname et l'adresse IP interne
    du serveur. Ce n'etait pas exploitable directement, mais c'etait de la
    reconnaissance offerte -- convention de nommage des machines et plan
    d'adressage du reseau prive, l'etape de cartographie qui precede un
    mouvement lateral. Ces champs ont ete retires de la reponse publique.
    """
    return {"message": f"Hello, {name}", "developer": "Dev2"}


@app.post("/multiply")
def multiply(op: Operands) -> dict:
    """Retourne le produit des deux operandes."""
    return {"result a*b=": op.a * op.b, "developer": "Dev1"}


@app.post("/divide")
def divide(op: Operands) -> dict:
    """Retourne le quotient des deux operandes, ou une erreur 400 si b vaut 0."""
    if op.b == 0:
        raise HTTPException(status_code=400, detail="Division by zero")
    return {"result a/b=": op.a / op.b, "developer": "Dev2"}


@app.get("/items")
def list_items() -> List[dict]:
    """Liste les items en memoire avec leur identifiant."""
    return [{"id": k, **v.model_dump()} for k, v in items.items()]


# VULN-02 - La suppression exige desormais une cle API valide.
@app.delete("/remove/{item_id}", dependencies=[Depends(verifier_cle_api)])
def remove(item_id: int) -> dict:
    """Supprime un item par son identifiant, ou retourne une erreur 404.

    Protegee par `verifier_cle_api` : sans cle valide, la requete est rejetee
    en 401 avant d'atteindre cette fonction.
    """
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item not found")
    del items[item_id]
    return {"deleted": item_id, "developer": "Dev1"}

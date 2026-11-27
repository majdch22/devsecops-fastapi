"""Tests unitaires de l'API Task Management (TP3)."""

from fastapi.testclient import TestClient

import main
from main import app

client = TestClient(app)


def test_root():
    """La racine confirme que l'application tourne."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "it works !"}


def test_addition():
    """L'addition renvoie la somme des deux operandes."""
    response = client.get("/addition?a=7&b=5")
    assert response.status_code == 200
    assert response.json() == {"result a+b=": 12, "developer": "Dev1"}


def test_soustraction():
    """La soustraction renvoie la difference des deux operandes."""
    response = client.get("/soustraction?a=5&b=3")
    assert response.status_code == 200
    assert response.json() == {"result a-b=": 2, "developer": "Dev1"}


def test_soustraction_resultat_negatif():
    """La soustraction accepte un resultat negatif."""
    response = client.get("/soustraction?a=3&b=10")
    assert response.status_code == 200
    assert response.json() == {"result a-b=": -7, "developer": "Dev1"}


def test_soustraction_parametre_invalide():
    """Un operande non entier est rejete par la validation FastAPI."""
    response = client.get("/soustraction?a=abc&b=3")
    assert response.status_code == 422


def test_greeting():
    """Le greeting renvoie le message, le hostname et l'IP."""
    response = client.get("/greeting?name=Majd")
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Hello, Majd"
    assert body["developer"] == "Dev2"
    assert body["hostname"]
    assert body["IP"]


def test_multiply():
    """La multiplication renvoie le produit des deux operandes."""
    response = client.post("/multiply", json={"a": 6, "b": 7})
    assert response.status_code == 200
    assert response.json() == {"result a*b=": 42.0, "developer": "Dev1"}


def test_divide():
    """La division renvoie le quotient des deux operandes."""
    response = client.post("/divide", json={"a": 10, "b": 4})
    assert response.status_code == 200
    assert response.json() == {"result a/b=": 2.5, "developer": "Dev2"}


def test_divide_par_zero():
    """La division par zero renvoie une erreur 400."""
    response = client.post("/divide", json={"a": 1, "b": 0})
    assert response.status_code == 400
    assert response.json()["detail"] == "Division by zero"


def test_list_items():
    """La liste des items renvoie un tableau d'objets avec leur id."""
    response = client.get("/items")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert all("id" in item and "name" in item for item in body)


def test_remove_item():
    """La suppression d'un item existant renvoie son id."""
    main.items[99] = main.Item(name="item99", description="item temporaire")
    response = client.delete("/remove/99")
    assert response.status_code == 200
    assert response.json() == {"deleted": 99, "developer": "Dev1"}
    assert 99 not in main.items


def test_remove_item_inexistant():
    """La suppression d'un item absent renvoie une erreur 404."""
    response = client.delete("/remove/12345")
    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


class FailingSocket:
    """Socket de substitution qui echoue a la connexion."""

    def __init__(self, *args, **kwargs):
        """Accepte la meme signature que socket.socket."""

    def connect(self, *args):
        """Simule une machine sans acces reseau."""
        raise OSError("pas de reseau")

    def getsockname(self):
        """Jamais atteint : connect echoue avant."""
        return ("0.0.0.0", 0)

    def close(self):
        """Ferme la socket de substitution."""


def test_current_ip_sans_reseau(monkeypatch):
    """Sans reseau, current_ip retombe sur l'adresse de loopback."""
    monkeypatch.setattr(main.socket, "socket", FailingSocket)
    assert main.current_ip() == "127.0.0.1"


def test_current_ip_avec_reseau():
    """Avec reseau, current_ip renvoie une adresse IPv4."""
    adresse = main.current_ip()
    assert adresse.count(".") == 3

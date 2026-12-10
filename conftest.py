"""Configuration pytest commune.

La cle API est lue au chargement du module `main`. Elle doit donc etre fixee
dans l'environnement *avant* le premier import, ce que garantit `conftest.py` :
pytest le charge toujours en premier.
"""

import os

os.environ.setdefault("API_KEY", "cle-de-test-uniquement")
os.environ.setdefault("CORS_ALLOW_ORIGINS", "http://localhost:3000")

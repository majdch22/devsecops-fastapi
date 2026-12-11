#!/usr/bin/env python3
"""Produit les schemas du rapport en PNG.

Ce sont des figures que nous dessinons (architecture, familles de controles,
mesures), pas des captures d'ecran : elles illustrent le raisonnement. Les
captures d'ecran, elles, doivent etre prises sur le depot reel et placees dans
docs/screenshots/.

Rendu par Edge ou Chrome en mode headless, donc sans dependance a installer.
"""
import pathlib
import subprocess
import sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
FIGURES = RACINE / "docs" / "figures"
TEMP = RACINE / ".figures-tmp"

NAVIGATEURS = [
    r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
]

BASE = """
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: "Segoe UI", Calibri, sans-serif; background: #fff;
         padding: 26px; color: #1a1a1a; }
  .titre { font-size: 20px; font-weight: 700; color: #0b4f6c;
           margin-bottom: 4px; }
  .sous { font-size: 13px; color: #666; margin-bottom: 20px; }
</style>
"""

# --- Figure 1 : les quatre jobs du pipeline --------------------------------
FIG1 = BASE + """
<style>
  .chaine { display: flex; align-items: stretch; gap: 0; }
  .etape { flex: 1; border: 2px solid #0b4f6c; border-radius: 6px;
           padding: 12px 10px; background: #f4f8fa; }
  .etape.barriere { border-color: #a33; background: #fdf4f4; flex: 0 0 210px; }
  .num { font-size: 11px; font-weight: 700; color: #0b4f6c;
         letter-spacing: .08em; }
  .etape.barriere .num { color: #a33; }
  .nom { font-size: 14px; font-weight: 700; margin: 5px 0 8px 0; }
  .outils { font-size: 11.5px; line-height: 1.65; color: #333; }
  .outils b { color: #0b4f6c; }
  .fleche { display: flex; align-items: center; color: #0b4f6c;
            font-size: 26px; padding: 0 9px; }
  .legende { margin-top: 18px; font-size: 11.5px; color: #555;
             border-left: 3px solid #0b4f6c; padding: 7px 11px;
             background: #f8fafb; }
</style>
<div class="titre">Figure 1 &mdash; Le pipeline : quatre jobs</div>
<div class="sous">Fichier unique <code>.github/workflows/ci.yml</code></div>
<div class="chaine">
  <div class="etape">
    <div class="num">JOB 1</div>
    <div class="nom">Qualite et tests</div>
    <div class="outils">pylint<br>pytest (21 tests)<br>couverture &ge; 90 %</div>
  </div>
  <div class="fleche">&#8594;</div>
  <div class="etape">
    <div class="num">JOB 2</div>
    <div class="nom">Securite : code<br>et dependances</div>
    <div class="outils"><b>Semgrep</b> (SAST)<br><b>Trivy</b> (depot)<br>
      Bandit &middot; pip-audit<br>Gitleaks &middot; Hadolint</div>
  </div>
  <div class="fleche">&#8594;</div>
  <div class="etape">
    <div class="num">JOB 3</div>
    <div class="nom">Securite : image<br>et application</div>
    <div class="outils">build de l'image<br><b>Trivy</b> (CVE) &middot; SBOM<br>
      <b>OWASP ZAP</b> (DAST)</div>
  </div>
  <div class="fleche">&#8594;</div>
  <div class="etape barriere">
    <div class="num">JOB 4</div>
    <div class="nom">Barriere de securite</div>
    <div class="outils">lit les 8 verdicts<br>applique la politique<br>
      <b>decide : rouge ou vert</b></div>
  </div>
</div>
<div class="legende">
  <b>Scanner d'abord, bloquer a la fin.</b> Aucun scanner ne fait echouer le
  pipeline directement : chacun va jusqu'au bout et expose son verdict. Seule la
  barriere decide. Sinon, le premier scanner en echec annulerait les jobs
  suivants et l'on perdrait les rapports a lire.
</div>
"""

# --- Figure 2 : qui regarde quoi, et quand --------------------------------
FIG2 = BASE + """
<style>
  .axe { display: flex; gap: 14px; margin-bottom: 8px; }
  .moment { flex: 1; text-align: center; font-size: 12px; font-weight: 700;
            color: #fff; background: #0b4f6c; padding: 7px; border-radius: 4px; }
  .colonnes { display: flex; gap: 14px; }
  .col { flex: 1; display: flex; flex-direction: column; gap: 8px; }
  .carte { border: 1px solid #ccd6db; border-radius: 5px; padding: 9px 11px;
           background: #fafbfc; }
  .fam { font-size: 11px; font-weight: 700; color: #0b4f6c;
         letter-spacing: .05em; }
  .out { font-size: 12.5px; font-weight: 700; margin: 3px 0 2px 0; }
  .quoi { font-size: 11px; color: #555; line-height: 1.5; }
  .exige { border-color: #0b4f6c; border-width: 2px; background: #f0f6f9; }
  .note { margin-top: 16px; font-size: 11.5px; color: #555;
          border-left: 3px solid #0b4f6c; padding: 7px 11px; background: #f8fafb; }
</style>
<div class="titre">Figure 2 &mdash; Qui regarde quoi, et a quel moment</div>
<div class="sous">Les outils encadres en gras sont ceux exiges par le sujet</div>
<div class="axe">
  <div class="moment">Le code source</div>
  <div class="moment">Les dependances</div>
  <div class="moment">L'image construite</div>
  <div class="moment">L'application en marche</div>
</div>
<div class="colonnes">
  <div class="col">
    <div class="carte exige"><div class="fam">SAST</div>
      <div class="out">Semgrep</div>
      <div class="quoi">motifs dangereux, + 2 regles ecrites pour ce projet</div></div>
    <div class="carte"><div class="fam">SAST</div>
      <div class="out">Bandit</div>
      <div class="quoi">second avis, modele de regles different</div></div>
    <div class="carte"><div class="fam">SECRETS</div>
      <div class="out">Gitleaks</div>
      <div class="quoi">tout l'historique git, pas seulement l'arbre courant</div></div>
  </div>
  <div class="col">
    <div class="carte exige"><div class="fam">SCA</div>
      <div class="out">Trivy fs</div>
      <div class="quoi">CVE des bibliotheques declarees, secrets, config</div></div>
    <div class="carte"><div class="fam">SCA</div>
      <div class="out">pip-audit</div>
      <div class="quoi">base officielle PyPA, differente de celle de Trivy</div></div>
    <div class="carte"><div class="fam">IaC</div>
      <div class="out">Hadolint</div>
      <div class="quoi">bonnes pratiques Dockerfile (consultatif)</div></div>
  </div>
  <div class="col">
    <div class="carte exige"><div class="fam">CONTENEUR</div>
      <div class="out">Trivy image</div>
      <div class="quoi">CVE des paquets systeme de ce qu'on livre reellement</div></div>
    <div class="carte"><div class="fam">INVENTAIRE</div>
      <div class="out">SBOM CycloneDX</div>
      <div class="quoi">liste exacte de ce que contient l'image</div></div>
  </div>
  <div class="col">
    <div class="carte exige"><div class="fam">DAST</div>
      <div class="out">OWASP ZAP</div>
      <div class="quoi">interroge l'application comme un attaquant, pilote par
        la specification OpenAPI</div></div>
  </div>
</div>
<div class="note">
  <b>Aucun outil ne voit tout.</b> Le SAST lit le code et peut designer la ligne
  fautive, mais ignore ce que l'application fait reellement. Le DAST voit le
  comportement reel, mais ne peut pas dire ou est le probleme dans le code. C'est
  leur combinaison qui donne une couverture utile.
</div>
"""

# --- Figure 3 : les mesures avant / apres ---------------------------------
FIG3 = BASE + """
<style>
  table { border-collapse: collapse; width: 100%; font-size: 12.5px; }
  th, td { padding: 7px 10px; border-bottom: 1px solid #e2e6e9; }
  th { background: #0b4f6c; color: #fff; text-align: left; font-size: 11.5px;
       letter-spacing: .04em; }
  td.mes { font-weight: 600; }
  td.av { color: #a33; font-weight: 700; }
  td.ap { color: #1a7a3f; font-weight: 700; }
  .barres { margin-top: 20px; }
  .bt { font-size: 12px; font-weight: 700; margin-bottom: 7px; color: #0b4f6c; }
  .lb { display: flex; align-items: center; gap: 9px; margin-bottom: 6px;
        font-size: 11.5px; }
  .lb .et { width: 92px; color: #555; }
  .bar { height: 19px; border-radius: 3px; display: flex; align-items: center;
         padding-left: 7px; color: #fff; font-weight: 700; font-size: 11px; }
  .rouge { background: #a33; }
  .vert  { background: #1a7a3f; }
  .orange{ background: #c07a1e; }
</style>
<div class="titre">Figure 3 &mdash; Mesures avant et apres durcissement</div>
<div class="sous">Toutes ces valeurs proviennent de sorties d'outils archivees dans le depot</div>
<table>
  <tr><th>Mesure</th><th>Avant</th><th>Apres</th></tr>
  <tr><td class="mes">Semgrep &mdash; findings bloquants</td><td class="av">3</td><td class="ap">0</td></tr>
  <tr><td class="mes">Trivy config (Dockerfile)</td><td class="av">2 (1 HIGH)</td><td class="ap">0</td></tr>
  <tr><td class="mes">Trivy image &mdash; CVE HIGH</td><td class="av">9</td><td class="ap">0</td></tr>
  <tr><td class="mes">Hadolint</td><td class="av">DL3042</td><td class="ap">0</td></tr>
  <tr><td class="mes">Tests unitaires</td><td class="av">14</td><td class="ap">21</td></tr>
  <tr><td class="mes">Couverture de main.py</td><td class="av">&ge; 90 %</td><td class="ap">100 %</td></tr>
  <tr><td class="mes">pylint</td><td class="av">10,00/10</td><td class="ap">10,00/10</td></tr>
</table>
<div class="barres">
  <div class="bt">Taille de l'image Docker &mdash; et pourquoi &laquo; slim &raquo; ne suffit pas</div>
  <div class="lb"><span class="et">v1 naive</span>
    <div class="bar rouge" style="width:680px">1,74 Go &mdash; image de base complete</div></div>
  <div class="lb"><span class="et">v2 slim</span>
    <div class="bar orange" style="width:79px">202 Mo</div>
    <span style="color:#a33;font-weight:700">&larr; 9 CVE HIGH subsistaient</span></div>
  <div class="lb"><span class="et">v3 + correctifs</span>
    <div class="bar vert" style="width:95px">243 Mo</div>
    <span style="color:#1a7a3f;font-weight:700">&larr; 0 CVE</span></div>
</div>
"""

FIGS = [
    ("fig-1-pipeline.png", FIG1, (1240, 520)),
    ("fig-2-familles.png", FIG2, (1240, 740)),
    ("fig-3-mesures.png", FIG3, (1100, 760)),
]


def main() -> int:
    navigateur = next((n for n in NAVIGATEURS if pathlib.Path(n).exists()), None)
    if not navigateur:
        print("Aucun navigateur trouve (Edge ou Chrome) pour le rendu.")
        return 1

    FIGURES.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(exist_ok=True)
    ok = 0

    for nom, html, (largeur, hauteur) in FIGS:
        source = TEMP / (nom.replace(".png", ".html"))
        source.write_text(f"<!DOCTYPE html><html>{html}</html>", encoding="utf-8")
        cible = FIGURES / nom
        commande = [
            navigateur, "--headless=new", "--disable-gpu",
            "--hide-scrollbars", "--force-device-scale-factor=2",
            f"--window-size={largeur},{hauteur}",
            f"--screenshot={cible}", source.resolve().as_uri(),
        ]
        subprocess.run(commande, capture_output=True, timeout=120)
        if cible.exists() and cible.stat().st_size > 0:
            from PIL import Image, ImageChops, ImageOps
            with Image.open(cible) as brut:
                im = brut.convert("RGB")
                # getbbox() cherche les pixels NON NULS : sur un fond blanc il
                # renvoie donc toute l'image. On inverse d'abord, pour que le
                # blanc devienne noir et que la boite epouse le contenu reel.
                boite = ImageChops.invert(im).getbbox()
                if boite:
                    marge = 20
                    im = im.crop((
                        max(0, boite[0] - marge), max(0, boite[1] - marge),
                        min(im.size[0], boite[2] + marge),
                        min(im.size[1], boite[3] + marge)))
                im.save(cible)
                dims = im.size
            print(f"  {nom}  {dims[0]}x{dims[1]}")
            ok += 1
        else:
            print(f"  ECHEC {nom}")

    for f in TEMP.glob("*"):
        f.unlink()
    TEMP.rmdir()
    print(f"\n{ok}/{len(FIGS)} figure(s) produite(s) dans docs/figures/")
    return 0 if ok == len(FIGS) else 1


if __name__ == "__main__":
    sys.exit(main())

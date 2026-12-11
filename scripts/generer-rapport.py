#!/usr/bin/env python3
"""Assemble tous les documents du projet en un seul rapport PDF.

Pourquoi ce script existe : la documentation est ecrite en Markdown, pratique
pour le suivi en version mais illisible hors d'un editeur adapte. Le rapport a
rendre doit etre un PDF unique, autonome, avec les captures d'ecran incluses.

Fonctionnement :
  1. lit les documents de docs/ dans l'ordre,
  2. reecrit les liens entre documents pour qu'ils fonctionnent dans un PDF,
  3. ajoute une annexe de captures d'ecran (celles presentes sont incluses,
     les manquantes apparaissent comme emplacements a remplir),
  4. ajoute une annexe de sorties brutes des outils,
  5. produit un HTML autonome, puis le convertit en PDF avec Edge ou Chrome.

Usage :
    python scripts/generer-rapport.py
    python scripts/generer-rapport.py --html-seulement
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import pathlib
import re
import subprocess
import sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"
CAPTURES = DOCS / "screenshots"
PREUVES = DOCS / "security"
SORTIE_HTML = RACINE / "rapport-devsecops.html"
SORTIE_PDF = RACINE / "rapport-devsecops.pdf"

DEPOT = "https://github.com/majdch22/devsecops-fastapi"

# Les documents, dans l'ordre du rapport.
# Le PDF est volontairement limite a un seul document de synthese : les
# documents de travail (00-plan, 03-findings, 05-pipeline...) restent dans le
# depot pour le detail, mais un rapport de 75 pages ne se lit pas.
CHAPITRES = [
    ("01", "RAPPORT.md", "Rapport"),
]

NAVIGATEURS = [
    r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
]

CSS = """
@page { size: A4; margin: 17mm 15mm 18mm 15mm; }

:root {
  --encre: #1a1a1a;
  --doux: #555;
  --trait: #d6d6d6;
  --fond-code: #f6f7f8;
  --accent: #0b4f6c;
}

* { box-sizing: border-box; }

body {
  font-family: "Segoe UI", Calibri, -apple-system, sans-serif;
  font-size: 10.5pt;
  line-height: 1.55;
  color: var(--encre);
  margin: 0;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

/* ---------- page de couverture ---------- */
.couverture {
  height: 252mm;
  display: flex;
  flex-direction: column;
  justify-content: center;
  page-break-after: always;
  text-align: center;
}
.couverture .surtitre {
  font-size: 11pt; letter-spacing: .22em; text-transform: uppercase;
  color: var(--doux); margin-bottom: 14mm;
}
.couverture h1 {
  font-size: 30pt; line-height: 1.15; margin: 0 0 6mm 0;
  border: none; padding: 0; color: var(--accent);
}
.couverture .sous-titre {
  font-size: 13pt; color: var(--doux); font-weight: 400; margin-bottom: 18mm;
}
.couverture .filet { width: 28mm; height: 2px; background: var(--accent);
                     margin: 0 auto 18mm auto; }
.couverture dl {
  display: grid; grid-template-columns: auto auto; gap: 3mm 8mm;
  justify-content: center; font-size: 11pt; margin: 0;
}
.couverture dt { text-align: right; color: var(--doux); }
.couverture dd { text-align: left; margin: 0; font-weight: 600; }
.couverture .lien { margin-top: 16mm; font-size: 9.5pt; color: var(--doux); }

/* ---------- sommaire ---------- */
.sommaire { page-break-after: always; }
.sommaire ol { list-style: none; padding-left: 0; counter-reset: ch; }
.sommaire li {
  counter-increment: ch; padding: 2.2mm 0;
  border-bottom: 1px dotted var(--trait); font-size: 11pt;
}
.sommaire li::before {
  content: counter(ch) ". "; color: var(--accent); font-weight: 700;
  margin-right: 2mm;
}

/* ---------- titres ---------- */
h1 {
  font-size: 19pt; color: var(--accent); margin: 0 0 7mm 0;
  padding-bottom: 3mm; border-bottom: 2px solid var(--accent);
  page-break-before: always; page-break-after: avoid;
}
h1.premier { page-break-before: avoid; }
h2 { font-size: 14pt; margin: 8mm 0 3mm 0; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 6mm 0 2mm 0; page-break-after: avoid; }
h4 { font-size: 10.5pt; margin: 4mm 0 2mm 0; page-break-after: avoid;
     color: var(--doux); }

p { margin: 0 0 3mm 0; orphans: 3; widows: 3; }

/* ---------- code ---------- */
pre {
  background: var(--fond-code); border: 1px solid var(--trait);
  border-left: 3px solid var(--accent);
  padding: 3mm 4mm; font-size: 8.3pt; line-height: 1.4;
  white-space: pre-wrap; word-wrap: break-word; overflow-wrap: anywhere;
  page-break-inside: avoid; margin: 3mm 0; border-radius: 2px;
}
code {
  font-family: Consolas, "Courier New", monospace;
  font-size: 9pt; background: var(--fond-code);
  padding: .4mm 1.2mm; border-radius: 2px;
}
pre code { background: none; padding: 0; font-size: inherit; }

/* ---------- tableaux ---------- */
table {
  border-collapse: collapse; width: 100%; margin: 3mm 0;
  font-size: 9pt; page-break-inside: avoid;
}
th, td {
  border: 1px solid var(--trait); padding: 1.8mm 2.4mm;
  text-align: left; vertical-align: top;
}
th { background: #eef2f4; font-weight: 600; }
tr:nth-child(even) td { background: #fafbfb; }

/* ---------- citations ---------- */
blockquote {
  margin: 3mm 0; padding: 2.5mm 4mm;
  border-left: 3px solid var(--accent); background: #f4f8fa;
  page-break-inside: avoid;
}
blockquote p:last-child { margin-bottom: 0; }

ul, ol { margin: 0 0 3mm 0; padding-left: 6mm; }
li { margin-bottom: 1mm; }
hr { border: none; border-top: 1px solid var(--trait); margin: 5mm 0; }
a { color: var(--accent); text-decoration: none; }

/* ---------- captures d'ecran ---------- */
figure {
  margin: 0 0 6mm 0; page-break-inside: avoid;
  border: 1px solid var(--trait); border-radius: 3px; padding: 2mm;
}
figure img { width: 100%; height: auto; display: block; border-radius: 2px; }
figcaption {
  font-size: 8.6pt; color: var(--doux); padding: 2mm 1mm 0 1mm;
  border-top: 1px solid var(--trait); margin-top: 2mm;
}
figcaption .nom { font-family: Consolas, monospace; color: var(--accent); }
.manquante {
  border: 1.5px dashed #bbb; background: #fcfcfc; border-radius: 3px;
  padding: 7mm 4mm; text-align: center; color: #888;
  margin-bottom: 6mm; page-break-inside: avoid;
}
.manquante .nom {
  font-family: Consolas, monospace; font-size: 9.5pt;
  color: var(--accent); display: block; margin-bottom: 1.5mm;
}
.manquante .quoi { font-size: 9pt; }
.serie { margin-top: 7mm; }

.note {
  background: #fff8e6; border: 1px solid #e8d79a; border-left: 3px solid #d4a72c;
  padding: 3mm 4mm; margin: 4mm 0; font-size: 9.5pt; border-radius: 2px;
  page-break-inside: avoid;
}
.preuve { page-break-inside: auto; margin-bottom: 6mm; }
.preuve h3 { font-family: Consolas, monospace; font-size: 10pt; }
"""


def lire(chemin: pathlib.Path) -> str:
    return chemin.read_text(encoding="utf-8", errors="replace")


def reecrire_liens(md: str) -> str:
    """Rend les liens utilisables dans un document unique.

    Les documents se referencent entre eux par nom de fichier. Dans un PDF
    assemble, ces chemins ne menent nulle part : on les remplace par des
    ancres internes, et les liens vers des fichiers de preuve par du texte.
    """
    # (texte)[00-plan.md] et (texte)[03-findings.md#vuln-01] -> ancres internes
    md = re.sub(r"\]\((?:\.\./)?(\d\d)-[a-z0-9-]+\.md(#[a-z0-9-]+)?\)",
                lambda m: f"](#chap-{m.group(1)})", md)
    # liens vers les sorties brutes -> on garde le nom en code
    md = re.sub(r"\[`([^`]+)`\]\((?:\.\./)?security/[^)]+\)", r"`\1`", md)
    md = re.sub(r"\[([^\]]+)\]\((?:\.\./)?security/[^)]+\)", r"\1 (annexe B)", md)
    # le README des captures correspond a l'annexe A du rapport
    md = re.sub(r"\[([^\]]+)\]\((?:\.\./)?screenshots/README\.md\)",
                r"\1 (annexe A)", md)
    # liens vers les scripts et fichiers du depot -> texte en code
    md = re.sub(r"\[`([^`]+)`\]\((?:\.\./)?(?:scripts|\.github|\.semgrep)/[^)]+\)",
                r"`\1`", md)
    return md


def integrer_figures(html: str) -> str:
    """Remplace les <img src="figures/..."> par l'image encodee en base64.

    Le HTML produit doit etre autonome : un chemin relatif ne survivrait ni au
    deplacement du fichier ni a la conversion PDF.
    """
    def remplacer(m):
        alt, nom = m.group(1), m.group(2)
        chemin = DOCS / "figures" / nom
        uri = image_en_base64(chemin) if chemin.exists() else None
        if not uri:
            return f'<p><em>Figure absente : {nom}</em></p>'
        return (f'<figure><img src="{uri}" alt="{alt}">'
                f'<figcaption>{alt}</figcaption></figure>')

    return re.sub(r'<img alt="([^"]*)" src="figures/([^"]+)"\s*/?>',
                  remplacer, html)


def en_html(md: str) -> str:
    import markdown
    return markdown.markdown(
        md,
        extensions=["tables", "fenced_code", "sane_lists", "attr_list", "nl2br"],
        output_format="html5",
    )


def image_en_base64(chemin: pathlib.Path) -> str | None:
    suffixes = {".png": "image/png", ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg", ".gif": "image/gif"}
    mime = suffixes.get(chemin.suffix.lower())
    if not mime:
        return None
    donnees = base64.b64encode(chemin.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{donnees}"


def lire_liste_captures() -> list[tuple[str, str, str, str]]:
    """Extrait (serie, nom_fichier, description, ou) du README des captures."""
    fichier = CAPTURES / "README.md"
    if not fichier.exists():
        return []
    entrees, serie = [], "Captures"
    for ligne in lire(fichier).split("\n"):
        m_serie = re.match(r"^##\s+(S[ée]rie\s+.+?)\s*$", ligne)
        if m_serie:
            serie = m_serie.group(1).strip()
            continue
        # Deux formes de tableau existent dans le README : trois colonnes
        # (capture | description | ou), et deux colonnes pour la serie
        # d'appariement avant/apres (capture apres | capture avant).
        m = re.match(r"^\|\s*`([^`]+\.png)`\s*\|([^|]*)\|(?:([^|]*)\|)?", ligne)
        if m:
            nom = m.group(1).strip()
            deuxieme = m.group(2).strip()
            troisieme = (m.group(3) or "").strip()
            # Si la deuxieme colonne est elle-meme une capture, c'est un
            # appariement : on le dit explicitement.
            m_paire = re.match(r"^`([^`]+\.png)`$", deuxieme)
            if m_paire:
                description = f"Pendant &laquo; apres &raquo; de {m_paire.group(1)}"
                ou = ""
            else:
                description, ou = deuxieme, troisieme
            entrees.append((serie, nom, description, ou))
    return entrees


def annexe_captures() -> str:
    entrees = lire_liste_captures()
    if not entrees:
        return ""

    presentes = sum(1 for _, nom, _, _ in entrees if (CAPTURES / nom).exists())
    morceaux = [
        '<h1 id="annexe-a">Annexe &mdash; Captures d\'ecran</h1>',
        f"<p>{presentes} capture(s) sur {len(entrees)} prevues sont incluses "
        "dans ce rapport.</p>",
    ]
    if presentes < len(entrees):
        morceaux.append(
            '<div class="note"><strong>Captures manquantes.</strong> '
            "Les emplacements en pointilles ci-dessous attendent une image. "
            "Pour les remplir : enregistrer la capture dans "
            "<code>docs/screenshots/</code> sous le nom indique, puis relancer "
            "<code>python scripts/generer-rapport.py</code>. Les images sont "
            "alors integrees automatiquement. Les mesures chiffrees du rapport "
            "ne dependent pas des captures : elles sont tracables dans "
            "l'annexe B, qui contient les sorties brutes des outils.</div>")

    serie_courante = None
    for serie, nom, description, ou in entrees:
        if serie != serie_courante:
            serie_courante = serie
            morceaux.append(f'<h2 class="serie">{serie}</h2>')
        chemin = CAPTURES / nom
        if chemin.exists():
            uri = image_en_base64(chemin)
            if uri:
                morceaux.append(
                    f'<figure><img src="{uri}" alt="{description}">'
                    f'<figcaption><span class="nom">{nom}</span> &mdash; '
                    f"{description}"
                    + (f" <em>({ou})</em>" if ou else "")
                    + "</figcaption></figure>")
                continue
        morceaux.append(
            f'<div class="manquante"><span class="nom">{nom}</span>'
            f'<span class="quoi">{description}'
            + (f"<br><em>Ou : {ou}</em>" if ou else "")
            + "</span></div>")
    return "\n".join(morceaux)


def annexe_preuves() -> str:
    if not PREUVES.exists():
        return ""
    fichiers = sorted(PREUVES.rglob("*.txt"))
    if not fichiers:
        return ""
    morceaux = [
        '<h1 id="annexe-b">Annexe B &mdash; Sorties brutes des outils</h1>',
        "<p>Les sorties telles que les outils les ont produites. Chaque chiffre "
        "cite dans le rapport provient de l'un de ces fichiers ; ils permettent "
        "de verifier les mesures sans depandre des captures d'ecran.</p>",
    ]
    for f in fichiers:
        relatif = f.relative_to(DOCS).as_posix()
        contenu = lire(f).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        morceaux.append(
            f'<div class="preuve"><h3>{relatif}</h3><pre>{contenu}</pre></div>')
    return "\n".join(morceaux)


def construire_html() -> str:
    aujourdhui = dt.date.today().strftime("%d/%m/%Y")

    couverture = f"""
<div class="couverture">
  <div class="surtitre">Projet DevOps &mdash; ISIMS</div>
  <h1>Integration d'outils de securite<br>dans un pipeline CI/CD</h1>
  <div class="sous-titre">Semgrep &middot; Trivy &middot; OWASP ZAP</div>
  <div class="filet"></div>
  <dl>
    <dt>Sujet</dt><dd>DevSecOps</dd>
    <dt>Etudiant</dt><dd>Majd Chorfi</dd>
    <dt>Application</dt><dd>API FastAPI (TP3)</dd>
    <dt>Date</dt><dd>{aujourdhui}</dd>
  </dl>
  <div class="lien">{DEPOT}</div>
</div>"""

    liens = "".join(
        f'<li><a href="#chap-{num}">{titre}</a></li>'
        for num, _, titre in CHAPITRES)
    sommaire = f"""
<div class="sommaire">
  <h1 class="premier">Sommaire</h1>
  <ol>
    {liens}
    <li><a href="#annexe-a">Annexe &mdash; Captures d'ecran</a></li>
  </ol>
</div>"""

    corps = []
    for num, fichier, titre in CHAPITRES:
        chemin = DOCS / fichier
        if not chemin.exists():
            print(f"  ATTENTION : {fichier} absent, chapitre ignore")
            continue
        md = reecrire_liens(lire(chemin))
        # Le premier titre de niveau 1 du document porte l'ancre du chapitre.
        html = integrer_figures(en_html(md))
        html = re.sub(r"<h1>", f'<h1 class="premier" id="chap-{num}">', html, count=1)
        if "<h1" not in html:
            html = f'<h1 id="chap-{num}">{titre}</h1>' + html
        corps.append(html)
        print(f"  chapitre {num} : {fichier}")

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Rapport DevSecOps &mdash; Majd Chorfi</title>
<style>{CSS}</style>
</head>
<body>
{couverture}
{"".join(corps)}
{annexe_captures()}
</body>
</html>"""


def convertir_en_pdf(html: pathlib.Path, pdf: pathlib.Path) -> bool:
    navigateur = next((n for n in NAVIGATEURS if pathlib.Path(n).exists()), None)
    if not navigateur:
        print("  Aucun navigateur trouve pour la conversion PDF.")
        print("  Ouvrez le HTML et faites Ctrl+P -> Enregistrer au format PDF.")
        return False

    uri = html.resolve().as_uri()
    commande = [
        navigateur,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=10000",
        f"--print-to-pdf={pdf.resolve()}",
        uri,
    ]
    print(f"  conversion avec {pathlib.Path(navigateur).name} ...")
    try:
        r = subprocess.run(commande, capture_output=True, timeout=240)
    except subprocess.TimeoutExpired:
        print("  delai depasse.")
        return False
    if pdf.exists() and pdf.stat().st_size > 0:
        return True
    print(f"  echec (code {r.returncode})")
    err = (r.stderr or b"").decode("utf-8", "replace").strip()
    if err:
        print("  " + err[:400])
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html-seulement", action="store_true",
                    help="produire le HTML sans le convertir en PDF")
    args = ap.parse_args()

    try:
        import markdown  # noqa: F401
    except ImportError:
        print("Le module 'markdown' est requis :  pip install markdown")
        return 1

    print("Assemblage du rapport")
    html = construire_html()
    SORTIE_HTML.write_text(html, encoding="utf-8")
    ko = SORTIE_HTML.stat().st_size / 1024
    print(f"  HTML : {SORTIE_HTML.name}  ({ko:.0f} Ko)")

    if args.html_seulement:
        return 0

    if convertir_en_pdf(SORTIE_HTML, SORTIE_PDF):
        mo = SORTIE_PDF.stat().st_size / (1024 * 1024)
        print(f"  PDF  : {SORTIE_PDF.name}  ({mo:.1f} Mo)")
        print(f"\nRapport pret : {SORTIE_PDF}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())

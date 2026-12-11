#!/usr/bin/env python3
"""Produit le rapport au format Word (.docx) a partir de docs/RAPPORT.md.

Le PDF sert a rendre le document ; le .docx sert a le retoucher, y inserer des
captures a la main ou l'adapter a un gabarit impose.

Usage :
    python scripts/generer-rapport-docx.py
"""
from __future__ import annotations

import datetime as dt
import pathlib
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"
SOURCE = DOCS / "RAPPORT.md"
CAPTURES = DOCS / "screenshots"
SORTIE = RACINE / "rapport-devsecops.docx"

DEPOT = "https://github.com/majdch22/devsecops-fastapi"
ACCENT = RGBColor(0x0B, 0x4F, 0x6C)
DOUX = RGBColor(0x55, 0x55, 0x55)
LARGEUR_UTILE = Cm(16.0)


def ombrer(element, couleur: str) -> None:
    """Applique une couleur de fond a un paragraphe ou une cellule."""
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:fill"), couleur)
    element.get_or_add_pPr().append(sh) if hasattr(element, "get_or_add_pPr") \
        else element.append(sh)


def bordure_gauche(paragraphe, couleur: str = "0B4F6C") -> None:
    pPr = paragraphe._p.get_or_add_pPr()
    bordures = OxmlElement("w:pBdr")
    gauche = OxmlElement("w:left")
    gauche.set(qn("w:val"), "single")
    gauche.set(qn("w:sz"), "18")
    gauche.set(qn("w:space"), "8")
    gauche.set(qn("w:color"), couleur)
    bordures.append(gauche)
    pPr.append(bordures)


def ecrire_inline(paragraphe, texte: str) -> None:
    """Rend **gras**, *italique* et `code` dans un paragraphe."""
    for morceau in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", texte):
        if not morceau:
            continue
        if morceau.startswith("**") and morceau.endswith("**"):
            paragraphe.add_run(morceau[2:-2]).bold = True
        elif morceau.startswith("`") and morceau.endswith("`"):
            r = paragraphe.add_run(morceau[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(9.5)
            r.font.color.rgb = ACCENT
        elif morceau.startswith("*") and morceau.endswith("*") and len(morceau) > 2:
            paragraphe.add_run(morceau[1:-1]).italic = True
        else:
            paragraphe.add_run(morceau)


def nettoyer(texte: str) -> str:
    """Retire la syntaxe Markdown residuelle (liens, ancres)."""
    texte = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", texte)
    texte = re.sub(r"\s*\{#[a-z0-9-]+\}", "", texte)
    texte = texte.replace("&mdash;", "—").replace("&laquo;", "«")
    texte = texte.replace("&raquo;", "»").replace("&ge;", "≥")
    return texte


def couverture(doc: Document) -> None:
    for _ in range(6):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("PROJET DEVOPS — ISIMS")
    r.font.size = Pt(11)
    r.font.color.rgb = DOUX

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Integration d'outils de securite\ndans un pipeline CI/CD")
    r.font.size = Pt(26)
    r.bold = True
    r.font.color.rgb = ACCENT

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Semgrep · Trivy · OWASP ZAP")
    r.font.size = Pt(14)
    r.font.color.rgb = DOUX

    doc.add_paragraph()
    for etiquette, valeur in [
        ("Sujet", "DevSecOps"),
        ("Etudiant", "Majd Chorfi"),
        ("Application", "API FastAPI (TP3)"),
        ("Date", dt.date.today().strftime("%d/%m/%Y")),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(f"{etiquette} : ")
        r.font.color.rgb = DOUX
        r.font.size = Pt(11)
        r = p.add_run(valeur)
        r.bold = True
        r.font.size = Pt(11)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(DEPOT)
    r.font.size = Pt(9.5)
    r.font.color.rgb = DOUX

    doc.paragraphs[-1].runs[-1].add_break(WD_BREAK.PAGE)


def ajouter_tableau(doc: Document, lignes: list[str]) -> None:
    cellules = [[c.strip() for c in l.strip().strip("|").split("|")]
                for l in lignes]
    entete, corps = cellules[0], cellules[2:]
    largeur = len(entete)

    table = doc.add_table(rows=1, cols=largeur)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for i, titre in enumerate(entete):
        cel = table.rows[0].cells[i]
        cel.text = ""
        ombrer(cel._tc, "0B4F6C")
        p = cel.paragraphs[0]
        r = p.add_run(nettoyer(titre).replace("**", ""))
        r.bold = True
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for n, ligne in enumerate(corps):
        cellules_ligne = table.add_row().cells
        for i, valeur in enumerate(ligne[:largeur]):
            cel = cellules_ligne[i]
            cel.text = ""
            if n % 2 == 1:
                ombrer(cel._tc, "F4F7F8")
            p = cel.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            ecrire_inline(p, nettoyer(valeur))
            for r in p.runs:
                r.font.size = Pt(9)


def ajouter_code(doc: Document, lignes: list[str]) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    ombrer(p._p, "F4F6F7")
    bordure_gauche(p)
    r = p.add_run("\n".join(lignes))
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)


def ajouter_image(doc: Document, chemin: pathlib.Path, legende: str) -> None:
    if not chemin.exists():
        p = doc.add_paragraph()
        r = p.add_run(f"[ image absente : {chemin.name} ]")
        r.italic = True
        r.font.color.rgb = DOUX
        return
    doc.add_picture(str(chemin), width=LARGEUR_UTILE)
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if legende:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(legende)
        r.italic = True
        r.font.size = Pt(9)
        r.font.color.rgb = DOUX


def convertir(doc: Document, markdown: str) -> None:
    lignes = markdown.split("\n")
    i, premier_titre = 0, True

    while i < len(lignes):
        ligne = lignes[i]

        # --- bloc de code ---
        if ligne.strip().startswith("```"):
            bloc, i = [], i + 1
            while i < len(lignes) and not lignes[i].strip().startswith("```"):
                bloc.append(lignes[i])
                i += 1
            ajouter_code(doc, bloc)
            i += 1
            continue

        # --- image ---
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", ligne.strip())
        if m:
            ajouter_image(doc, DOCS / m.group(2), nettoyer(m.group(1)))
            i += 1
            continue

        # --- tableau ---
        if ligne.strip().startswith("|") and i + 1 < len(lignes) \
                and re.match(r"^\|[\s:|-]+\|", lignes[i + 1].strip()):
            bloc = []
            while i < len(lignes) and lignes[i].strip().startswith("|"):
                bloc.append(lignes[i])
                i += 1
            if len(bloc) >= 2:
                ajouter_tableau(doc, bloc)
            continue

        # --- titres ---
        m = re.match(r"^(#{1,4})\s+(.*)$", ligne)
        if m:
            niveau, texte = len(m.group(1)), nettoyer(m.group(2))
            if niveau == 1 and not premier_titre:
                doc.add_page_break()
            premier_titre = False
            titre = doc.add_heading(level=min(niveau, 4))
            r = titre.add_run(texte)
            r.font.color.rgb = ACCENT
            r.font.size = Pt({1: 18, 2: 13.5, 3: 11.5, 4: 10.5}[niveau])
            i += 1
            continue

        # --- citation ---
        if ligne.strip().startswith(">"):
            bloc = []
            while i < len(lignes) and lignes[i].strip().startswith(">"):
                bloc.append(lignes[i].strip().lstrip(">").strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            ombrer(p._p, "F2F7F9")
            bordure_gauche(p)
            ecrire_inline(p, nettoyer(" ".join(bloc)))
            continue

        # --- listes ---
        m = re.match(r"^\s*[-*]\s+(.*)$", ligne)
        if m:
            p = doc.add_paragraph(style="List Bullet")
            ecrire_inline(p, nettoyer(m.group(1)))
            i += 1
            continue
        m = re.match(r"^\s*\d+\.\s+(.*)$", ligne)
        if m:
            p = doc.add_paragraph(style="List Number")
            ecrire_inline(p, nettoyer(m.group(1)))
            i += 1
            continue

        # --- separateur ---
        if ligne.strip() == "---":
            i += 1
            continue

        # --- paragraphe ---
        if ligne.strip():
            bloc = []
            while i < len(lignes) and lignes[i].strip() \
                    and not re.match(r"^(#{1,4}\s|\||>|```|!\[|\s*[-*]\s|\s*\d+\.\s)",
                                     lignes[i]) \
                    and lignes[i].strip() != "---":
                bloc.append(lignes[i].strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            ecrire_inline(p, nettoyer(" ".join(bloc)))
            continue

        i += 1


def annexe_captures(doc: Document) -> None:
    fichier = CAPTURES / "README.md"
    if not fichier.exists():
        return
    entrees, serie = [], ""
    for ligne in fichier.read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^##\s+(S[ée]rie\s+.+?)\s*$", ligne)
        if m:
            serie = m.group(1).strip()
            continue
        m = re.match(r"^\|\s*`([^`]+\.png)`\s*\|([^|]*)\|([^|]*)\|", ligne)
        if m:
            entrees.append((serie, m.group(1).strip(),
                            m.group(2).strip(), m.group(3).strip()))
    if not entrees:
        return

    doc.add_page_break()
    titre = doc.add_heading(level=1)
    r = titre.add_run("Annexe — Captures d'ecran")
    r.font.color.rgb = ACCENT
    r.font.size = Pt(18)

    presentes = sum(1 for _, nom, _, _ in entrees if (CAPTURES / nom).exists())
    p = doc.add_paragraph()
    ecrire_inline(p, f"{presentes} capture(s) sur {len(entrees)} prevues.")
    if presentes < len(entrees):
        p = doc.add_paragraph()
        ombrer(p._p, "FFF8E6")
        bordure_gauche(p, "D4A72C")
        ecrire_inline(p, "**Captures manquantes.** Enregistrer l'image dans "
                         "`docs/screenshots/` sous le nom indique, puis relancer "
                         "`python scripts/generer-rapport-docx.py`. Les mesures "
                         "chiffrees du rapport ne dependent pas des captures : "
                         "elles sont tracables dans `docs/security/`.")

    serie_courante = None
    for serie, nom, description, ou in entrees:
        if serie != serie_courante:
            serie_courante = serie
            t = doc.add_heading(level=2)
            r = t.add_run(serie)
            r.font.color.rgb = ACCENT
            r.font.size = Pt(13.5)
        chemin = CAPTURES / nom
        if chemin.exists():
            doc.add_picture(str(chemin), width=LARGEUR_UTILE)
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ecrire_inline(p, f"`{nom}` — {description}")
            for r in p.runs:
                r.font.size = Pt(9)
        else:
            p = doc.add_paragraph()
            ombrer(p._p, "FAFAFA")
            bordure_gauche(p, "BBBBBB")
            ecrire_inline(p, f"`{nom}`\n{description}"
                             + (f"\nOu : {ou}" if ou else ""))
            for r in p.runs:
                r.font.size = Pt(9.5)


def main() -> int:
    if not SOURCE.exists():
        print(f"Introuvable : {SOURCE}")
        return 1

    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    couverture(doc)
    convertir(doc, SOURCE.read_text(encoding="utf-8"))
    annexe_captures(doc)
    doc.save(SORTIE)

    ko = SORTIE.stat().st_size / 1024
    print(f"Word : {SORTIE.name}  ({ko:.0f} Ko)")
    print(f"\n{SORTIE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

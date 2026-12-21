"""Impression des bulletins de salaire : liste des bulletins rangés (avec leur nombre de pages) et assemblage
des bulletins choisis en un seul PDF, montré en aperçu puis imprimé depuis la page.

Rien n'est enregistré : le PDF assemblé est envoyé à la page et n'existe qu'en mémoire."""
import io
import logging
import os
from pathlib import Path

import bibliotheque

# Nombre de pages de chaque bulletin, gardé en mémoire tant que le fichier ne change pas.
_pages = {}


def nombre_pages(chemin: str) -> int:
    """Nombre de pages d'un PDF (1 si le fichier ne se lit pas : il sera signalé à l'assemblage)."""
    try:
        etat = os.stat(chemin)
    except OSError:
        return 0
    cle = (chemin, etat.st_mtime_ns, etat.st_size)
    if cle not in _pages:
        try:
            from pypdf import PdfReader
            logging.getLogger("pypdf").setLevel(logging.ERROR)
            _pages[cle] = max(1, len(PdfReader(chemin).pages))
        except Exception:  # noqa: BLE001 — fichier abîmé ou module absent : on compte une page
            return 1
    return _pages[cle]


def bulletins(dossier: str) -> list:
    """Tous les bulletins rangés dans le dossier : [{famille, periode, chemin, nom, pages}], triés par famille puis mois."""
    if not dossier or not os.path.isdir(dossier):
        return []
    liste = []
    for famille, mois in bibliotheque.fichiers_dossier(dossier).items():
        for periode, chemins in mois.items():
            for chemin in chemins:
                liste.append({"famille": famille, "periode": periode, "chemin": chemin,
                              "nom": Path(chemin).stem, "pages": nombre_pages(chemin)})
    return liste


def assembler(chemins: list, dossier: str) -> tuple:
    """Réunit les bulletins demandés, dans l'ordre donné, en un seul PDF. Seuls les bulletins du dossier sont
    acceptés. Rend (contenu du PDF, nombre de pages, noms des fichiers illisibles)."""
    from pypdf import PdfReader, PdfWriter
    logging.getLogger("pypdf").setLevel(logging.ERROR)

    connus = {b["chemin"] for b in bulletins(dossier)}
    ecrivain = PdfWriter()
    illisibles = []
    for chemin in chemins:
        if chemin not in connus:
            continue
        try:
            for page in PdfReader(chemin).pages:
                ecrivain.add_page(page)
        except Exception:  # noqa: BLE001
            illisibles.append(Path(chemin).name)
    if not len(ecrivain.pages):
        raise ValueError("Aucun bulletin à imprimer.")
    sortie = io.BytesIO()
    ecrivain.write(sortie)
    return sortie.getvalue(), len(ecrivain.pages), illisibles

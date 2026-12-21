"""Impression des bulletins de salaire : liste des bulletins rangés (avec leur nombre de pages), image de chaque
page pour l'aperçu (pypdfium2) et assemblage des bulletins choisis en un seul PDF, imprimé depuis la page.

Rien n'est enregistré : images et PDF assemblé sont envoyés à la page et n'existent qu'en mémoire."""
import io
import logging
import os
import threading
from collections import OrderedDict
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


def dans_dossier(chemin: str, dossier: str) -> bool:
    """Vrai pour un PDF rangé dans le dossier des bulletins (aucun autre fichier n'est montré)."""
    if not chemin or not dossier or not chemin.lower().endswith(".pdf"):
        return False
    try:
        Path(chemin).resolve().relative_to(Path(dossier).resolve())
    except (OSError, ValueError):
        return False
    return os.path.isfile(chemin)


# Images des pages déjà dessinées (les plus récentes), et verrou : pdfium ne dessine qu'une page à la fois.
LARGEURS = {"petite": 360, "grande": 1300}
_images = OrderedDict()
_verrou = threading.Lock()


def image_page(chemin: str, page: int, taille: str = "petite"):
    """Image JPEG d'une page d'un bulletin, ou None (page absente, fichier illisible, module pas encore installé)."""
    try:
        etat = os.stat(chemin)
    except OSError:
        return None
    largeur = LARGEURS.get(taille, LARGEURS["petite"])
    cle = (chemin, etat.st_mtime_ns, etat.st_size, page, largeur)
    with _verrou:
        if cle in _images:
            _images.move_to_end(cle)
            return _images[cle]
        try:
            import pypdfium2
            document = pypdfium2.PdfDocument(chemin)
            try:
                if not 0 <= page < len(document):
                    return None
                feuille = document[page]
                image = feuille.render(scale=largeur / feuille.get_width()).to_pil().convert("RGB")
            finally:
                document.close()
            sortie = io.BytesIO()
            image.save(sortie, "JPEG", quality=82)
        except Exception:  # noqa: BLE001 — l'aperçu montre alors une page blanche avec le nom du bulletin
            return None
        _images[cle] = sortie.getvalue()
        while len(_images) > 300:
            _images.popitem(last=False)
        return _images[cle]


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

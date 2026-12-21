"""Impression des bulletins : liste des bulletins rangés avec leur nombre de pages, assemblage en un seul PDF
(ordre demandé respecté, fichiers hors du dossier refusés). Données fictives."""
import io
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from pypdf import PdfReader, PdfWriter  # noqa: E402

import impression  # noqa: E402


def pdf(chemin, pages):
    ecrivain = PdfWriter()
    for _ in range(pages):
        ecrivain.add_blank_page(width=595, height=842)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "wb") as f:
        ecrivain.write(f)


racine = Path(tempfile.mkdtemp())
dossier = racine / "Bulletins de salaire"
pdf(dossier / "Dupont" / "Bulletin de salaire - Dupont - 2026-08.pdf", 1)
pdf(dossier / "Dupont" / "Bulletin de salaire - Dupont - 2026-09.pdf", 2)
pdf(dossier / "Martin" / "2026" / "Bulletin de salaire - Martin - 2026-09.pdf", 1)
pdf(dossier / "Martin" / "2026" / "Bulletin de salaire - Martin - 2026-09 - Léa.pdf", 1)
dehors = racine / "autre.pdf"
pdf(dehors, 3)

liste = impression.bulletins(str(dossier))
assert [(b["famille"], b["periode"], b["pages"]) for b in liste] == [
    ("Dupont", "2026-08", 1), ("Dupont", "2026-09", 2), ("Martin", "2026-09", 1), ("Martin", "2026-09", 1)], liste
assert impression.bulletins("") == [] and impression.bulletins(str(racine / "absent")) == []

# Ordre donné respecté, fichier hors du dossier ignoré.
chemins = [liste[2]["chemin"], str(dehors), liste[1]["chemin"]]
contenu, pages, illisibles = impression.assembler(chemins, str(dossier))
assert pages == 3 and not illisibles, (pages, illisibles)
assert len(PdfReader(io.BytesIO(contenu)).pages) == 3

# Fichier abîmé : laissé de côté et signalé.
abime = dossier / "Durand" / "Bulletin de salaire - Durand - 2026-09.pdf"
abime.parent.mkdir(parents=True)
abime.write_bytes(b"pas un pdf")
contenu, pages, illisibles = impression.assembler([str(abime), liste[0]["chemin"]], str(dossier))
assert pages == 1 and illisibles == [abime.name], illisibles

# Aperçu : image JPEG d'une page, rien pour une page absente ; seuls les PDF du dossier sont montrés.
image = impression.image_page(liste[1]["chemin"], 1)
assert image and image[:2] == b"\xff\xd8", "image de la page attendue"
assert impression.image_page(liste[1]["chemin"], 1) is image, "image gardée en mémoire"
assert impression.image_page(liste[1]["chemin"], 2) is None and impression.image_page(str(abime), 0) is None
assert impression.dans_dossier(liste[0]["chemin"], str(dossier))
assert not impression.dans_dossier(str(dehors), str(dossier))
assert not impression.dans_dossier(str(dossier / ".." / "autre.pdf"), str(dossier))
assert not impression.dans_dossier(liste[0]["chemin"], "")

# Rien d'imprimable : erreur claire.
try:
    impression.assembler([str(dehors)], str(dossier))
    raise AssertionError("aurait dû refuser")
except ValueError as e:
    assert "Aucun bulletin" in str(e)

print("OK impression")

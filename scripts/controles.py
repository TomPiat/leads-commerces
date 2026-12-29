import csv
import gzip
import io
import json
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path
import urllib.request

DATASET = "5593aab9c751df35d8a453ba"
JOURS = 365


def norm(s):
    # "Date d'inspection" -> "date_d_inspection"
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def champ(o, motifs, interdits=()):
    for k, v in o.items():
        kn = norm(k)
        if v and any(m in kn for m in motifs) and not any(i in kn for i in interdits):
            return v.strip()
    return ""


def iso(d):
    d = (d or "").strip()[:10]
    if "/" in d:
        j, m, a = d.split("/")
        return f"{a}-{m}-{j}"
    return d


with urllib.request.urlopen(f"https://www.data.gouv.fr/api/1/datasets/{DATASET}/") as rep:
    ds = json.load(rep)
url = next(r["url"] for r in ds["resources"] if r.get("format", "").lower() == "csv")
print("Téléchargement :", url)

with urllib.request.urlopen(url) as rep:
    brut = rep.read()
if brut[:2] == b"\x1f\x8b":
    brut = gzip.decompress(brut)
    print("Fichier compressé : décompressé")

texte = brut.decode("utf-8", "replace").lstrip("\ufeff")
premiere = texte.split("\n", 1)[0]
sep = ";" if premiere.count(";") > premiere.count(",") else ","
lignes = list(csv.DictReader(io.StringIO(texte, newline=""), delimiter=sep))
print("Lignes lues :", len(lignes))
if lignes:
    print("Colonnes :", [norm(k) for k in lignes[0].keys()])

# Date la plus récente du fichier
dates = [iso(champ(o, ["inspection"])) for o in lignes]
dates = [d for d in dates if re.match(r"\d{4}-\d{2}-\d{2}$", d)]
recente = max(dates) if dates else date.today().isoformat()
print("Date la plus récente dans le fichier :", recente)

depuis = (date.fromisoformat(recente) - timedelta(days=JOURS)).isoformat()
print("Période retenue : depuis le", depuis)

resultats = []
for o in lignes:
    d = iso(champ(o, ["inspection"]))
    if not re.match(r"\d{4}-\d{2}-\d{2}$", d) or d < depuis:
        continue
    resultats.append({
        "nom": champ(o, ["libelle_de_l_etablissement", "libelle_etablissement", "nom_etablissement", "etablissement"], ("code", "identifiant", "siret")) or "(sans nom)",
        "adresse": champ(o, ["adresse"], ("code",)),
        "cp": champ(o, ["code_postal"]),
        "commune": champ(o, ["libelle_commune", "commune"], ("code",)),
        "date": d,
        "activite": "",
        "niveau": champ(o, ["synthese", "evaluation"]),
    })

resultats.sort(key=lambda r: r["date"], reverse=True)
Path("docs/data").mkdir(parents=True, exist_ok=True)
with open("docs/data/controles.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, separators=(",", ":"))
print(f"{len(resultats)} contrôles écrits dans docs/data/controles.json")

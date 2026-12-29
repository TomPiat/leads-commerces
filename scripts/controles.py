import csv
import io
import json
import os
from datetime import date, timedelta
from pathlib import Path
import urllib.request

DATASET = "5593aab9c751df35d8a453ba"
DEPARTEMENTS = ["37", "36", "41", "49", "72", "86", "18"]
JOURS = 365

with urllib.request.urlopen(f"https://www.data.gouv.fr/api/1/datasets/{DATASET}/") as rep:
    ds = json.load(rep)
url = next(r["url"] for r in ds["resources"] if r.get("format", "").lower() == "csv")
print("Téléchargement :", url)

with urllib.request.urlopen(url) as rep:
    texte = rep.read().decode("utf-8", "replace")

premiere = texte.split("\n", 1)[0]
sep = ";" if premiere.count(";") > premiere.count(",") else ","
lignes = csv.DictReader(io.StringIO(texte), delimiter=sep)


def val(o, noms, sans_code=False):
    for n in noms:
        for k, v in o.items():
            kl = (k or "").lower()
            if n in kl and v and not (sans_code and "code" in kl):
                return v.strip()
    return ""


def iso(d):
    if "/" in d:
        j, m, a = d[:10].split("/")
        return f"{a}-{m}-{j}"
    return d[:10]


depuis = (date.today() - timedelta(days=JOURS)).isoformat()
resultats = []
for o in lignes:
    cp = val(o, ["code_postal", "codepostal"])
    code = val(o, ["insee", "code_commune", "codecommune"])
    if not any(cp.startswith(d) or code.startswith(d) for d in DEPARTEMENTS):
        continue
    d = iso(val(o, ["date_inspection", "date_ins", "date"]))
    if not d or d < depuis:
        continue
    resultats.append({
        "nom": val(o, ["libelle_etablissement", "app_libelle", "nom", "enseigne"], True) or "(sans nom)",
        "adresse": val(o, ["adresse"], True),
        "cp": cp,
        "commune": val(o, ["libelle_commune", "commune", "ville"], True),
        "date": d,
        "activite": "",
        "niveau": val(o, ["synthese", "eval", "niveau"]),
    })

resultats.sort(key=lambda r: r["date"], reverse=True)
Path("docs/data").mkdir(parents=True, exist_ok=True)
with open("docs/data/controles.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, separators=(",", ":"))
print(f"{len(resultats)} contrôles écrits dans docs/data/controles.json")

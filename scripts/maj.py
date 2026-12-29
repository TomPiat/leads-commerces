import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

KEY = os.environ["INSEE_KEY"]
JOURS = int(os.environ.get("JOURS") or "3")
DOSSIER = Path("docs/data/creations")
DOSSIER.mkdir(parents=True, exist_ok=True)


def appel(q, debut):
    params = urllib.parse.urlencode({"q": q, "nombre": 1000, "debut": debut}, quote_via=urllib.parse.quote)
    req = urllib.request.Request(
        "https://api.insee.fr/api-sirene/3.11/siret?" + params,
        headers={"X-INSEE-Api-Key-Integration": KEY, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req) as rep:
        return json.load(rep)


def recupere_jour(jour):
    """Toutes les créations de la France entière pour un jour donné."""
    q = f"dateCreationEtablissement:[{jour} TO {jour}]"
    out = []
    debut = 0
    while True:
        data = appel(q, debut)
        etabs = data.get("etablissements", [])
        for e in etabs:
            p = (e.get("periodesEtablissement") or [{}])[0]
            if p.get("etatAdministratifEtablissement", "A") != "A":
                continue
            u = e.get("uniteLegale") or {}
            a = e.get("adresseEtablissement") or {}
            rue = " ".join(x for x in [a.get("numeroVoieEtablissement"), a.get("typeVoieEtablissement"), a.get("libelleVoieEtablissement")] if x)
            if "[ND]" in rue:
                continue  # personnes qui demandent la confidentialité : on ne les garde pas
            nom = (p.get("denominationUsuelleEtablissement") or p.get("enseigne1Etablissement")
                   or u.get("denominationUniteLegale")
                   or " ".join(x for x in [u.get("prenomUsuelUniteLegale"), u.get("nomUniteLegale")] if x)
                   or "(sans nom)")
            out.append({
                "nom": nom,
                "adresse": rue,
                "cp": a.get("codePostalEtablissement") or "",
                "commune": a.get("libelleCommuneEtablissement") or "",
                "date": e.get("dateCreationEtablissement") or jour,
                "activite": p.get("activitePrincipaleEtablissement") or "",
                "siret": e.get("siret") or "",
            })
        if len(etabs) < 1000 or debut >= 9000:
            break
        debut += 1000
        time.sleep(2.5)
    return out


def ecrit_mois(mois, nouvelles):
    fichier = DOSSIER / f"{mois}.json"
    existants = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else []
    connus = {r["siret"] + r["date"] for r in existants}
    ajoutes = [r for r in nouvelles if (r["siret"] + r["date"]) not in connus]
    tout = existants + ajoutes
    tout.sort(key=lambda r: r["date"], reverse=True)
    fichier.write_text(json.dumps(tout, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{mois} : {len(ajoutes)} ajoutées, {len(tout)} au total")


aujourdhui = date.today()
par_mois = {}
for i in range(JOURS, -1, -1):
    jour = (aujourdhui - timedelta(days=i)).isoformat()
    lignes = recupere_jour(jour)
    print(f"{jour} : {len(lignes)} créations")
    par_mois.setdefault(jour[:7], []).extend(lignes)
    time.sleep(2)

for mois, lignes in par_mois.items():
    ecrit_mois(mois, lignes)

# Totaux par mois et par département, pour le graphique
stats = {}
for f in sorted(DOSSIER.glob("*.json")):
    par_dep = {}
    for r in json.loads(f.read_text(encoding="utf-8")):
        dep = (r.get("cp") or "")[:2]
        par_dep[dep] = par_dep.get(dep, 0) + 1
    stats[f.stem] = par_dep
Path("docs/data").mkdir(parents=True, exist_ok=True)
Path("docs/data/stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=0), encoding="utf-8")
print("Statistiques écrites.")

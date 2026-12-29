import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

KEY = os.environ["INSEE_KEY"]
DEPARTEMENTS = ["37", "36", "41", "49", "72", "86", "18"]
JOURS = 3

aujourdhui = date.today()
depuis = (aujourdhui - timedelta(days=JOURS)).isoformat()
jusqu_a = aujourdhui.isoformat()
q = f"dateCreationEtablissement:[{depuis} TO {jusqu_a}]"


def appel(debut):
    params = urllib.parse.urlencode({"q": q, "nombre": 1000, "debut": debut}, quote_via=urllib.parse.quote)
    req = urllib.request.Request(
        "https://api.insee.fr/api-sirene/3.11/siret?" + params,
        headers={"X-INSEE-Api-Key-Integration": KEY, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req) as rep:
        return json.load(rep)


resultats = []
debut = 0
while True:
    data = appel(debut)
    etabs = data.get("etablissements", [])
    for e in etabs:
        u = e.get("uniteLegale") or {}
        a = e.get("adresseEtablissement") or {}
        p = (e.get("periodesEtablissement") or [{}])[0]
        if p.get("etatAdministratifEtablissement", "A") != "A":
            continue
        code = a.get("codeCommuneEtablissement") or ""
        if not any(code.startswith(d) for d in DEPARTEMENTS):
            continue
        nom = (p.get("denominationUsuelleEtablissement") or p.get("enseigne1Etablissement")
               or u.get("denominationUniteLegale")
               or " ".join(x for x in [u.get("prenomUsuelUniteLegale"), u.get("nomUniteLegale")] if x))
        rue = " ".join(x for x in [a.get("numeroVoieEtablissement"), a.get("typeVoieEtablissement"), a.get("libelleVoieEtablissement")] if x)
        resultats.append({
            "nom": nom or "(sans nom)",
            "adresse": rue,
            "cp": a.get("codePostalEtablissement") or "",
            "commune": a.get("libelleCommuneEtablissement") or "",
            "date": e.get("dateCreationEtablissement") or "",
            "activite": p.get("activitePrincipaleEtablissement") or "",
            "siret": e.get("siret") or "",
        })
    print(f"Page débutant à {debut} : {len(etabs)} établissements lus, {len(resultats)} retenus jusqu'ici")
    if len(etabs) < 1000 or debut >= 9000:
        break
    debut += 1000
    time.sleep(2)

resultats.sort(key=lambda r: r["date"], reverse=True)
os.makedirs("docs", exist_ok=True)
with open("docs/nouveaux.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=0)
print(f"{len(resultats)} créations écrites dans docs/nouveaux.json")

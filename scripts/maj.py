import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

KEY = os.environ["INSEE_KEY"]
DEPARTEMENTS = ["37", "72", "41"]
JOURS = 60

aujourdhui = date.today()
depuis = (aujourdhui - timedelta(days=JOURS)).isoformat()
jusqu_a = aujourdhui.isoformat()
resultats = []

for dep in DEPARTEMENTS:
    debut = 0
    while True:
        q = (f"etatAdministratifEtablissement:A AND "
             f"dateCreationEtablissement:[{depuis} TO {jusqu_a}] AND "
             f"codeCommuneEtablissement:{dep}*")
                params = urllib.parse.urlencode({"q": q, "nombre": 1000, "debut": debut}, quote_via=urllib.parse.quote)
        req = urllib.request.Request(
            "https://api.insee.fr/api-sirene/3.11/siret?" + params,
            headers={"X-INSEE-Api-Key-Integration": KEY, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req) as rep:
                data = json.load(rep)
        except urllib.error.HTTPError as err:
            print("Message de l'INSEE :", err.code, err.read().decode("utf-8", "replace"))
            raise
        etabs = data.get("etablissements", [])
        for e in etabs:
            u = e.get("uniteLegale", {})
            a = e.get("adresseEtablissement", {})
            p = (e.get("periodesEtablissement") or [{}])[0]
            nom = (p.get("denominationUsuelleEtablissement") or p.get("enseigne1Etablissement")
                   or u.get("denominationUniteLegale")
                   or " ".join(x for x in [u.get("prenomUsuelUniteLegale"), u.get("nomUniteLegale")] if x))
            rue = " ".join(x for x in [a.get("numeroVoieEtablissement"), a.get("typeVoieEtablissement"), a.get("libelleVoieEtablissement")] if x)
            resultats.append({
                "nom": nom or "(sans nom)",
                "adresse": rue,
                "cp": a.get("codePostalEtablissement", ""),
                "commune": a.get("libelleCommuneEtablissement", ""),
                "date": e.get("dateCreationEtablissement", ""),
                "activite": p.get("activitePrincipaleEtablissement", ""),
                "siret": e.get("siret", ""),
            })
        if len(etabs) < 1000:
            break
        debut += 1000

resultats.sort(key=lambda r: r["date"], reverse=True)
os.makedirs("docs", exist_ok=True)
with open("docs/nouveaux.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=0)
print(f"{len(resultats)} créations écrites dans docs/nouveaux.json")

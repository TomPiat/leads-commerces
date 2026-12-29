import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

KEY = os.environ["INSEE_KEY"]
DEPARTEMENTS = ["37", "72", "41"]
JOURS = 30

aujourdhui = date.today()
depuis = (aujourdhui - timedelta(days=JOURS)).isoformat()
jusqu_a = aujourdhui.isoformat()

VARIANTES = [
    f"etatAdministratifEtablissement:A AND dateCreationEtablissement:[{depuis} TO {jusqu_a}]",
    f'etatAdministratifEtablissement:"A" AND dateCreationEtablissement:["{depuis}" TO "{jusqu_a}"]',
    f"dateCreationEtablissement:[{depuis} TO {jusqu_a}]",
    "etatAdministratifEtablissement:A",
]


def appel(q, debut):
    params = urllib.parse.urlencode({"q": q, "nombre": 1000, "debut": debut}, quote_via=urllib.parse.quote)
    req = urllib.request.Request(
        "https://api.insee.fr/api-sirene/3.11/siret?" + params,
        headers={"X-INSEE-Api-Key-Integration": KEY, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req) as rep:
        return json.load(rep)


# 1. On teste chaque écriture pour trouver celle que l'INSEE accepte
q_retenue = None
for q in VARIANTES:
    try:
        appel(q, 0)
        q_retenue = q
        print("Requête acceptée :", q)
        break
    except urllib.error.HTTPError as err:
        print("Refusée :", q, "->", err.code, err.read().decode("utf-8", "replace"))

if q_retenue is None:
    raise SystemExit("Aucune écriture n'a été acceptée par l'INSEE.")

# 2. On récupère les résultats avec la bonne écriture
resultats = []
debut = 0
while True:
    data = appel(q_retenue, debut)
    etabs = data.get("etablissements", [])
    for e in etabs:
        u = e.get("uniteLegale", {})
        a = e.get("adresseEtablissement", {})
        code = a.get("codeCommuneEtablissement", "")
        if not any(code.startswith(d) for d in DEPARTEMENTS):
            continue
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
    if len(etabs) < 1000 or debut >= 50000:
        break
    debut += 1000
    time.sleep(2)

resultats = [r for r in resultats if r["date"] >= depuis]
resultats.sort(key=lambda r: r["date"], reverse=True)
os.makedirs("docs", exist_ok=True)
with open("docs/nouveaux.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=0)
print(f"{len(resultats)} créations écrites dans docs/nouveaux.json")

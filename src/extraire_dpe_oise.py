"""Récupère les DPE de l'Oise (60) depuis l'API de l'ADEME, page par page."""
import time
from pathlib import Path
import pandas as pd
import requests

API = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant/lines"
CIBLE = Path("data/raw/dpe/dpe_oise.csv.gz")
COLONNES = [
    "numero_dpe", "date_etablissement_dpe", "numero_dpe_remplace",
    "etiquette_dpe", "etiquette_ges", "type_batiment",
    "surface_habitable_logement", "annee_construction", "periode_construction",
    "conso_5_usages_par_m2_ep", "type_energie_principale_chauffage",
    "identifiant_ban", "adresse_ban", "numero_voie_ban", "nom_rue_ban",
    "code_postal_ban", "code_insee_ban", "score_ban", "_geopoint",
]

params = {"qs": 'code_departement_ban:"60"', "select": ",".join(COLONNES), "size": 10000}
url, lignes = API, []

while url:
    reponse = requests.get(url, params=params, timeout=120)
    if reponse.status_code == 429:  # trop de requêtes : on attend puis on réessaie
        print("Limite de l'API atteinte, pause de 60 secondes...")
        time.sleep(60)
        continue
    reponse.raise_for_status()
    page = reponse.json()
    lignes.extend(page["results"])
    print(f"{len(lignes)} DPE récupérés sur environ {page.get('total', '158 581')}")    
    url, params = page.get("next"), None  # l'URL "next" contient déjà les filtres
    time.sleep(2)

CIBLE.parent.mkdir(parents=True, exist_ok=True)
pd.DataFrame(lignes).to_csv(CIBLE, index=False, compression="gzip")
print(f"Enregistré : {CIBLE}")
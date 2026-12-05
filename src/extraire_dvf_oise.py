"""Extrait les ventes de l'Oise (60) du fichier DVF national, par morceaux."""
from pathlib import Path
import pandas as pd

SOURCE = Path("data/raw/dvf/dvf_france_2021_2026.csv.gz")
CIBLE = Path("data/raw/dvf/dvf_oise.csv.gz")

morceaux = []
total = 0
for morceau in pd.read_csv(
    SOURCE,
    chunksize=500_000,
    dtype={"code_departement": str, "code_commune": str, "code_postal": str, "id_parcelle": str},
    low_memory=False,
):
    total += len(morceau)
    morceaux.append(morceau[morceau["code_departement"] == "60"])
    print(f"{total:,} lignes lues".replace(",", " "))

oise = pd.concat(morceaux, ignore_index=True)
oise.to_csv(CIBLE, index=False, compression="gzip")
print(f"Oise : {len(oise):,} lignes enregistrées dans {CIBLE}".replace(",", " "))
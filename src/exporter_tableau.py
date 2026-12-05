"""Exporte la vue v_ventes_dpe en CSV pour Tableau Public."""
from pathlib import Path

import pandas as pd

from connexion import moteur

SORTIE = Path("data/tableau")
SORTIE.mkdir(parents=True, exist_ok=True)

ventes = pd.read_sql("SELECT * FROM v_ventes_dpe", moteur())
ventes.to_csv(SORTIE / "ventes_dpe_oise.csv", index=False, encoding="utf-8")
print(f"{len(ventes)} ventes exportées, dont {ventes['etiquette_dpe'].notna().sum()} avec un DPE")
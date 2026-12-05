"""Charge les ventes de maisons de l'Oise et leurs DPE dans PostgreSQL (base dvf_dpe_oise)."""
import os
from getpass import getpass
from pathlib import Path

import pandas as pd
from sqlalchemy import URL, create_engine, text

DOSSIER = Path("data/processed")

# Mot de passe : variable d'environnement si elle existe, sinon saisie masquée
mot_de_passe = os.environ.get("PGPASSWORD") or getpass("Mot de passe PostgreSQL : ")
moteur = create_engine(URL.create(
    "postgresql+psycopg", username="postgres", password=mot_de_passe,
    host="localhost", port=5432, database="dvf_dpe_oise",
))

ventes = pd.read_parquet(DOSSIER / "ventes_maisons_propres.parquet")
jointure = pd.read_parquet(DOSSIER / "ventes_maisons_dpe.parquet")
assert ventes["id_mutation"].is_unique, "Plusieurs lignes pour une même vente"

colonnes_ventes = [c for c in [
    "id_mutation", "date_mutation", "valeur_fonciere", "code_commune", "nom_commune",
    "surface_reelle_bati", "nombre_pieces_principales", "surface_terrain",
    "latitude", "longitude",
] if c in ventes.columns]
colonnes_dpe = [
    "id_mutation", "numero_dpe", "etiquette_dpe", "etiquette_ges", "date_etablissement_dpe",
    "surface_habitable_logement", "annee_construction", "periode_construction",
    "type_energie_principale_chauffage", "conso_5_usages_par_m2_ep",
    "score_ban", "distance_m", "ecart_surface",
]
ventes = ventes[colonnes_ventes].copy()
ventes["date_mutation"] = pd.to_datetime(ventes["date_mutation"]).dt.date
dpe = jointure[colonnes_dpe].copy()
dpe["date_etablissement_dpe"] = pd.to_datetime(dpe["date_etablissement_dpe"]).dt.date

# Recréer les tables à chaque lancement
with moteur.begin() as cx:
    cx.execute(text("DROP TABLE IF EXISTS dpe, ventes"))
ventes.to_sql("ventes", moteur, index=False)
dpe.to_sql("dpe", moteur, index=False)

# Clés et index
with moteur.begin() as cx:
    cx.execute(text("ALTER TABLE ventes ADD PRIMARY KEY (id_mutation)"))
    cx.execute(text("ALTER TABLE dpe ADD PRIMARY KEY (id_mutation)"))
    cx.execute(text("ALTER TABLE dpe ADD FOREIGN KEY (id_mutation) REFERENCES ventes (id_mutation)"))
    cx.execute(text("CREATE INDEX ON ventes (code_commune)"))
    cx.execute(text("CREATE INDEX ON dpe (etiquette_dpe)"))
    for table in ("ventes", "dpe"):
        n = cx.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
        print(f"Table {table} : {n} lignes")
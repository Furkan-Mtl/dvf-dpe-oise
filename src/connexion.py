"""Connexion à la base PostgreSQL dvf_dpe_oise."""
import os
from getpass import getpass

from sqlalchemy import URL, create_engine


def moteur():
    mot_de_passe = os.environ.get("PGPASSWORD") or getpass("Mot de passe PostgreSQL : ")
    return create_engine(URL.create(
        "postgresql+psycopg", username="postgres", password=mot_de_passe,
        host="localhost", port=5432, database="dvf_dpe_oise",
    ))
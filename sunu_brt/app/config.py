import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    DB = dict(host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT") or 3306),
              database=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
              password=os.getenv("DB_PASSWORD", ""))
    SESSION_COOKIE_SAMESITE = "Lax"
    MAX_ECHECS, MINUTES_VERROU, MDP_MIN = 5, 15, 10
    # Barème fictif des amendes (FCFA), à remplacer
    BAREME = {"SANS_TITRE": 10000, "TITRE_NON_VALABLE": 6000, "NON_VALIDE": 3000}

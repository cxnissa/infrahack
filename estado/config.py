"""Umbrales y rutas (contrato §7)."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

# Umbrales
SILENCIO_AMARILLA_MIN = 5
SILENCIO_ROJA_MIN = 8
PEDIDO_ROJA_MIN = 5
EVAC_UMBRAL_M = 200
CONFIANZA_MIN = 0.6
EVAC_REAPARECE_M = 100  # una evacuación descartada reaparece si el fuego se acerca esto o más

# Rutas
DATA_DIR = RAIZ / "data"
LUGARES_PATH = DATA_DIR / "lugares.json"
WEB_DIR = RAIZ / "web"
AUDIO_DIR = RAIZ / "audio"
DB_PATH = RAIZ / "canal0.db"

# Servidor
PORT = int(os.getenv("PORT", "8000"))

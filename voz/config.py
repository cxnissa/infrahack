"""Lee .env una sola vez. Todo lo configurable (keys, endpoints, modelos) pasa por aquí."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_STT_MODEL = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v2")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")
ELEVENLABS_TTS_MODEL = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_flash_v2_5")

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM2_BASE_URL = os.getenv("LLM2_BASE_URL", "")
LLM2_API_KEY = os.getenv("LLM2_API_KEY", "")
LLM2_MODEL = os.getenv("LLM2_MODEL", "")

PLAN_B_TEXTO = os.getenv("PLAN_B_TEXTO", "0") == "1"

DATA = RAIZ / "data"
AUDIO = RAIZ / "audio"

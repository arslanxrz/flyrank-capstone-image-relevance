import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

DATABASE_URL = os.getenv("DATABASE_URL")

MAX_CALLS = int(os.getenv("MAX_CALLS" , "100"))

CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD" , "0.6"))

GEMINI_VISION_MODEL = os.getenv("GEMINI_VISION_MODEL" , "")

PRICE_PER_1M_INPUT = float(os.getenv("PRICE_PER_1M_INPUT", "0"))

PRICE_PER_1M_OUTPUT = float(os.getenv("PRICE_PER_1M_OUTPUT", "0"))

CALL_DELAY_SECONDS = float(os.getenv("CALL_DELAY_SECONDS", "4"))

IMAGES_DIR = Path(__file__).resolve().parent.parent / "data" / "images"

SIM_THRESHOLD = float(os.getenv("SIM_THRESHOLD" , "0.60"))

GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "")

EMBED_BATCH_SIZE = int(os.getenv("EMBED_BATCH_SIZE", "1"))

EMBED_DELAY_SECONDS = float(os.getenv("EMBED_DELAY_SECONDS", "1"))

GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL") or GEMINI_VISION_MODEL
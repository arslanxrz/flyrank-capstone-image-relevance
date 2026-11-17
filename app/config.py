import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

DATABASE_URL = os.getenv("DATABASE_URL")

MAX_CALLS = int(os.getenv("MAX_CALLS" , "100"))

CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD" , "0.6"))

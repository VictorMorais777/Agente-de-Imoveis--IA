import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GEMINI_MODEL = "gemini-3.5-flash-lite"

DB_PATH = os.getenv("DB_PATH", "agente_imoveis.db")

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN não definido. Configure o arquivo .env")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY não definido. Configure o arquivo .env")

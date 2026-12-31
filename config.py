import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

TESTS_DIR = ROOT / "tests"
OUTPUT_DIR = ROOT / "output"
DB_PATH = ROOT / os.getenv("DB_PATH", "data/app.db")
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"


def get_llm():
    from crewai import LLM

    key = os.getenv("GEMINI_API_KEY")
    if not key or key == "your-key-here":
        raise SystemExit("Set GEMINI_API_KEY in .env (see .env.example).")
    return LLM(model=os.getenv("MODEL", "gemini/gemini-3.5-flash-lite"), api_key=key)

"""Who is on the desk, and which model each trader uses."""

import os

from dotenv import load_dotenv

load_dotenv(override=True)

DEFAULT_MODEL = os.getenv("CRYPTO_MODEL", "gpt-5.4-mini")

TRADERS = [
    {"name": "Holly", "lastname": "HODL"},
    {"name": "Momo", "lastname": "Momentum"},
    {"name": "Cass", "lastname": "Contrarian"},
    {"name": "Dex", "lastname": "Narratives"},
]
for trader in TRADERS:
    # Override per trader with e.g. CRYPTO_MODEL_HOLLY; "provider/model" names go via OpenRouter.
    trader["model_name"] = os.getenv(f"CRYPTO_MODEL_{trader['name'].upper()}", DEFAULT_MODEL)

NAMES = [t["name"] for t in TRADERS]

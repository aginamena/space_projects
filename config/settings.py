import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
USERNAME = os.getenv("EODMS_USERNAME", "").strip()
PASSWORD = os.getenv("EODMS_PASSWORD", "")
ENVIRONMENT = os.getenv("EODMS_ENVIRONMENT", "prod").strip().lower()
DEFAULT_COLLECTION = os.getenv("DEFAULT_COLLECTION", "RCMImageProducts")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", "data/platform.db"))
DOWNLOAD_DIRECTORY = Path(os.getenv("DOWNLOAD_DIRECTORY", "data/downloads"))
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = ROOT / DATABASE_PATH
if not DOWNLOAD_DIRECTORY.is_absolute():
    DOWNLOAD_DIRECTORY = ROOT / DOWNLOAD_DIRECTORY
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)
(ROOT / "logs").mkdir(exist_ok=True)

def validate_config():
    if ENVIRONMENT not in ("prod", "staging"):
        raise ValueError("EODMS_ENVIRONMENT must be prod or staging.")
    if not USERNAME or not PASSWORD:
        raise ValueError("Set EODMS_USERNAME and EODMS_PASSWORD in .env.")

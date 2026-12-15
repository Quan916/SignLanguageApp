import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BACKEND_DIR.parent
FRONTEND_DIR = PROJECT_DIR / "frontend"
DATA_DIR = PROJECT_DIR / "data"

def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path, override=False)
        return
    except ImportError:
        pass

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

_load_env_file(BACKEND_DIR / ".env")

MODEL_PATH = Path(os.environ.get("MODEL_PATH", PROJECT_DIR / "models" / "sign_language_cnn_model.keras"))

LABELS = [chr(c + 65) for c in range(25) if c != 9]
LABEL_ID_TO_LETTER = {idx: chr(idx + 65) for idx in range(25) if idx != 9}

IMG_SIZE = 28
TOP_K = 3
LOW_CONFIDENCE = 0.60
PREVIEW_SCALE = 8

_raw_cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH", "").strip()
_default_cred_path = BACKEND_DIR / "firebase-service-account.json"
if _raw_cred_path:
    _cred_candidate = Path(_raw_cred_path)
    if not _cred_candidate.is_absolute():
        _cred_candidate = BACKEND_DIR / _cred_candidate
    FIREBASE_CREDENTIALS_PATH = str(_cred_candidate)
elif _default_cred_path.exists():
    FIREBASE_CREDENTIALS_PATH = str(_default_cred_path)
else:
    FIREBASE_CREDENTIALS_PATH = ""

FIRESTORE_PROJECT_ID = os.environ.get("FIRESTORE_PROJECT_ID", "").strip()
FIRESTORE_DATABASE_ID = os.environ.get("FIRESTORE_DATABASE_ID", "(default)").strip() or "(default)"
FIRESTORE_EMULATOR_HOST = os.environ.get("FIRESTORE_EMULATOR_HOST", "").strip()
DB_TIMEOUT_SEC = float(os.environ.get("DB_TIMEOUT_SEC", 3.0))

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", 5000))
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", 5))

CORS_ORIGINS = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500").split(",")
    if o.strip()
]

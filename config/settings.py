"""
Configuración centralizada del proyecto.
Carga variables de entorno desde .env y expone settings como constantes.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Cargar .env desde la raíz del proyecto
PROJECT_ROOT = Path(__file__).parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# ============================================
# Google Sheets
# ============================================
GOOGLE_SPREADSHEET_ID = os.getenv("GOOGLE_SPREADSHEET_ID", "")
GOOGLE_SERVICE_ACCOUNT_FILE = os.getenv(
    "GOOGLE_SERVICE_ACCOUNT_FILE",
    str(PROJECT_ROOT / "credentials" / "service-account.json"),
)
SHEET_INPUT = os.getenv("SHEET_INPUT", "videos-analizar")
SHEET_OUTPUT = os.getenv("SHEET_OUTPUT", "resultados-podcast")

# Columnas esperadas en la hoja de entrada
INPUT_COLUMNS = ["Titulo", "Link", "Sobre"]

# ============================================
# Gemini API
# ============================================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

# ============================================
# Anthropic API (Claude)
# ============================================
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")

# ============================================
# Directorios de datos
# ============================================
AUDIO_DIR = Path(os.getenv("AUDIO_DIR", str(PROJECT_ROOT / "data" / "audio")))
ANALYSIS_DIR = Path(os.getenv("ANALYSIS_DIR", str(PROJECT_ROOT / "data" / "analysis")))

# Asegurar que existan
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)

# ============================================
# Configuración general
# ============================================
OUTPUT_LANGUAGE = os.getenv("OUTPUT_LANGUAGE", "es")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Tamaño máximo de audio para Gemini (en bytes) - 2GB límite de la API
MAX_AUDIO_SIZE_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB

# Retry para rate limiting (error 429)
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
RETRY_BASE_DELAY = int(os.getenv("RETRY_BASE_DELAY", "60"))  # segundos

# ============================================
# Validación
# ============================================


def validate_config() -> list[str]:
    """Valida que las configuraciones críticas estén presentes.
    Retorna lista de errores encontrados.
    """
    errors = []

    if not GOOGLE_SPREADSHEET_ID:
        errors.append("GOOGLE_SPREADSHEET_ID no configurado en .env")

    if not Path(GOOGLE_SERVICE_ACCOUNT_FILE).exists():
        errors.append(
            f"Archivo de Service Account no encontrado: {GOOGLE_SERVICE_ACCOUNT_FILE}"
        )

    if not GEMINI_API_KEY:
        errors.append("GEMINI_API_KEY no configurado en .env")

    if not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY no configurado en .env")

    return errors

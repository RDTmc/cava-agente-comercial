"""
Configuración central del proyecto CAVA Agente Comercial.

Todas las claves API, modelos LLM y umbrales de negocio viven aquí.
Sin "números mágicos" sueltos por el código.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "cava.duckdb"

# ---------------------------------------------------------------------------
# API Keys
# ---------------------------------------------------------------------------
# OpenRouter (proveedor primario de LLM)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# Google Gemini (proveedor secundario, para evaluación comparativa)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# Gmail (envío real de correos a prospectos/leads/clientes)
# Cuenta de ejemplo: estudio.cava.cl@gmail.com
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

# Modo test: si es True usa MockLLM, si es False usa LLM real
CAVA_TEST_MODE = os.getenv("CAVA_TEST_MODE", "true").lower() == "true"

# ---------------------------------------------------------------------------
# Modelos por rol (OpenRouter)
# ---------------------------------------------------------------------------
# Modelo LLM estándar para todos los roles (según decisión del usuario, 01-dic-2026)
# nvidia/nemotron-3.5-super-vl:free — usado en producción durante 2+ meses, más fiable
MODELO_LLM_POR_DEFECTO = os.getenv("MODELO_LLM_POR_DEFECTO", "nvidia/nemotron-3.5-super-vl:free")

def _get_env_or_default(key: str, default: str) -> str:
    """Obtiene variable de entorno; si está vacía o no existe, usa el default."""
    valor = os.getenv(key, "")
    return valor if valor else default


MODEL_ORQUESTADOR = _get_env_or_default("MODEL_ORQUESTADOR", MODELO_LLM_POR_DEFECTO)
MODEL_INVESTIGADOR = _get_env_or_default("MODEL_INVESTIGADOR", "z-ai/glm-5.3-flash")
MODEL_DIRECTOR = _get_env_or_default("MODEL_DIRECTOR", MODELO_LLM_POR_DEFECTO)
MODEL_REDACTOR = _get_env_or_default("MODEL_REDACTOR", "qwen/qwen3.7-flash")
MODEL_LIGERO = _get_env_or_default("MODEL_LIGERO", "nvidia/nemotron-3.5-lightning:free")

# Modelo Gemini (opcional, para evaluación comparativa)
MODEL_GEMINI = os.getenv("MODEL_GEMINI", "gemini-3.5-flash-lite")

# ---------------------------------------------------------------------------
# Umbrales de negocio (centralizados)
# ---------------------------------------------------------------------------
# Score de calidad mínimo para considerar un lead prioritario
SCORE_PRIORIDAD_ALTA = 70
SCORE_PRIORIDAD_MEDIA = 40

# Descuentos máximos
MAX_DESCUENTO_SIN_APROBACION = 10  # porcentaje
MAX_DESCUENTO_CON_APROBACION = 25  # porcentaje

# Cuotas máximas
MAX_CUOTAS_SIN_APROBACION = 6

# Valor umbral para oportunidad de alto valor (en pesos COP)
UMBRAL_ALTO_VALOR = 50_000_000

# Días de inactividad para considerar lead frío
DIAS_LEAD_FRIO = 30

# ---------------------------------------------------------------------------
# Configuración de reintentos y timeouts para LLM
# ---------------------------------------------------------------------------
LLM_TIMEOUT = 60  # segundos
LLM_MAX_RETRIES = 3
LLM_TEMPERATURE = 0.1
LLM_MAX_TOKENS = 4000

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def get_model_for_role(role: str, use_gemini: bool = False) -> str:
    """
    Retorna el nombre del modelo para un rol dado.

    Args:
        role: 'orquestador', 'investigador', 'director_comercial', 'redactor', 'ligero'
        use_gemini: si True, retorna el modelo Gemini en lugar de OpenRouter

    Returns:
        Nombre del modelo como string.
    """
    if use_gemini:
        return MODEL_GEMINI

    model_map = {
        "orquestador": MODEL_ORQUESTADOR,
        "investigador": MODEL_INVESTIGADOR,
        "director_comercial": MODEL_DIRECTOR,
        "redactor": MODEL_REDACTOR,
        "ligero": MODEL_LIGERO,
    }
    return model_map.get(role, MODEL_LIGERO)


def validate_api_keys() -> dict:
    """
    Valida qué API keys están disponibles.

    Returns:
        Dict con 'openrouter' y 'gemini' como booleanos.
    """
    return {
        "openrouter": bool(OPENROUTER_API_KEY),
        "gemini": bool(GOOGLE_API_KEY),
    }


def is_llm_real_enabled() -> bool:
    """
    Retorna True si el LLM real está habilitado (CAVA_TEST_MODE=False
    y al menos una API key disponible).
    """
    if CAVA_TEST_MODE:
        return False
    keys = validate_api_keys()
    return keys["openrouter"] or keys["gemini"]

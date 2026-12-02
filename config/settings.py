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
# Nota (02-dic-2026): se cambió el orquestador de nvidia/nemotron-3.5-super-vl:free
# a z-ai/glm-5.3-flash tras medir latencia: p50 ~1.5s vs ~4.6s y picos de 27s.
# Todos los roles pueden sobreescribirse por variable de entorno.
MODELO_LLM_POR_DEFECTO = os.getenv("MODELO_LLM_POR_DEFECTO", "z-ai/glm-5.3-flash")

def _get_env_or_default(key: str, default: str) -> str:
    """Obtiene variable de entorno; si está vacía o no existe, usa el default."""
    valor = os.getenv(key, "")
    return valor if valor else default


MODEL_ORQUESTADOR = _get_env_or_default("MODEL_ORQUESTADOR", "z-ai/glm-5.3-flash")
MODEL_INVESTIGADOR = _get_env_or_default("MODEL_INVESTIGADOR", "z-ai/glm-5.3-flash")
MODEL_DIRECTOR = _get_env_or_default("MODEL_DIRECTOR", "z-ai/glm-5.3-flash")
MODEL_REDACTOR = _get_env_or_default("MODEL_REDACTOR", "z-ai/glm-5.3-flash")
MODEL_LIGERO = _get_env_or_default("MODEL_LIGERO", "z-ai/glm-5.3-flash")

# Modelo de respaldo ante timeout/error/vacío (rápido y fiable)
MODEL_FALLBACK = _get_env_or_default("MODEL_FALLBACK", "z-ai/glm-5.3-flash")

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
# Presupuesto de tiempo por rol: acota la latencia de cola. Si el proveedor
# primario excede el timeout, se reintenta con MODEL_FALLBACK.
LLM_TIMEOUTS = {
    "orquestador": 15,        # respuestas conversacionales cortas
    "investigador": 20,
    "director_comercial": 20,
    "redactor": 40,           # propuestas/emails largos
    "ligero": 12,
}
LLM_TIMEOUT = 20             # default para roles no listados

# Techo de tokens de salida por rol (incluye tokens de razonamiento).
LLM_MAX_TOKENS_POR_ROL = {
    "orquestador": 1200,
    "investigador": 1600,
    "director_comercial": 1600,
    "redactor": 2500,
    "ligero": 800,
}
LLM_MAX_TOKENS = 1600        # default para roles no listados

LLM_MAX_RETRIES = 2
LLM_BACKOFF_BASE = 0.5       # segundos: 0.5s, 1s, ...
LLM_TEMPERATURE = 0.1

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

"""
Script de verificación de conexión a proveedores LLM.

Verifica que OpenRouter y/o Google Gemini respondan correctamente antes
de iniciar el agente CAVA con modo producción (CAVA_TEST_MODE=false).

Uso:
    python scripts/verify_llm.py

Salida esperada:
    [1/3] Consultando OpenRouter (nvidia/nemotron-3.5-lightning:free)...
    Hola desde OpenRouter
    [1/3] Consultando Google Gemini (gemini-3.5-flash-lite)...
    Hola desde Gemini
"""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

# Asegurar que se puede importar config desde la raíz del proyecto
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from config.settings import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    GOOGLE_API_KEY,
    MODEL_ORQUESTADOR,
    MODEL_GEMINI,
    LLM_TIMEOUT,
    LLM_MAX_RETRIES,
)

# Carga las variables del archivo .env al entorno del proceso
load_dotenv()

INTENTOS = LLM_MAX_RETRIES
ESPERA_ENTRE_INTENTOS = 5  # segundos


def verificar_openrouter() -> bool:
    """Verifica que OpenRouter responda con el modelo del orquestador."""
    if not OPENROUTER_API_KEY:
        print("  -> SALTADO: OPENROUTER_API_KEY no configurada en .env")
        return False

    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        print("  -> ERROR: langchain_openai no instalado. Ejecuta: pip install langchain-openai")
        return False

    llm = ChatOpenAI(
        model=MODEL_ORQUESTADOR,
        api_key=OPENROUTER_API_KEY,
        base_url=OPENROUTER_BASE_URL,
        temperature=0.1,
        max_tokens=100,
        timeout=LLM_TIMEOUT,
        max_retries=0,  # desactiva backoff silencioso del SDK
    )

    for intento in range(1, INTENTOS + 1):
        print(f"  [{intento}/{INTENTOS}] Consultando OpenRouter ({MODEL_ORQUESTADOR})...", flush=True)
        try:
            respuesta = llm.invoke("Responde solo: 'Hola desde OpenRouter'")
            texto = getattr(respuesta, "content", str(respuesta))
            print(f"    {texto}", flush=True)
            return True
        except Exception as exc:
            print(f"    -> {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            if intento == INTENTOS:
                print("  -> FALLO: OpenRouter no respondio tras 3 intentos.", flush=True)
                return False
            time.sleep(ESPERA_ENTRE_INTENTOS)

    return False


def verificar_gemini() -> bool:
    """Verifica que Google Gemini responda con el modelo flash-lite."""
    if not GOOGLE_API_KEY:
        print("  -> SALTADO: GOOGLE_API_KEY no configurada en .env")
        return False

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError:
        print("  -> ERROR: langchain_google_genai no instalado. Ejecuta: pip install langchain-google-genai")
        return False

    llm = ChatGoogleGenerativeAI(
        model=MODEL_GEMINI,
        google_api_key=GOOGLE_API_KEY,
        temperature=0.1,
        max_output_tokens=100,
        timeout=LLM_TIMEOUT,
    )

    for intento in range(1, INTENTOS + 1):
        print(f"  [{intento}/{INTENTOS}] Consultando Google Gemini ({MODEL_GEMINI})...", flush=True)
        try:
            respuesta = llm.invoke("Responde solo: 'Hola desde Gemini'")
            texto = getattr(respuesta, "content", str(respuesta))
            print(f"    {texto}", flush=True)
            return True
        except Exception as exc:
            print(f"    -> {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            if intento == INTENTOS:
                print("  -> FALLO: Google Gemini no respondio tras 3 intentos.", flush=True)
                return False
            time.sleep(ESPERA_ENTRE_INTENTOS)

    return False


def main() -> None:
    """Punto de entrada del script."""
    print("=" * 60)
    print("  Verificacion de proveedores LLM para CAVA Agente Comercial")
    print("=" * 60)
    print()

    # Verificar configuración
    print("Configuracion:")
    print(f"  - CAVA_TEST_MODE: {os.getenv('CAVA_TEST_MODE', 'true')}")
    print(f"  - OPENROUTER_API_KEY: {'configurada' if OPENROUTER_API_KEY else 'NO configurada'}")
    print(f"  - GOOGLE_API_KEY: {'configurada' if GOOGLE_API_KEY else 'NO configurada'}")
    print()

    ok_openrouter = verificar_openrouter()
    print()
    ok_gemini = verificar_gemini()
    print()

    print("=" * 60)
    if ok_openrouter or ok_gemini:
        print("  Resultado: AL MENOS UN PROVEEDOR LLM RESPONDE CORRECTAMENTE")
        print("  Puedes proceder con CAVA_TEST_MODE=false")
    else:
        print("  Resultado: NINGUN PROVEEDOR LLM RESPONDE")
        print("  Revisa tus API keys en .env y tu conexión a internet")
    print("=" * 60)

    # Código de salida: 0 si al menos uno funciona, 1 si ninguno
    sys.exit(0 if (ok_openrouter or ok_gemini) else 1)


if __name__ == "__main__":
    main()

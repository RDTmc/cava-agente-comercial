"""
Observabilidad y trazabilidad de agentes CAVA.

Implementa el estándar de observabilidad definido en:
- docs/observabilidad_plan_fase3.md (síntesis de observabilidad-guia.netlify.app y trazabilidad-agente-ia.netlify.app)

Estándares aplicados:
- OpenTelemetry + OpenInference (atributos semánticos para spans de IA)
- Logging estructurado en JSON (RFC 8259) a archivo
- Modelo jerárquico: Session ID → Trace ID → Span ID con parent_span_id
- Tipos de span: AGENT, LLM, TOOL
- Circuit breaker: max_iteraciones <= 3 por tool
"""

import logging
import time
import uuid
import json
import os
import threading
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

# ---- Configuración de logging estructurado a archivo ----
_LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")
os.makedirs(_LOG_DIR, exist_ok=True)
_LOG_FILE = os.path.join(_LOG_DIR, "agente.log")

# Lock intra-proceso; la escritura se hace en una sola llamada os.write con
# O_APPEND para evitar líneas entrecortadas cuando varios procesos (servidor
# Streamlit + scripts E2E) escriben al mismo archivo.
_LOG_LOCK = threading.Lock()


def _append_json_line(linea: str) -> None:
    """Escribir una línea JSON de forma atómica (append de un solo syscall)."""
    data = (linea + "\n").encode("utf-8")
    with _LOG_LOCK:
        try:
            fd = os.open(_LOG_FILE, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
            try:
                os.write(fd, data)
            finally:
                os.close(fd)
        except Exception:
            # No romper la ejecución del agente por un fallo de logging
            pass


logger = logging.getLogger("cava.observability")


def generar_trace_id() -> str:
    """Generar identificador de traza por turno de usuario."""
    return f"tr_{uuid.uuid4().hex[:12]}"


def generar_span_id() -> str:
    """Generar identificador de span para una operación atómica."""
    return f"sp_{uuid.uuid4().hex[:8]}"


def generar_session_id() -> str:
    """Generar identificador de sesión para una conversación completa."""
    return f"sess_{uuid.uuid4().hex[:12]}"


def _ts() -> str:
    """Timestamp ISO 8601 en UTC."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def log_evento(
    trace_id: str,
    span_id: str,
    parent_span_id: Optional[str],
    span_kind: str,  # "AGENT" | "LLM" | "TOOL" | "RETRIEVER"
    nombre: str,
    duracion_ms: float,
    atributos: Dict[str, Any],
    exito: bool = True,
    error: Optional[str] = None,
) -> None:
    """Emitir un evento de traza estructurado en JSON a logs/agente.log.

    Sigue las convenciones OpenInference para atributos semánticos.
    """
    evento = {
        "timestamp": _ts(),
        "trace_id": trace_id,
        "span_id": span_id,
        "parent_span_id": parent_span_id,
        "openinference.span.kind": span_kind,
        "nombre": nombre,
        "duracion_ms": round(duracion_ms, 2),
        "exito": exito,
        "atributos": atributos,
    }
    if error:
        evento["error"] = error
    _append_json_line(json.dumps(evento, ensure_ascii=False, default=str))


class ObservabilityCollector:
    """Acumulador de métricas de sesión para observabilidad."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.tokens_entrada_total = 0
        self.tokens_salida_total = 0
        self.latencia_total_ms = 0.0
        self.llamadas_llm = 0
        self.llamadas_tool = 0
        self.errores = 0
        self.trace_ids: List[str] = []

    def registrar_llm(self, tokens_entrada: int, tokens_salida: int, latencia_ms: float, exito: bool):
        self.tokens_entrada_total += tokens_entrada
        self.tokens_salida_total += tokens_salida
        self.latencia_total_ms += latencia_ms
        self.llamadas_llm += 1
        if not exito:
            self.errores += 1

    def registrar_tool(self, exito: bool):
        self.llamadas_tool += 1
        if not exito:
            self.errores += 1

    def registrar_trace(self, trace_id: str):
        if trace_id not in self.trace_ids:
            self.trace_ids.append(trace_id)

    def resumen(self) -> Dict[str, Any]:
        ratio = (
            round(self.tokens_entrada_total / self.tokens_salida_total, 2)
            if self.tokens_salida_total > 0
            else None
        )
        return {
            "session_id": self.session_id,
            "tokens_entrada_total": self.tokens_entrada_total,
            "tokens_salida_total": self.tokens_salida_total,
            "ratio_input_output": ratio,
            "latencia_total_ms": round(self.latencia_total_ms, 2),
            "llamadas_llm": self.llamadas_llm,
            "llamadas_tool": self.llamadas_tool,
            "errores": self.errores,
            "trace_ids": self.trace_ids,
        }

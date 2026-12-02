"""Utilidades comunes de evaluación para las suites de CAVA.

Centraliza normalización de texto, similitud y métricas de retrieval para que
`evaluar_bateria.py` y `evaluar_golden.py` compartan la misma lógica.
"""

import json
import os
import re
from typing import Dict, List, Optional


_LOG_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", "agente.log"
)


def norm(texto: str) -> str:
    """Normaliza texto para comparación: minúsculas, sin puntuación, espacios."""
    texto = (texto or "").lower()
    texto = re.sub(r"[^\wáéíóúñü ]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def jaccard(a: str, b: str) -> float:
    """Similitud de Jaccard por palabras entre dos textos."""
    sa, sb = set(norm(a).split()), set(norm(b).split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def contiene(respuesta: str, aguja: str) -> bool:
    """True si `aguja` aparece en `respuesta` (comparación normalizada)."""
    return norm(aguja) in norm(respuesta)


# ---------------------------------------------------------------------------
# Métricas de retrieval (RAG Triad)
# ---------------------------------------------------------------------------

def precision_at_k(recuperados: List[int], esperados: List[int]) -> Optional[float]:
    """Proporción de documentos recuperados que eran relevantes."""
    if not recuperados:
        return 0.0 if esperados else None
    if not esperados:
        return None
    rel = len(set(recuperados) & set(esperados))
    return rel / len(recuperados)


def recall_at_k(recuperados: List[int], esperados: List[int]) -> Optional[float]:
    """Proporción de documentos relevantes que fueron recuperados."""
    if not esperados:
        return None
    rel = len(set(recuperados) & set(esperados))
    return rel / len(esperados)


def reciprocal_rank(recuperados: List[int], esperados: List[int]) -> Optional[float]:
    """1 / posición del primer documento relevante (0 si no aparece)."""
    if not esperados:
        return None
    for i, doc_id in enumerate(recuperados, 1):
        if doc_id in esperados:
            return 1.0 / i
    return 0.0


# ---------------------------------------------------------------------------
# Lectura de spans desde el log estructurado
# ---------------------------------------------------------------------------

def leer_spans(trace_id: str) -> List[Dict]:
    """Leer del log todos los eventos de un trace (best-effort)."""
    if not trace_id or not os.path.exists(_LOG_FILE):
        return []
    spans = []
    with open(_LOG_FILE, encoding="utf-8", errors="replace") as fh:
        for linea in fh:
            try:
                ev = json.loads(linea)
            except Exception:
                continue
            if ev.get("trace_id") == trace_id:
                spans.append(ev)
    return spans


def doc_ids_de_trace(trace_id: str) -> List[int]:
    """IDs de documentos recuperados, tomados del span RETRIEVER."""
    for ev in leer_spans(trace_id):
        if ev.get("openinference.span.kind") == "RETRIEVER":
            return list((ev.get("atributos") or {}).get("retrieval.doc_ids") or [])
    return []


def tools_de_trace(trace_id: str) -> Dict[str, Dict]:
    """Herramientas invocadas y sus argumentos, desde los spans TOOL."""
    tools: Dict[str, Dict] = {}
    for ev in leer_spans(trace_id):
        if ev.get("openinference.span.kind") != "TOOL":
            continue
        attrs = ev.get("atributos") or {}
        nombre = attrs.get("tool.name") or (ev.get("nombre") or "").replace("tool.", "")
        if nombre:
            tools.setdefault(nombre, {}).update(attrs.get("tool.argumentos") or {})
    return tools

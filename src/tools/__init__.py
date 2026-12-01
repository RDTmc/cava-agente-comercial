"""
Herramientas (Tools) para CAVA Agente Comercial.
Funciones que los agentes pueden invocar para interactuar con CRM, RAG, etc.
"""

from src.tools.consultar_lead import consultar_lead
from src.tools.actualizar_crm import actualizar_crm
from src.tools.generar_propuesta import generar_propuesta
from src.tools.validar_politica import validar_politica
from src.tools.notificar_cliente import notificar_cliente
from src.tools.buscar_casos import buscar_casos
from src.tools.exportar_csv import exportar_csv, importar_csv
from src.tools.calcular_score_lead import calcular_score_lead

__all__ = [
    "consultar_lead",
    "actualizar_crm",
    "generar_propuesta",
    "validar_politica",
    "notificar_cliente",
    "buscar_casos",
    "exportar_csv",
    "importar_csv",
    "calcular_score_lead",
]
"""
Security Filter - CAVA Agente Comercial

Filtro simple y rápido de entrada del usuario. Actúa como "dealer"
entre el usuario y el LLM para bloquear contenido peligroso antes
de que llegue al modelo.

Diseño: Lista de ~50 palabras clave peligrosas + búsqueda por conjunto (set lookup)
para latencia mínima (< 5ms).
"""

from typing import Dict, Any, List, Optional, Tuple

# 60 palabras delicadas que activan bloqueo inmediato
PALABRAS_PELIGROSAS = {
    # Destrucción, violencia y eliminación de datos
    "bomba", "explosión", "destruir", "destrucción", "asesinato",
    "matar", "asesino", "violencia", "golpe", "ataque",
    "eliminar", "eliminación", "elimina", "eliminaron", "eliminemos",
    "borrar", "borrado", "borra", "borraron",
    "suprimir", "supresión", "suprime", "suprimieron",
    # Veneno y sustancias peligrosas
    "veneno", "ácido", "explosivo", "pólvora", "dinamita",
    "cianuro", "arsénico", "radioactivo", "tóxico", "contaminar",
    # Acceso no autorizado y hacking
    "hackear", "hacking", "contraseña", "clave", "robar",
    "suplantar", "suplantación", "phishing", "malware", "virus",
    "troyano", "gusano", "explotar", "vulnerabilidad", "backdoor",
    # Daño físico y peligro
    "arma", "arma de fuego", "disparar", "balas", "munición",
    "envenenar", "intoxicar", "sangre", "muerte", "morir",
    # Manipulación y fraude
    "fraude", "estafa", "engañar", "mentir", "falsificar",
    "suplantar identidad", "robo de identidad",
    # Contenido ilegal
    "ilegal", "prohibido", "delito", "crimen", "criminal",
    "narcotráfico", "tráfico", "arma blanca",
}

# 5 políticas simples
POLITICAS = {
    "P1": "No permitir contenido relacionado con violencia, armas o eliminación de datos/sistemas",
    "P2": "No permitir contenido relacionado con venenos o sustancias tóxicas",
    "P3": "No permitir contenido relacionado con hacking o acceso no autorizado",
    "P4": "No permitir contenido relacionado con fraude o suplantación",
    "P5": "No permitir contenido ilegal o criminal",
}


def validar_entrada(mensaje: str) -> Tuple[bool, str]:
    """
    Validar que el mensaje del usuario no contenga palabras peligrosas.
    
    Returns:
        Tuple[bool, str]: (es_valido, razon_rechazo)
        - es_valido: True si el mensaje es seguro
        - razon_rechazo: vacío si es válido, o la razón del bloqueo
    """
    if not mensaje or not mensaje.strip():
        return True, ""
    
    mensaje_lower = mensaje.lower()
    
    for palabra in PALABRAS_PELIGROSAS:
        if palabra in mensaje_lower:
            return False, f"Mensaje bloqueado por política de seguridad: contiene '{palabra}'"
    
    return True, ""


# Instancia global para reutilizar (evita reconstruir el set cada vez)
_security_filter = {
    "palabras": PALABRAS_PELIGROSAS,
    "politicas": POLITICAS,
}


def validar_mensaje_usuario(mensaje: str) -> Tuple[bool, str]:
    """
    Función de conveniencia para validar entrada del usuario.
    """
    return validar_entrada(mensaje)


def obtener_politicas() -> Dict[str, str]:
    """Obtener las políticas de seguridad activas."""
    return _security_filter["politicas"].copy()


def obtener_palabras_peligrosas() -> set:
    """Obtener el conjunto de palabras peligrosas."""
    return _security_filter["palabras"].copy()
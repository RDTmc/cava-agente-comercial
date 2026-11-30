"""
Iconos Material Symbols nativos de Streamlit.
Sintaxis: :material/nombre_del_icono:
"""

ICONS = {
    "building": ":material/building:",
    "message": ":material/message:",
    "dashboard": ":material/dashboard:",
    "activity": ":material/activity:",
    "database": ":material/database:",
    "cpu": ":material/cpu:",
    "search": ":material/search:",
    "work": ":material/work:",
    "edit": ":material/edit:",
    "build": ":material/build:",
    "warning": ":material/warning:",
    "refresh": ":material/refresh:",
    "bar_chart": ":material/bar_chart:",
    "circle": ":material/circle:",
    "tool": ":material/build:",
}


def icon(name: str) -> str:
    """Retornar sintaxis de Material Symbols para Streamlit."""
    return ICONS.get(name, ICONS["circle"])
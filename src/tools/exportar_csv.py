"""
Tool: Exportar datos de CRM a CSV.
Exporta empresas, contactos, oportunidades o documentos a archivo CSV
compatible con Excel y Google Sheets (UTF-8, delimitador configurable).
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import tool
from src.rag.database import CAVADatabase
import csv
import io
from datetime import datetime


@tool
def exportar_csv(
    db: CAVADatabase,
    entidad: str,  # 'empresas', 'contactos', 'oportunidades', 'documentos'
    filtros: Optional[Dict[str, Any]] = None,
    limite: int = 1000,
    delimitador: str = ","
) -> Dict[str, Any]:
    """
    Exportar datos de CRM a CSV.

    ENTRADA:
        - entidad: 'empresas', 'contactos', 'oportunidades' o 'documentos'
        - filtros: dict opcional con campos para filtrar (ej. {'etapa': 'propuesta'})
        - limite: máximo número de filas a exportar (default: 1000)
        - delimitador: delimitador del CSV (default: ',')

    SALIDA:
        Dict con:
        - contenido_csv: str (contenido del CSV listo para guardar)
        - nombre_archivo: str (nombre sugerido con fecha)
        - filas_exportadas: int
        - entidad: str
        - exito: bool

    REGLA QUE ACTIVA: Cuando se necesita exportar datos del CRM para análisis
    en Excel, Google Sheets o compartir con otros sistemas.
    """
    # Validar entidad
    entidades_validas = ["empresas", "contactos", "oportunidades", "documentos"]
    if entidad not in entidades_validas:
        return {
            "exito": False,
            "error": f"Entidad no válida: {entidad}. Use una de: {entidades_validas}"
        }

    try:
        # Construir consulta SQL
        sql = f"SELECT * FROM {entidad}"
        params = []
        if filtros:
            where_clauses = []
            for k, v in filtros.items():
                where_clauses.append(f"{k} = ?")
                params.append(v)
            if where_clauses:
                sql += " WHERE " + " AND ".join(where_clauses)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limite)

        filas = db.conn.execute(sql, params).fetchall()
        cols = [desc[0] for desc in db.conn.description]

        # Generar CSV en memoria
        output = io.StringIO()
        writer = csv.writer(output, delimiter=delimitador, quoting=csv.QUOTE_MINIMAL)

        # Escribir encabezados
        writer.writerow(cols)

        # Escribir filas
        for fila in filas:
            fila_limpia = []
            for valor in fila:
                if valor is None:
                    fila_limpia.append("")
                elif isinstance(valor, datetime):
                    fila_limpia.append(valor.isoformat())
                else:
                    fila_limpia.append(str(valor))
            writer.writerow(fila_limpia)

        contenido_csv = output.getvalue()
        output.close()

        nombre_archivo = f"{entidad}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

        return {
            "exito": True,
            "entidad": entidad,
            "filas_exportadas": len(filas),
            "contenido_csv": contenido_csv,
            "nombre_archivo": nombre_archivo,
            "delimitador": delimitador,
            "columnas": cols
        }

    except Exception as e:
        return {
            "exito": False,
            "error": str(e),
            "entidad": entidad
        }


def _columnas_por_entidad(entidad: str) -> List[str]:
    """Columnas esperadas por entidad para validación de importación."""
    columnas = {
        "empresas": ["nombre", "industria", "tamaño", "region", "ciudad", "sitio_web",
                     "linkedin_url", "descripcion", "score_calidad", "fuente_origen"],
        "contactos": ["nombre", "cargo", "empresa_nombre", "es_decisor", "email",
                      "telefono", "linkedin_url"],
        "oportunidades": ["empresa_id", "contacto_id", "nombre", "etapa", "valor_estimado",
                          "probabilidad", "fecha_cierre_estimada", "descripcion", "prioridad"],
        "documentos": ["titulo", "categoria", "contenido", "metadata"]
    }
    return columnas.get(entidad, [])


def importar_csv(
    db: CAVADatabase,
    entidad: str,  # 'empresas', 'contactos', 'oportunidades', 'documentos'
    contenido_csv: str,
    delimitador: str = ",",
    modo: str = "insertar"  # 'insertar' o 'actualizar'
) -> Dict[str, Any]:
    """
    Importar datos desde CSV a CRM.

    ENTRADA:
        - entidad: 'empresas', 'contactos', 'oportunidades' o 'documentos'
        - contenido_csv: str (contenido del CSV, con encabezados en primera fila)
        - delimitador: delimitador usado en el CSV (default: ',')
        - modo: 'insertar' (crear nuevos) o 'actualizar' (actualizar existentes por ID)

    SALIDA:
        Dict con:
        - filas_procesadas: int
        - filas_insertadas: int
        - filas_actualizadas: int
        - errores: list
        - exito: bool

    REGLA QUE ACTIVA: Cuando se necesita cargar datos masivos desde Excel
    o Google Sheets al CRM.
    """
    entidades_validas = ["empresas", "contactos", "oportunidades", "documentos"]
    if entidad not in entidades_validas:
        return {
            "exito": False,
            "error": f"Entidad no válida: {entidad}. Use una de: {entidades_validas}"
        }

    if modo not in ["insertar", "actualizar"]:
        return {
            "exito": False,
            "error": f"Modo no válido: {modo}. Use 'insertar' o 'actualizar'"
        }

    try:
        reader = csv.DictReader(io.StringIO(contenido_csv), delimiter=delimitador)
        filas = list(reader)

        if not filas:
            return {
                "exito": True,
                "entidad": entidad,
                "filas_procesadas": 0,
                "filas_insertadas": 0,
                "filas_actualizadas": 0,
                "errores": [],
                "mensaje": "CSV sin filas de datos"
            }

        columnas_csv = filas[0].keys()

        # Validar columna requerida básica por entidad
        if entidad == "empresas" and "nombre" not in columnas_csv:
            return {
                "exito": False,
                "error": "El CSV de empresas debe incluir la columna 'nombre'"
            }
        if entidad == "contactos" and "nombre" not in columnas_csv:
            return {
                "exito": False,
                "error": "El CSV de contactos debe incluir la columna 'nombre'"
            }
        if entidad == "oportunidades" and "nombre" not in columnas_csv:
            return {
                "exito": False,
                "error": "El CSV de oportunidades debe incluir la columna 'nombre'"
            }
        if entidad == "documentos" and "titulo" not in columnas_csv:
            return {
                "exito": False,
                "error": "El CSV de documentos debe incluir la columna 'titulo'"
            }

        filas_insertadas = 0
        filas_actualizadas = 0
        errores = []

        for idx, fila in enumerate(filas, start=2):  # start=2 porque fila 1 es encabezado
            try:
                # Limpiar valores vacíos
                fila_limpia = {k: (v if v and v.strip() else None) for k, v in fila.items()}

                if modo == "insertar":
                    datos_validos = {k: v for k, v in fila_limpia.items() if v is not None}
                    if entidad == "empresas":
                        # Remover id si viene en el CSV para dejar que la secuencia la asigne
                        datos_validos.pop("id", None)
                        cols_insert = ", ".join(datos_validos.keys())
                        placeholders = ", ".join(["?"] * len(datos_validos))
                        sql = f"INSERT INTO empresas ({cols_insert}) VALUES ({placeholders})"
                        db.conn.execute(sql, list(datos_validos.values()))
                    elif entidad == "contactos":
                        datos_validos.pop("id", None)
                        cols_insert = ", ".join(datos_validos.keys())
                        placeholders = ", ".join(["?"] * len(datos_validos))
                        sql = f"INSERT INTO contactos ({cols_insert}) VALUES ({placeholders})"
                        db.conn.execute(sql, list(datos_validos.values()))
                    elif entidad == "oportunidades":
                        datos_validos.pop("id", None)
                        cols_insert = ", ".join(datos_validos.keys())
                        placeholders = ", ".join(["?"] * len(datos_validos))
                        sql = f"INSERT INTO oportunidades ({cols_insert}) VALUES ({placeholders})"
                        db.conn.execute(sql, list(datos_validos.values()))
                    elif entidad == "documentos":
                        datos_validos.pop("id", None)
                        # Si viene contenido sin embedding, calcularlo para que
                        # el documento importado sea recuperable por RAG.
                        if "embedding" not in datos_validos and datos_validos.get("contenido"):
                            from src.rag.embeddings import get_embeddings
                            datos_validos["embedding"] = get_embeddings().codificar_uno(
                                datos_validos["contenido"])
                        cols_insert = ", ".join(datos_validos.keys())
                        placeholders = ", ".join(["?"] * len(datos_validos))
                        sql = f"INSERT INTO documentos_conocimiento ({cols_insert}) VALUES ({placeholders})"
                        db.conn.execute(sql, list(datos_validos.values()))
                    filas_insertadas += 1

                elif modo == "actualizar":
                    registro_id = fila_limpia.pop("id", None)
                    if not registro_id:
                        errores.append({
                            "fila": idx,
                            "error": "Falta columna 'id' para modo actualizar"
                        })
                        continue
                    cambios = {k: v for k, v in fila_limpia.items() if v is not None}
                    if cambios:
                        set_clause = ", ".join([f"{k} = ?" for k in cambios.keys()])
                        params = list(cambios.values()) + [registro_id]
                        sql = f"UPDATE {entidad} SET {set_clause} WHERE id = ?"
                        db.conn.execute(sql, params)
                        filas_actualizadas += 1

            except Exception as e:
                errores.append({
                    "fila": idx,
                    "error": str(e)
                })

        return {
            "exito": True,
            "entidad": entidad,
            "modo": modo,
            "filas_procesadas": len(filas),
            "filas_insertadas": filas_insertadas,
            "filas_actualizadas": filas_actualizadas,
            "errores": errores,
            "mensaje": f"Importación completada: {filas_insertadas} insertadas, {filas_actualizadas} actualizadas, {len(errores)} errores"
        }

    except Exception as e:
        return {
            "exito": False,
            "error": str(e),
            "entidad": entidad
        }

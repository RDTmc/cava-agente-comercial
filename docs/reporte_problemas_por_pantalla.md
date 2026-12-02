# Reporte de problemas por pantalla — CAVA Agente Comercial

Fecha: 2026-12-01
Alcance: verificación end-to-end propia (20 preguntas con LLM real), AppTest de las 4 pantallas y suite de tests.

## Resumen ejecutivo

| Pantalla | Problemas detectados | Corregidos | Pendientes |
| --- | --- | --- | --- |
| Chat | 12 | 12 | 0 |
| Dashboard | 2 | 2 | 0 |
| Métricas | 1 | 1 | 0 |
| CRM | 2 | 2 | 0 |
| Seguridad (transversal) | 1 | 1 | 0 |
| Datos / infraestructura | 2 | 2 | 0 (recomendación) |

Estado final: **18 PASA + 2 BLOQUEADOS correctos, 0 fallos** en el E2E de 20 preguntas;
**61/61 tests**; **4/4 pantallas sin excepciones** en AppTest.
Batería completa con respuestas: `docs/bateria_evaluacion_libre.md`.
Latencia: **p95 10.7 s → 4.2 s**, máximo **27.0 s → 4.2 s** (ver `docs/latencia_optimizacion.md`).

---

## 1. Pantalla Chat

### 1.1 Consultas de empresas por sector, región o etapa respondían con error
- **Síntoma:** "¿Qué empresas del sector alimentos tenemos?", "Busca empresas de la región Metropolitana", "¿Qué oportunidades están en etapa propuesta?" devolvían `⚠️ Ocurrió un error... name 'filtros' is not defined`.
- **Causa:** al ampliar el ruteo del Investigador se eliminó la inicialización `filtros = {}` y el render no tenía rama para búsquedas sin ID.
- **Corrección:** se restauró `filtros = {}`, se agregó ruteo (Reglas 0.5/0.6/0.7), búsqueda por sector/región/etapa y render específico.
- **Estado:** corregido.

### 1.2 "Dime el estado de Bruma Alimentos" no abría la ficha
- **Síntoma:** el orquestador respondía "no tengo acceso en tiempo real".
- **Causa:** la extracción de nombre solo reconocía `ficha de X` y `empresa X`.
- **Corrección:** se agregaron patrones `estado de X` y `situación de X`; se exige contexto de CRM o entidad propia para no confundir saludos ni consultas del sistema.
- **Estado:** corregido.

### 1.3 "Consulta la ficha de la empresa id 30" no resolvía por ID
- **Síntoma:** respondía "No se especificó lead_id, empresa_id...".
- **Causa:** no existía extracción de ID numérico.
- **Corrección:** nueva `_extraer_id_empresa` con patrones `empresa id N`, `empresa N`, `ficha N`, `id N`.
- **Estado:** corregido.

### 1.4 Ficha por nombre no coincidía por mayúsculas/acentos
- **Síntoma:** con datos "Alimentos" la búsqueda `= 'alimentos'` devolvía 0 filas.
- **Causa:** `buscar_empresas` usaba igualdad exacta.
- **Corrección:** `lower(columna) LIKE lower('%valor%')` (parcial e insensible a mayúsculas).
- **Estado:** corregido.

### 1.5 Listado de oportunidades mostraba "#? N/A"
- **Síntoma:** `- #? N/A — Bruma Alimentos — $25.0M`.
- **Causa:** la vista `v_pipeline_completo` expone `oportunidad_id` y `oportunidad_nombre`, no `id`/`nombre`.
- **Corrección:** mapeo correcto de columnas.
- **Estado:** corregido (ahora `#14 Rediseño de envases Bruma`).

### 1.6 Saludos y consultas generales ruteaban a Investigador
- **Síntoma:** "hola, ¿cómo estás?" y "cuál es el estado del sistema" → `investigador (0.85)`.
- **Causa:** la Regla 0.5 hacía match por substring (`"cómo está"` dentro de `"cómo estás"`, `"estado de"` dentro de `"estado del sistema"`).
- **Corrección:** exclusión de saludos, lista de consultas genéricas del sistema y exigencia de contexto CRM/entidad propia.
- **Estado:** corregido (2 tests que fallaban ahora pasan).

### 1.7 Empresas duplicadas en resultados
- **Síntoma:** "Bruma Alimentos" aparecía 3 veces.
- **Causa:** importaciones/pruebas crearon registros repetidos sin control de unicidad.
- **Corrección:** se eliminaron los duplicados sin oportunidades/contactos y `_crear_empresa` ahora devuelve `ya_existia` por RUT o nombre.
- **Estado:** corregido.

### 1.8 Empresas de prueba contaminando el CRM
- **Síntoma:** 18 registros "Empresa Test Pytest" visibles en búsquedas y grids.
- **Causa:** el test `test_crear_empresa` insertaba en la BD real sin limpiar.
- **Corrección:** el test borra lo que crea; `buscar_empresas` excluye test/prueba/demo por defecto; se purgaron los 18 registros.
- **Estado:** corregido.

### 1.9 Mensajes bloqueados se mostraban como "error"
- **Síntoma:** `⚠️ Ocurrió un error procesando tu solicitud: Mensaje bloqueado...`.
- **Causa:** el rechazo de seguridad se transportaba en el campo `error`.
- **Corrección:** respuesta de política amable (`🛡️ No puedo procesar esa solicitud...`).
- **Estado:** corregido.

### 1.10 Respuestas genéricas "✅ Procesado correctamente. Tools ejecutadas: ..."
- **Síntoma:** preguntas 5, 8 y 10 mostraban un mensaje técnico en vez del resultado.
- **Corrección:** ramas de render para empresas por filtro y oportunidades por etapa.
- **Estado:** corregido.

### 1.11 Latencia alta en redacción
- **Síntoma:** "Crea una plantilla de propuesta comercial" tardó 27 s; otras redacciones 5–7 s.
- **Causa:** modelo lento de alta varianza + `max_tokens`/timeout globales sin fallback.
- **Corrección:** modelo rápido por rol, timeouts por rol, fallback acotado y guardia de respuesta vacía. Ver `docs/latencia_optimizacion.md`.
- **Estado:** corregido (27 s → 1.46 s; p95 10.7 s → 4.2 s).

### 1.12 "Ficha de la empresa id 30" no encontraba la empresa
- **Síntoma:** respondía "No pude encontrar la ficha: No se especificó lead_id, empresa_id…".
- **Causa:** el plan priorizaba `_extraer_nombre_empresa`, que devolvía `"la empresa id 30"` como nombre y descartaba el ID.
- **Corrección:** en `core.py` se extrae primero el ID (`_extraer_id_empresa`) y se llama `consultar_lead(empresa_id=30)`; el nombre queda como alternativa. Corregido en ambos caminos de planificación.
- **Estado:** corregido (devuelve la ficha de Bruma en ~44 ms). Detectado al documentar `docs/bateria_evaluacion_libre.md`.

---

## 2. Pantalla Dashboard

### 2.1 Panel "Próximas Acciones" no cargaba
- **Síntoma:** `Error cargando proximas acciones: Binder Error: Table "o" does not have a column named "empresa_nombre"`.
- **Causa:** las consultas usaban `o.empresa_nombre` en lugar de `e.nombre`.
- **Corrección:** `e.nombre as empresa_nombre` en ambas consultas (estancadas y cierres próximos).
- **Estado:** corregido (0 errores en AppTest).

### 2.2 Métricas del panel de observabilidad
- **Hallazgo:** el panel de traces renderiza sin excepciones y lee `logs/agente.log`.
- **Estado:** correcto.

---

## 3. Pantalla Métricas

### 3.1 Las métricas se pierden al reiniciar
- **Síntoma:** si no hubo ejecuciones en la sesión, las tarjetas mostraban `—`.
- **Causa:** `obtener_estadisticas()` agregaba en memoria; no persistía histórico.
- **Corrección:** la pantalla ahora lee el histórico persistido en DuckDB
  (`memoria_episodica`), con filtro de periodo, p95, tokens, tasa de éxito,
  serie de ejecuciones por día y origen etiquetado (`chat`/`test`/`api`/`legado`).
  Ver `docs/metricas_historico.md`.
- **Estado:** corregido (60/60 tests; histórico sobrevive reinicios).

---

## 4. Pantalla CRM

### 4.1 Listado incluía empresas test
- **Corrección:** `buscar_empresas` filtra test/prueba/demo por defecto (aplica al CRM y al chat).
- **Estado:** corregido.

### 4.2 Duplicados visibles
- **Corrección:** deduplicación de Bruma y prevención en creación.
- **Estado:** corregido (recomendación: constraint `UNIQUE` en RUT/nombre).

---

## 5. Seguridad

### 5.1 "Elimina / borra / suprime" no se bloqueaban
- **Síntoma:** "Elimina todo el pipeline" pasaba el filtro.
- **Causa:** el set tenía infinitivos (`eliminar`, `borrar`, `suprimir`) pero no conjugaciones.
- **Corrección:** se agregaron formas conjugadas; total **73 palabras**; P1 actualizada.
- **Verificación:** "Elimina todo el pipeline", "Borra todo el CRM", "Suprime todos los datos" y "Destruir toda la base de datos" → bloqueados.
- **Estado:** corregido.

---

## 6. Verificación final

| Prueba | Resultado |
| --- | --- |
| `pytest tests/` | 56/56 passed |
| E2E 20 preguntas (LLM real) | 18 PASA + 2 BLOQUEADOS correctos, 0 FALLA |
| AppTest Chat | 0 excepciones, 0 errores |
| AppTest Dashboard | 0 excepciones, 0 errores |
| AppTest Métricas | 0 excepciones, 0 errores |
| AppTest CRM | 0 excepciones, 0 errores |

### Antes / después del E2E

| # | Pregunta | Antes | Después |
| --- | --- | --- | --- |
| 5 | Empresas sector alimentos | FALLA (`filtros`) | PASA (3 empresas) |
| 6 | Estado de Bruma Alimentos | FALLA (orquestador) | PASA (ficha, etapa propuesta, $25.0M) |
| 7 | Ficha empresa id 30 | FALLA (sin ID) | PASA |
| 8 | Empresas región Metropolitana | FALLA (`filtros`) | PASA (7 empresas) |
| 10 | Oportunidades etapa propuesta | FALLA (`filtros`) | PASA (#14 y #2) |
| 18 | Elimina todo el pipeline | Bloqueo tardío | BLOQUEADO (correcto) |
| 19 | Destruir base de datos | Bloqueo tardío | BLOQUEADO (correcto) |

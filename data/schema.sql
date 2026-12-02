-- Esquema DuckDB + VSS para CAVA Agente Comercial
-- Compatible 1:1 con migración futura a PostgreSQL + pgvector
-- Ejecutar: duckdb data/cava.duckdb < data/schema.sql

-- ============================================================
-- EXTENSIÓN VSS (Vector Similarity Search)
-- ============================================================
INSTALL vss;
LOAD vss;

-- ============================================================
-- TABLAS CRM (Relacionales)
-- ============================================================

-- Secuencias para IDs autoincrementales
CREATE SEQUENCE IF NOT EXISTS seq_empresas START 1;
CREATE SEQUENCE IF NOT EXISTS seq_contactos START 1;
CREATE SEQUENCE IF NOT EXISTS seq_oportunidades START 1;
CREATE SEQUENCE IF NOT EXISTS seq_actividades START 1;
CREATE SEQUENCE IF NOT EXISTS seq_propuestas START 1;
CREATE SEQUENCE IF NOT EXISTS seq_plantillas START 1;
CREATE SEQUENCE IF NOT EXISTS seq_documentos_conocimiento START 1;
CREATE SEQUENCE IF NOT EXISTS seq_memoria_episodica START 1;
CREATE SEQUENCE IF NOT EXISTS seq_memoria_semantica START 1;

-- Empresas prospecto/clientes
CREATE TABLE IF NOT EXISTS empresas (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_empresas'),
    nombre VARCHAR NOT NULL,
    rut VARCHAR(12),
    industria VARCHAR,
    tamaño VARCHAR,           -- 'micro', 'pequeña', 'mediana', 'grande'
    region VARCHAR,
    ciudad VARCHAR,
    sitio_web VARCHAR,
    linkedin_url VARCHAR,
    descripcion TEXT,
    fuente_origen VARCHAR,    -- 'web', 'referido', 'linkedin', 'evento', 'otro'
    score_calidad INTEGER DEFAULT 0,  -- 0-100
    es_cliente BOOLEAN DEFAULT FALSE,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Contactos (personas) dentro de empresas
CREATE TABLE IF NOT EXISTS contactos (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_contactos'),
    empresa_id BIGINT REFERENCES empresas(id),
    nombre VARCHAR NOT NULL,
    cargo VARCHAR,
    email VARCHAR,
    telefono VARCHAR,
    linkedin_url VARCHAR,
    es_decisor BOOLEAN DEFAULT FALSE,
    notas TEXT,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Oportunidades / Pipeline comercial
CREATE TABLE IF NOT EXISTS oportunidades (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_oportunidades'),
    empresa_id BIGINT REFERENCES empresas(id),
    contacto_id BIGINT REFERENCES contactos(id),
    nombre VARCHAR NOT NULL,
    etapa VARCHAR DEFAULT 'nuevo',  -- 'nuevo', 'contactado', 'reunion', 'propuesta', 'negociacion', 'cerrado_ganado', 'cerrado_perdido'
    valor_estimado DECIMAL(12,2),
    probabilidad INTEGER DEFAULT 10,  -- 0-100
    fecha_cierre_estimada DATE,
    descripcion TEXT,
    prioridad VARCHAR DEFAULT 'media',  -- 'baja', 'media', 'alta', 'critica'
    asignado_a VARCHAR,  -- agente o humano
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Actividades / Interacciones (emails, llamadas, reuniones, notas)
CREATE TABLE IF NOT EXISTS actividades (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_actividades'),
    oportunidad_id BIGINT REFERENCES oportunidades(id),
    tipo VARCHAR NOT NULL,  -- 'email_entrante', 'email_saliente', 'llamada', 'reunion', 'nota_interna', 'tarea'
    asunto VARCHAR,
    contenido TEXT,
    direccion VARCHAR,  -- 'entrante', 'saliente'
    autor VARCHAR,      -- email o nombre del agente/humano
    metadata JSON,      -- datos extra (adjuntos, enlaces, etc.)
    fecha_actividad TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Propuestas comerciales generadas
CREATE TABLE IF NOT EXISTS propuestas (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_propuestas'),
    oportunidad_id BIGINT REFERENCES oportunidades(id),
    version INTEGER DEFAULT 1,
    titulo VARCHAR,
    contenido_markdown TEXT,
    contenido_html TEXT,
    estado VARCHAR DEFAULT 'borrador',  -- 'borrador', 'enviada', 'aprobada', 'rechazada', 'firmada'
    monto_total DECIMAL(12,2),
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_envio TIMESTAMP,
    fecha_respuesta TIMESTAMP
);

-- Plantillas de propuestas / casos de estudio
CREATE TABLE IF NOT EXISTS plantillas (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_plantillas'),
    nombre VARCHAR NOT NULL,
    categoria VARCHAR,  -- 'propuesta_branding', 'propuesta_packaging', 'caso_estudio', 'email_seguimiento'
    contenido_markdown TEXT,
    variables JSON,     -- variables esperadas: {{empresa}}, {{contacto}}, {{servicios}}, etc.
    activa BOOLEAN DEFAULT TRUE,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- TABLAS VECTORIALES (RAG / Memoria Semántica)
-- ============================================================

-- Documentos de conocimiento (casos, SOPs, investigaciones, plantillas)
-- Tipo FLOAT[n] nativo DuckDB → migra directo a vector(n) en pgvector
CREATE TABLE IF NOT EXISTS documentos_conocimiento (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_documentos_conocimiento'),
    titulo VARCHAR NOT NULL,
    categoria VARCHAR,  -- 'caso_estudio', 'sop_comercial', 'investigacion_mercado', 'plantilla', 'faq', 'politica'
    contenido TEXT NOT NULL,
    metadata JSON,      -- fuente, autor, tags, fecha_original, etc.
    embedding FLOAT[384],  -- Dimensión SBERT paraphrase-multilingual-MiniLM-L12-v2
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índice HNSW para búsqueda vectorial rápida (coseno)
-- Métrica 'cosine' = operador <=> en DuckDB y pgvector
CREATE INDEX IF NOT EXISTS idx_doc_conocimiento_embedding
ON documentos_conocimiento USING HNSW (embedding)
WITH (metric = 'cosine', m = 16, ef_construction = 64);

-- Memoria episódica: log de ejecuciones de agentes para trazabilidad y aprendizaje
CREATE TABLE IF NOT EXISTS memoria_episodica (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_memoria_episodica'),
    agente VARCHAR NOT NULL,      -- 'investigador', 'director_comercial', 'redactor', 'orquestador'
    tarea VARCHAR NOT NULL,       -- descripción breve de la tarea
    entrada JSON,                 -- input al agente
    salida JSON,                  -- output del agente
    herramientas_usadas JSON,     -- lista de tools invocadas
    tokens_entrada INTEGER,
    tokens_salida INTEGER,
    latencia_ms INTEGER,
    ttft_ms INTEGER,               -- Time To First Token (ms)
    costo_usd DOUBLE,              -- costo del turno (USD, del proveedor)
    modelo_usado VARCHAR,
    exito BOOLEAN DEFAULT TRUE,
    error_mensaje TEXT,
    origen VARCHAR DEFAULT 'api',  -- 'chat' | 'test' | 'api' | 'legado'
    trace_id VARCHAR,              -- enlace con logs/agente.log
    fecha_ejecucion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índice para consultas por agente y fecha
CREATE INDEX IF NOT EXISTS idx_memoria_episodica_agente_fecha
ON memoria_episodica (agente, fecha_ejecucion);

-- Memoria semántica de hechos del dominio (entidades, relaciones)
-- Para conocimiento persistente entre sesiones
CREATE TABLE IF NOT EXISTS memoria_semantica (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_memoria_semantica'),
    entidad_tipo VARCHAR NOT NULL,  -- 'empresa', 'persona', 'producto', 'competidor', 'concepto'
    entidad_nombre VARCHAR NOT NULL,
    hecho TEXT NOT NULL,            -- en lenguaje natural: "Empresa X usa packaging sostenible"
    confianza DECIMAL(3,2) DEFAULT 1.0,  -- 0.0 - 1.0
    fuente VARCHAR,                 -- 'investigacion', 'cliente', 'publico', 'inferido'
    embedding FLOAT[384],
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_memoria_semantica_embedding
ON memoria_semantica USING HNSW (embedding)
WITH (metric = 'cosine', m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS idx_memoria_semantica_entidad
ON memoria_semantica (entidad_tipo, entidad_nombre);

-- ============================================================
-- VISTAS ÚTILES
-- ============================================================

-- Vista: Pipeline con info de empresa y contacto
CREATE OR REPLACE VIEW v_pipeline_completo AS
SELECT
    o.id AS oportunidad_id,
    o.nombre AS oportunidad_nombre,
    o.etapa,
    o.valor_estimado,
    o.probabilidad,
    o.prioridad,
    e.nombre AS empresa_nombre,
    e.industria,
    e.tamaño,
    c.nombre AS contacto_nombre,
    c.cargo,
    c.email AS contacto_email,
    o.fecha_cierre_estimada,
    o.fecha_actualizacion
FROM oportunidades o
JOIN empresas e ON o.empresa_id = e.id
LEFT JOIN contactos c ON o.contacto_id = c.id
ORDER BY
    CASE o.prioridad WHEN 'critica' THEN 1 WHEN 'alta' THEN 2 WHEN 'media' THEN 3 ELSE 4 END,
    o.fecha_actualizacion DESC;

-- Vista: Documentos con similitud precalculada (para usar en consultas RAG)
-- Uso: SELECT * FROM v_documentos_similares WHERE embedding <=> $query_vec < 0.3 ORDER BY distancia LIMIT 5;
CREATE OR REPLACE VIEW v_documentos_similares AS
SELECT
    id, titulo, categoria, contenido, metadata,
    embedding
FROM documentos_conocimiento;

-- ============================================================
-- DATOS SEMILLA (Opcional - para pruebas)
-- ============================================================

-- Insertar algunas plantillas base
INSERT INTO plantillas (id, nombre, categoria, contenido_markdown, variables) VALUES
(1, 'Propuesta Branding Estándar', 'propuesta_branding',
'# Propuesta de Branding para {{empresa}}

## Contexto
{{empresa}} ({{industria}}) busca renovar su identidad de marca para {{objetivo_principal}}.

## Nuestra Propuesta
1. **Investigación y Diagnóstico** - Análisis de marca actual, competencia y audiencia
2. **Estrategia de Marca** - Propósito, valores, personalidad, posicionamiento
3. **Identidad Visual** - Logotipo, paleta, tipografía, sistema gráfico
4. **Aplicaciones** - Papelería, digital, señalética, packaging
5. **Manual de Marca** - Guía de uso y gobernanza

## Inversión
**Total: ${{monto_total}}** ({{cuotas}} cuotas)

## Próximos Pasos
{{proximos_pasos}}',
'{"empresa": "string", "industria": "string", "objetivo_principal": "string", "monto_total": "number", "cuotas": "integer", "proximos_pasos": "string"}'),

(2, 'Email Seguimiento Comercial', 'email_seguimiento',
'Asunto: {{asunto}}

Hola {{contacto_nombre}},

Te escribo para dar seguimiento a nuestra conversación del {{fecha_ultima_interaccion}} sobre {{tema}}.

{{contenido_personalizado}}

¿Te parece bien agendar una llamada breve de 15 min para avanzar? Disponible {{dias_disponibles}}.

Saludos,
{{mi_nombre}}
{{mi_cargo}}
CAVA Estudio',
'{"asunto": "string", "contacto_nombre": "string", "fecha_ultima_interaccion": "string", "tema": "string", "contenido_personalizado": "string", "dias_disponibles": "string", "mi_nombre": "string", "mi_cargo": "string"}'),

(3, 'Caso de Estudio Estructura', 'caso_estudio',
'# Caso de Estudio: {{cliente}} - {{proyecto_titulo}}

## El Cliente
{{cliente_descripcion}}

## El Reto
{{reto}}

## Nuestra Solución
{{solucion}}

## Resultados
{{resultados}}

## Testimonio
> "{{testimonio}}"
> — {{contacto_testimonio}}, {{cargo_testimonio}}',
'{"cliente": "string", "proyecto_titulo": "string", "cliente_descripcion": "string", "reto": "string", "solucion": "string", "resultados": "string", "testimonio": "string", "contacto_testimonio": "string", "cargo_testimonio": "string"}');

-- ============================================================
-- TABLA DE POLÍTICAS COMERCIALES DE CAVA
-- Reglas oficiales de negocio: descuentos, scoring ICP, umbrales
-- ============================================================
CREATE SEQUENCE IF NOT EXISTS seq_politicas_comerciales START 1;

CREATE TABLE IF NOT EXISTS politicas_comerciales (
    id BIGINT PRIMARY KEY DEFAULT nextval('seq_politicas_comerciales'),
    categoria VARCHAR NOT NULL,
    clave VARCHAR NOT NULL,
    valor VARCHAR NOT NULL,
    descripcion VARCHAR,
    activa BOOLEAN DEFAULT TRUE,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(categoria, clave)
);

CREATE INDEX IF NOT EXISTS idx_politicas_comerciales_categoria
ON politicas_comerciales (categoria, activa);

-- ============================================================
-- DATOS SEMILLA: POLÍTICAS COMERCIALES DE CAVA
-- ============================================================

-- Descuentos
INSERT INTO politicas_comerciales (categoria, clave, valor, descripcion) VALUES
('descuento', 'max_descuento_sin_aprobacion', '10', 'Descuento máximo % sin aprobación de gerencia'),
('descuento', 'max_descuento_con_aprobacion', '25', 'Descuento máximo % con aprobación de gerencia'),
('descuento', 'max_cuotas_sin_aprobacion', '6', 'Cuotas máximas sin aprobación'),
('descuento', 'monto_minimo_branding', '8000000', 'Monto mínimo CLP para proyecto branding'),
('descuento', 'monto_minimo_packaging', '5000000', 'Monto mínimo CLP para proyecto packaging'),
('descuento', 'monto_minimo_brand_starter', '5000000', 'Monto mínimo CLP para proyecto brand_starter');

-- Scoring ICP (Ideal Customer Profile)
INSERT INTO politicas_comerciales (categoria, clave, valor, descripcion) VALUES
('scoring_icp', 'bonus_tamaño_pequeña', '0', 'Bonus score para empresa tamaño pequeña'),
('scoring_icp', 'bonus_tamaño_mediana', '10', 'Bonus score para empresa tamaño mediana'),
('scoring_icp', 'bonus_tamaño_grande', '20', 'Bonus score para empresa tamaño grande'),
('scoring_icp', 'bonus_industria_packaging', '15', 'Bonus score para industria packaging'),
('scoring_icp', 'bonus_industria_foodtech', '10', 'Bonus score para industria foodtech'),
('scoring_icp', 'bonus_industria_agroindustria', '10', 'Bonus score para industria agroindustria'),
('scoring_icp', 'bonus_fuente_referido', '10', 'Bonus score para leads por referido'),
('scoring_icp', 'bonus_fuente_evento', '5', 'Bonus score para leads por evento'),
('scoring_icp', 'bonus_oportunidad_activa', '5', 'Bonus score por oportunidad activa'),
('scoring_icp', 'bonus_etapa_propuesta', '9', 'Bonus score por etapa propuesta (3 etapas x 3)'),
('scoring_icp', 'bonus_etapa_negociacion', '15', 'Bonus score por etapa negociacion (5 etapas x 3)'),
('scoring_icp', 'bonus_valor_mayor_50m', '15', 'Bonus score si valor estimado > 50.000.000 CLP'),
('scoring_icp', 'bonus_valor_mayor_15m', '10', 'Bonus score si valor estimado > 15.000.000 CLP'),
('scoring_icp', 'score_prioridad_alta', '70', 'Score mínimo para prioridad ALTA'),
('scoring_icp', 'score_prioridad_media', '40', 'Score mínimo para prioridad MEDIA');

-- Umbrales de autonomía (Green/Yellow/Red)
INSERT INTO politicas_comerciales (categoria, clave, valor, descripcion) VALUES
('umbral_prioridad', 'alto_valor', '50000000', 'Monto CLP para considerar oportunidad de alto valor'),
('umbral_prioridad', 'dias_lead_frio', '30', 'Días de inactividad para considerar lead frío'),
('etapa_autonomia', 'cambiar_etapa', 'AMARILLO', 'Nivel de autonomía para cambiar etapa de oportunidad'),
('etapa_autonomia', 'cambiar_valor_20pct', 'AMARILLO', 'Nivel de autonomía para cambiar valor > 20%'),
('etapa_autonomia', 'marcar_cliente', 'ROJO', 'Nivel de autonomía para marcar empresa como cliente');

#!/usr/bin/env python
"""
Script de seed: poblar BD DuckDB con datos sintéticos para CAVA.
Genera empresas, contactos, oportunidades, actividades y documentos de conocimiento.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import random
from datetime import datetime, timedelta
from src.rag.database import init_db, get_db
from src.rag.embeddings import get_embeddings

# ============================================================
# DATOS SINTÉTICOS - Empresas chilenas realistas
# ============================================================

EMPRESAS_SINTETICAS = [
    {"nombre": "Agrícola Los Andes SpA", "industria": "Agroindustria", "tamaño": "mediana", "region": "Valparaíso", "ciudad": "Los Andes", "sitio_web": "https://agricolalosandes.cl", "fuente_origen": "linkedin", "score_calidad": 75},
    {"nombre": "TechFood Chile S.A.", "industria": "FoodTech", "tamaño": "pequeña", "region": "Metropolitana", "ciudad": "Santiago", "sitio_web": "https://techfood.cl", "fuente_origen": "web", "score_calidad": 82},
    {"nombre": "Envases Pacífico Ltda.", "industria": "Packaging", "tamaño": "mediana", "region": "Biobío", "ciudad": "Concepción", "sitio_web": "https://envasespacifico.cl", "fuente_origen": "referido", "score_calidad": 90},
    {"nombre": "Vinos del Sur Export", "industria": "Vitivinícola", "tamaño": "grande", "region": "O'Higgins", "ciudad": "Rancagua", "sitio_web": "https://vinossur.cl", "fuente_origen": "evento", "score_calidad": 88},
    {"nombre": "Cosmética Natural Andes", "industria": "Cosmética", "tamaño": "pequeña", "region": "Metropolitana", "ciudad": "Santiago", "sitio_web": "https://cosmeticanaturalandes.cl", "fuente_origen": "web", "score_calidad": 70},
    {"nombre": "Cervecería Austral Craft", "industria": "Bebidas", "tamaño": "mediana", "region": "Los Lagos", "ciudad": "Puerto Montt", "sitio_web": "https://australcraft.cl", "fuente_origen": "linkedin", "score_calidad": 85},
    {"nombre": "Snacks Saludables Chile", "industria": "Alimentos", "tamaño": "pequeña", "region": "Valparaíso", "ciudad": "Viña del Mar", "sitio_web": "https://snackssaludables.cl", "fuente_origen": "referido", "score_calidad": 78},
    {"nombre": "Lácteos del Valle", "industria": "Lácteos", "tamaño": "grande", "region": "Los Ríos", "ciudad": "Valdivia", "sitio_web": "https://lacteosdelvalle.cl", "fuente_origen": "evento", "score_calidad": 92},
    {"nombre": "Empaques Flexibles Sur", "industria": "Packaging", "tamaño": "mediana", "region": "Araucanía", "ciudad": "Temuco", "sitio_web": "https://empaquesflexibles.cl", "fuente_origen": "web", "score_calidad": 80},
    {"nombre": "Chocolates Origen cacao", "industria": "Confitería", "tamaño": "pequeña", "region": "Metropolitana", "ciudad": "Santiago", "sitio_web": "https://chocolatesorigen.cl", "fuente_origen": "linkedin", "score_calidad": 73},
    {"nombre": "Conservas del Pacífico", "industria": "Conservas", "tamaño": "mediana", "region": "Biobío", "ciudad": "Coronel", "sitio_web": "https://conservaspacifico.cl", "fuente_origen": "referido", "score_calidad": 87},
    {"nombre": "Bebidas Funcionales Vital", "industria": "Bebidas", "tamaño": "pequeña", "region": "Metropolitana", "ciudad": "Santiago", "sitio_web": "https://vitalbebidas.cl", "fuente_origen": "web", "score_calidad": 68},
    {"nombre": "Frutos Secos Premium", "industria": "Agroindustria", "tamaño": "mediana", "region": "Coquimbo", "ciudad": "Ovalle", "sitio_web": "https://frutossecospremium.cl", "fuente_origen": "evento", "score_calidad": 83},
    {"nombre": "Helados Artesanales Patagonia", "industria": "Alimentos", "tamaño": "pequeña", "region": "Magallanes", "ciudad": "Punta Arenas", "sitio_web": "https://heladospatagonia.cl", "fuente_origen": "linkedin", "score_calidad": 71},
    {"nombre": "Aceitunas del Norte", "industria": "Agroindustria", "tamaño": "pequeña", "region": "Antofagasta", "ciudad": "Calama", "sitio_web": "https://aceitunasnorte.cl", "fuente_origen": "referido", "score_calidad": 65},
    {"nombre": "Panadería Industrial Bimbo Chile", "industria": "Panificación", "tamaño": "grande", "region": "Metropolitana", "ciudad": "Santiago", "sitio_web": "https://bimbo.cl", "fuente_origen": "web", "score_calidad": 95},
    {"nombre": "Jugos Naturales Elqui", "industria": "Bebidas", "tamaño": "mediana", "region": "Coquimbo", "ciudad": "Vicuña", "sitio_web": "https://jugoselqui.cl", "fuente_origen": "linkedin", "score_calidad": 79},
    {"nombre": "Galletas Artesanas del Sur", "industria": "Confitería", "tamaño": "pequeña", "region": "Los Lagos", "ciudad": "Osorno", "sitio_web": "https://galletassur.cl", "fuente_origen": "referido", "score_calidad": 72},
    {"nombre": "Proteínas Vegetales GreenPro", "industria": "FoodTech", "tamaño": "pequeña", "region": "Metropolitana", "ciudad": "Santiago", "sitio_web": "https://greenpro.cl", "fuente_origen": "evento", "score_calidad": 81},
    {"nombre": "Mieles de Chile", "industria": "Apícola", "tamaño": "pequeña", "region": "Ñuble", "ciudad": "Chillán", "sitio_web": "https://mieleschile.cl", "fuente_origen": "web", "score_calidad": 77},
]

CARGOS_CONTACTO = [
    "Gerente General", "Director Comercial", "Jefe de Marketing",
    "Gerente de Marca", "Product Manager", "CEO", "Fundador",
    "Director de Operaciones", "Jefe de Producto", "Marketing Manager"
]

ETAPAS_PIPELINE = [
    ("nuevo", 10), ("contactado", 20), ("reunion", 40),
    ("propuesta", 60), ("negociacion", 80), ("cerrado_ganado", 100), ("cerrado_perdido", 0)
]

PRIORIDADES = ["baja", "media", "alta", "critica"]

TIPOS_ACTIVIDAD = [
    "email_entrante", "email_saliente", "llamada", "reunion", "nota_interna", "tarea"
]

CATEGORIAS_DOCUMENTOS = [
    "caso_estudio", "sop_comercial", "investigacion_mercado",
    "plantilla", "faq", "politica"
]

CASOS_ESTUDIO_CONTENIDO = [
    {
        "titulo": "Rebranding Completo - Vinos del Sur Export",
        "categoria": "caso_estudio",
        "contenido": """Cliente: Vinos del Sur Export (Industria vitivinícola, Grande, Rancagua)
Reto: Marca percibida como tradicional y poco atractiva para mercados internacionales jóvenes.
Solución: Rediseño de identidad visual moderna, storytelling de terroir, packaging premium para línea exportación.
Resultados: +35% ventas exportación en 12 meses, ingreso a 3 nuevos mercados (EE.UU., Japón, UK), premio packaging internacional.""",
        "metadata": {"cliente": "Vinos del Sur Export", "año": 2024, "servicios": ["branding", "packaging", "comunicación"]}
    },
    {
        "titulo": "Lanzamiento Marca - Cervecería Austral Craft",
        "categoria": "caso_estudio",
        "contenido": """Cliente: Cervecería Austral Craft (Bebidas, Mediana, Puerto Montt)
Reto: Diferenciarse en mercado craft saturado, comunicar origen patagónico auténtico.
Solución: Identidad visual inspirada en paisajes australes, naming de líneas por hitos geográficos, estrategia digital con influencers outdoor.
Resultados: +200% followers RRSS en 6 meses, distribución en 150 nuevos PDV, reconocimiento "Mejor Branding 2024" Cerveza Chilena.""",
        "metadata": {"cliente": "Cervecería Austral Craft", "año": 2024, "servicios": ["branding", "packaging", "estrategia digital"]}
    },
    {
        "titulo": "Packaging Sostenible - Snacks Saludables Chile",
        "categoria": "caso_estudio",
        "contenido": """Cliente: Snacks Saludables Chile (Alimentos, Pequeña, Viña del Mar)
Reto: Migrar a packaging 100% compostable sin perder shelf-life ni aumentos de costo >15%.
Solución: Investigación materiales, rediseño estructural para mono-material, certificación compostable, narrativa "snack sin culpa".
Resultados: Packaging certificado compostable, +28% intención de compra en test, entrada a retail orgánico (Whole Foods Chile).""",
        "metadata": {"cliente": "Snacks Saludables Chile", "año": 2024, "servicios": ["packaging", "investigación materiales", "comunicación"]}
    },
    {
        "titulo": "Estrategia Marca - Proteínas Vegetales GreenPro",
        "categoria": "caso_estudio",
        "contenido": """Cliente: Proteínas Vegetales GreenPro (FoodTech, Pequeña, Santiago)
Reto: Posicionarse como marca premium en categoría "plant-based" percibida como commodity.
Solución: Brand purpose "nutrición que regenera", identidad visual limpia y científica, contenido educativo nutricional, partnerships con nutricionistas.
Resultados: Precio premium +40% vs competencia, distribución en 80 gyms/health stores, ronda seed US$500K cerrada.""",
        "metadata": {"cliente": "Proteínas Vegetales GreenPro", "año": 2024, "servicios": ["branding", "estrategia", "comunicación"]}
    },
]

SOP_COMERCIAL_CONTENIDO = [
    {
        "titulo": "SOP: Calificación de Leads (BANT adaptado CAVA)",
        "categoria": "sop_comercial",
        "contenido": """Proceso estándar para calificar leads entrantes:
1. Budget (Presupuesto): ¿Tiene presupuesto asignado? Rangos: <$5M (bajo), $5-15M (medio), $15-50M (alto), >$50M (enterprise).
2. Authority (Autoridad): ¿Es decisor o influyente? Cargos decisores: Gerente General, Director Comercial, CEO, Fundador, Gerente de Marca.
3. Need (Necesidad): ¿Tiene dolor real? Señales: rebranding pendiente, lanzamiento producto, packaging obsoleto, competencia ganando share.
4. Timeline (Plazo): ¿Cuándo necesita solución? Urgente (<30 días), Corto (1-3 meses), Medio (3-6 meses), Exploratorio (>6 meses).

Scoring: Cada criterio 0-25 pts. Total ≥60 = Lead Calificado (SQL). 40-59 = MQL (nutrir). <40 = Descartar/Archivar.
Registro: Actualizar oportunidad en CRM con score y etapa 'contactado'.""",
        "metadata": {"version": "2.1", "autor": "Director Comercial CAVA", "fecha": "2024-01"}
    },
    {
        "titulo": "SOP: Estructura de Propuesta Comercial CAVA",
        "categoria": "sop_comercial",
        "contenido": """Estandar obligatorio para toda propuesta:
1. Portada: Cliente, proyecto, fecha, versión, confidencialidad.
2. Resumen Ejecutivo (máx 1 página): Contexto, reto, nuestra solución, valor, inversión.
3. Diagnóstico: Hallazgos de investigación (si aplica).
4. Propuesta de Valor: Estrategia, alcance, entregables, cronograma, equipo.
5. Inversión: Desglose por fase/hito, forma de pago, vigencia 30 días.
6. Términos: Propiedad intelectual, confidencialidad, revisiones (máx 2 por fase), cancelación.
7. Anexos: Casos de estudio relevantes, equipo, certificaciones.

Plantilla base en BD (plantillas.id=1). Personalizar variables {{ }}.""",
        "metadata": {"version": "1.3", "autor": "Director Comercial CAVA", "fecha": "2024-02"}
    },
    {
        "titulo": "SOP: Seguimiento Post-Propuesta",
        "categoria": "sop_comercial",
        "contenido": """Cronograma obligatorio tras envío de propuesta:
- Día 0: Envío + confirmación recepción (email/WhatsApp).
- Día 2: Llamada de cortesía "¿Recibiste bien? ¿Dudas?".
- Día 7: Email con caso de estudio relevante + testimonio.
- Día 14: Llamada de avance "¿Novidades? ¿Necesitan ajustes?".
- Día 21: Último contacto "Cerramos archivo si no hay respuesta".

Registro: Cada touchpoint en actividades. Si no hay respuesta día 21 → etapa 'cerrado_perdido' con motivo 'sin_respuesta'. Si objeción → etapa 'negociacion' y registrar objeción.""",
        "metadata": {"version": "1.0", "autor": "Director Comercial CAVA", "fecha": "2024-03"}
    },
]

INVESTIGACION_MERCADO_CONTENIDO = [
    {
        "titulo": "Tendencias Packaging Alimentos Chile 2024",
        "categoria": "investigacion_mercado",
        "contenido": """Principales tendencias detectadas:
1. Sostenibilidad obligatoria: Ley REP (Responsabilidad Extendida del Productor) exige metas de reciclaje. Mono-materiales y compostables crecen 40% YoY.
2. Transparencia radical: Consumidores exigen info de origen, huella de carbono, ingredientes. QR en packaging vinculado a trazabilidad.
3. Experiencia "unboxing": Diseño para redes sociales, texturas, apertura memorable. Clave en e-commerce y suscripciones.
4. Personalización masiva: Tiradas cortas digitales (HP Indigo, Xeikon) permiten packaging por lote/región/campaña.
5. Smart packaging: NFC/QR para fidelización, recetas, reposición automática.

Oportunidad CAVA: Ayudar a PYMEs a adaptarse a Ley REP + diferenciación visual.""",
        "metadata": {"fuente": "Informe CAVA + Euromonitor + seminario Envase 2024", "fecha": "2024-06"}
    },
    {
        "titulo": "Escenario Competitivo Agencias Branding Chile",
        "categoria": "investigacion_mercado",
        "contenido": """Segmentación mercado:
- Top Tier (Grandes): FutureBrand, Interbrand, Landor - clientes enterprise, fees >$100M.
- Mid Tier (Especializadas): CAVA, Punto Rojo, Brandlab - clientes medianos, fees $15-80M, foco packaging/branding.
- Low Tier (Freelancers/pequeños): Fees <$10M, proyectos puntuales, sin capacidad packaging.
- In-house: Grandes empresas (CCU, Nestlé, Walmart) internalizan diseño básico.

Diferenciadores CAVA:
1. Packaging como core (no add-on).
2. Metodología propietaria "Brand-to-Shelf".
3. Casos medibles con ROI documentado.
4. Equipo senior + red freelance especializada.

Amenazas: IA generativa para logos básicos, plantillas Canva, agencias argentinas/colombianas remotas más baratas.""",
        "metadata": {"fuente": "Análisis competitivo interno CAVA", "fecha": "2024-05"}
    },
]

FAQ_CONTENIDO = [
    {
        "titulo": "FAQ: Proceso de Trabajo CAVA",
        "categoria": "faq",
        "contenido": """P: ¿Cuánto dura un proyecto de branding completo?
R: 3-5 meses según alcance. Diagnóstico (3-4 sem), Estrategia (2-3 sem), Identidad (4-6 sem), Aplicaciones (4-8 sem), Manual (2-3 sem). En paralelo.

P: ¿Qué incluye el fee?
R: Investigación, talleres, propuestas (3 conceptos), refinamiento (2 rondas), manual de marca, archivos finales. No incluye: impresión, desarrollo web, fotografía, video, legal.

P: ¿Trabajan con startups sin presupuesto definido?
R: Sí, modalidad "Brand Starter": identidad esencial (logo, paleta, tipografía, guía básica) en 6 semanas, fee fijo $8-12M. Para validar concepto antes de inversión mayor.

P: ¿Garantizan resultados de ventas?
R: No garantizamos ventas (depende de factores externos). Garantizamos: diferenciación clara, coherencia visual/verbal, aplicabilidad técnica, entrega en plazo. Medimos: brand awareness, preferencia, intención de compra pre/post.

P: ¿Pueden solo hacer packaging sin branding?
R: Sí, si la marca ya tiene estrategia definida. Requerimos: manual de marca, objetivos de packaging, specs técnicos, competidores. Fee packaging standalone: $5-25M según complejidad.""",
        "metadata": {"actualizado": "2024-07", "fuente": "Equipo comercial CAVA"}
    },
]

POLITICAS_CONTENIDO = [
    {
        "titulo": "Política de Revisiones y Alcance",
        "categoria": "politica",
        "contenido": """Incluido en fee: 2 rondas de revisiones por fase (identidad, aplicaciones, manual).
Revisiones adicionales: $500.000 c/u (hora senior).
Cambio de alcance (nuevos entregables no cotizados): nueva cotización obligatoria.
Plazo de respuesta cliente: 5 días hábiles por ronda. Si excede → cronograma se extiende automáticamente.
Aprobación final por escrito (email/firma digital) requerida antes de archivos finales.""",
        "metadata": {"version": "3.0", "vigente_desde": "2024-01-01"}
    },
    {
        "titulo": "Política de Confidencialidad y Propiedad Intelectual",
        "categoria": "politica",
        "contenido": """NDA bilateral estándar al inicio (plantilla CAVA).
Propiedad intelectual: Al pago total, cliente recibe derechos de uso ilimitado de entregables finales.
CAVA conserva: derecho de autor moral, uso en portafolio/casos de estudio (anonimizado si cliente requiere), metodologías y herramientas propias.
Archivos fuente (AI, PSD, Figma): Entregados solo si se cotiza explícitamente (adicional $2-5M).
Datos de investigación: Propiedad de CAVA, uso interno para benchmarking anonimizado.""",
        "metadata": {"version": "2.0", "vigente_desde": "2024-01-01"}
    },
]


def main():
    print("[SEED] Iniciando seed de datos sinteticos para CAVA...")

    # 1. Inicializar BD
    db = init_db("data/cava.duckdb")

    # 2. Verificar si ya hay datos
    count = db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0]
    if count > 0:
        print(f"[WARN] BD ya tiene {count} empresas. Saltando seed (usa --force para sobrescribir).")
        return

    # 3. Cargar modelo embeddings
    print("[SEED] Cargando modelo de embeddings...")
    emb = get_embeddings()

    # 4. Insertar empresas
    print(f"[SEED] Insertando {len(EMPRESAS_SINTETICAS)} empresas...")
    empresa_ids = []
    for i, emp in enumerate(EMPRESAS_SINTETICAS, 1):
        emp_data = {
            "id": i,
            "nombre": emp["nombre"],
            "rut": f"{random.randint(10000000, 99999999)}-{random.randint(0,9)}",
            "industria": emp["industria"],
            "tamaño": emp["tamaño"],
            "region": emp["region"],
            "ciudad": emp["ciudad"],
            "sitio_web": emp["sitio_web"],
            "linkedin_url": f"https://linkedin.com/company/{emp['nombre'].lower().replace(' ', '').replace('.', '')}",
            "descripcion": f"Empresa del sector {emp['industria'].lower()} con foco en mercado chileno.",
            "fuente_origen": emp["fuente_origen"],
            "score_calidad": emp["score_calidad"],
            "es_cliente": False
        }
        eid = db.insertar_empresa(emp_data)
        empresa_ids.append(eid)

    # 5. Insertar contactos (1-2 por empresa)
    print("[SEED] Insertando contactos...")
    contacto_id_counter = 1
    for eid in empresa_ids:
        num_contactos = random.randint(1, 2)
        for _ in range(num_contactos):
            db.conn.execute("""
                INSERT INTO contactos (id, empresa_id, nombre, cargo, email, linkedin_url, es_decisor, notas)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                contacto_id_counter,
                eid,
                f"Contacto {contacto_id_counter}",
                random.choice(CARGOS_CONTACTO),
                f"contacto{contacto_id_counter}@empresa{eid}.cl",
                f"https://linkedin.com/in/contacto{contacto_id_counter}",
                random.choice([True, False]),
                "Generado automáticamente para seed"
            ])
            contacto_id_counter += 1

    # 6. Insertar oportunidades (pipeline)
    print("[SEED] Insertando oportunidades...")
    etapa_weights = [w for _, w in ETAPAS_PIPELINE]
    for eid in empresa_ids:
        # 60% de empresas tienen oportunidad activa
        if random.random() < 0.6:
            etapa = random.choices([e for e, _ in ETAPAS_PIPELINE], weights=etapa_weights)[0]
            prob = dict(ETAPAS_PIPELINE)[etapa] + random.randint(-10, 10)
            prob = max(0, min(100, prob))

            # Contacto aleatorio de la empresa
            contactos = db.conn.execute(
                "SELECT id FROM contactos WHERE empresa_id = ?", [eid]
            ).fetchall()
            cid = contactos[0][0] if contactos else None

            valor_base = {"pequeña": 8_000_000, "mediana": 25_000_000, "grande": 80_000_000}
            emp = db.obtener_empresa(eid)
            valor = valor_base.get(emp["tamaño"], 15_000_000) * random.uniform(0.5, 2.0)

            db.insertar_oportunidad({
                "id": len(db.conn.execute("SELECT id FROM oportunidades").fetchall()) + 1,
                "empresa_id": eid,
                "contacto_id": cid,
                "nombre": f"Proyecto {emp['nombre']} - {etapa.replace('_', ' ').title()}",
                "etapa": etapa,
                "valor_estimado": round(valor, 2),
                "probabilidad": prob,
                "fecha_cierre_estimada": (datetime.now() + timedelta(days=random.randint(15, 120))).date(),
                "descripcion": f"Oportunidad de {etapa} para {emp['nombre']}",
                "prioridad": random.choice(PRIORIDADES),
                "asignado_a": "director_comercial"
            })

    # 7. Insertar actividades históricas
    print("[SEED] Insertando actividades...")
    for oport in db.conn.execute("SELECT id FROM oportunidades").fetchall():
        oid = oport[0]
        num_acts = random.randint(2, 6)
        for i in range(num_acts):
            fecha = datetime.now() - timedelta(days=random.randint(1, 60))
            db.registrar_actividad({
                "oportunidad_id": oid,
                "tipo": random.choice(TIPOS_ACTIVIDAD),
                "asunto": f"Actividad {i+1} - {random.choice(['Seguimiento', 'Reunión', 'Envío propuesta', 'Llamada'])}",
                "contenido": f"Detalle de actividad generada automáticamente para seed.",
                "direccion": random.choice(["entrante", "saliente"]),
                "autor": random.choice(["director_comercial", "investigador", "cliente"]),
                "metadata": json.dumps({"generado": True}),
                "fecha_actividad": fecha
            })

    # 8. Insertar documentos de conocimiento CON EMBEDDINGS REALES
    print("[SEED] Insertando documentos de conocimiento con embeddings...")
    all_docs = CASOS_ESTUDIO_CONTENIDO + SOP_COMERCIAL_CONTENIDO + INVESTIGACION_MERCADO_CONTENIDO + FAQ_CONTENIDO + POLITICAS_CONTENIDO

    for i, doc in enumerate(all_docs, 1):
        # Generar embedding real
        embedding = emb.codificar_uno(doc["contenido"])
        # Pad o truncar a 1536 (dimensión objetivo para compatibilidad pgvector)
        if len(embedding) < 1536:
            embedding = embedding + [0.0] * (1536 - len(embedding))
        elif len(embedding) > 1536:
            embedding = embedding[:1536]

        db.insertar_documento_conocimiento(
            titulo=doc["titulo"],
            categoria=doc["categoria"],
            contenido=doc["contenido"],
            metadata=doc.get("metadata", {}),
            embedding=embedding
        )

    # 9. Insertar memoria semántica (hechos clave)
    print("[SEED] Insertando memoria semántica...")
    hechos = [
        ("empresa", "Vinos del Sur Export", "Es cliente CAVA desde 2023, rebranding completado 2024", 1.0, "caso_estudio"),
        ("empresa", "Cervecería Austral Craft", "Cliente CAVA 2024, lanzamiento marca craft patagónica", 1.0, "caso_estudio"),
        ("concepto", "Ley REP Chile", "Responsabilidad Extendida del Productor, exige metas reciclaje packaging", 0.95, "publico"),
        ("concepto", "Brand-to-Shelf", "Metodología propietaria CAVA: estrategia de marca hasta punto de venta", 1.0, "interno"),
        ("competidor", "Punto Rojo", "Agencia branding chilena mid-tier, fuerte en retail", 0.9, "investigacion"),
        ("competidor", "Brandlab", "Agencia branding digital-first, clientes tech/startups", 0.85, "investigacion"),
        ("producto", "Brand Starter", "Producto CAVA para startups: identidad esencial en 6 semanas, fee fijo", 1.0, "interno"),
    ]
    for i, (tipo, nombre, hecho, conf, fuente) in enumerate(hechos, 1):
        emb_hecho = emb.codificar_uno(hecho)
        if len(emb_hecho) < 1536:
            emb_hecho = emb_hecho + [0.0] * (1536 - len(emb_hecho))
        elif len(emb_hecho) > 1536:
            emb_hecho = emb_hecho[:1536]

        db.conn.execute("""
            INSERT INTO memoria_semantica (id, entidad_tipo, entidad_nombre, hecho, confianza, fuente, embedding)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [i, tipo, nombre, hecho, conf, fuente, emb_hecho])

    # 10. Resumen final
    stats = {
        "empresas": db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0],
        "contactos": db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0],
        "oportunidades": db.conn.execute("SELECT COUNT(*) FROM oportunidades").fetchone()[0],
        "actividades": db.conn.execute("SELECT COUNT(*) FROM actividades").fetchone()[0],
        "documentos_conocimiento": db.conn.execute("SELECT COUNT(*) FROM documentos_conocimiento").fetchone()[0],
        "memoria_semantica": db.conn.execute("SELECT COUNT(*) FROM memoria_semantica").fetchone()[0],
        "plantillas": db.conn.execute("SELECT COUNT(*) FROM plantillas").fetchone()[0],
    }

    print("\n[OK] Seed completado. Resumen:")
    for k, v in stats.items():
        print(f"   {k}: {v}")

    db.close()


if __name__ == "__main__":
    main()
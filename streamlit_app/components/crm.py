"""
Componente de explorador de CRM.
Permite navegar por empresas, contactos, oportunidades y documentos de conocimiento.
"""

import unicodedata

import streamlit as st
import streamlit.components.v1 as components
from src.rag.database import CAVADatabase


def _norm_text(s: str) -> str:
    """Normalizar texto: minúsculas y sin tildes (lacteos == Lácteos)."""
    s = unicodedata.normalize("NFD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower()


# Buscador en vivo: plantilla parametrizable (se inyecta en el DOM padre) y
# filtra las filas client-side. Sin Enter, sin tildes, con sugerencias y botón
# de limpiar. Se reutiliza en Empresas, Contactos, Oportunidades y Documentos.
_SEARCH_JS_TEMPLATE = """<!DOCTYPE html>
<html><body>
<script>
(function () {
  const pdoc = window.parent.document;
  const root = pdoc.getElementById('{ROOT_ID}');
  if (!root || root.dataset.init === '1') return;
  root.dataset.init = '1';

  const norm = s => (s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  // Filas consultadas en vivo: el iframe puede cargar antes de que Streamlit
  // termine de renderizar las filas, así que nunca se asume un snapshot único.
  const getCards = () => [...pdoc.querySelectorAll('{ROW_CLASS}')];
  const getNames = () => [...new Set(getCards().map(c => c.dataset.name || ''))].filter(Boolean);

  root.innerHTML = `
    <div style="position:relative;max-width:504px;margin:0 0 12px 0;">
      <div style="display:flex;gap:8px;align-items:center;">
        <input id="crm-q" type="text" placeholder="{PLACEHOLDER}"
          style="flex:1;box-sizing:border-box;background:#121826;color:#e8eaf2;
          border:1px solid #2a3446;border-radius:6px;padding:9px 12px;
          font-size:0.875rem;font-family:inherit;outline:none;" autocomplete="off" />
        <button id="crm-clear" type="button" title="Limpiar búsqueda"
          style="display:none;flex:0 0 auto;width:32px;height:32px;border:1px solid #2a3446;
          border-radius:6px;background:#121826;color:#a5a9b8;font-size:14px;line-height:1;
          cursor:pointer;padding:0;align-items:center;justify-content:center;">
          ✕</button>
      </div>
      <div class="crm-count" style="font-size:0.75rem;color:#6b7280;margin-top:6px;"></div>
      <div class="crm-dd" style="display:none;position:absolute;left:0;right:0;top:100%;
        margin-top:4px;background:#121826;border:1px solid #2a3446;border-radius:6px;
        z-index:9999;max-height:240px;overflow-y:auto;box-shadow:0 8px 24px rgba(0,0,0,0.5);"></div>
    </div>
    <div class="crm-empty" style="display:none;font-size:0.875rem;color:#a5a9b8;margin:8px 0;">
      Sin resultados para la búsqueda.
    </div>`;

  const input = root.querySelector('#crm-q');
  const clearBtn = root.querySelector('#crm-clear');
  const dd = root.querySelector('.crm-dd');
  const count = root.querySelector('.crm-count');
  const empty = root.querySelector('.crm-empty');

  function apply(q) {
    const cards = getCards();
    const nq = norm(q);
    let vis = 0;
    cards.forEach(c => {
      const ok = !nq || norm(c.dataset.search).includes(nq);
      c.style.display = ok ? '' : 'none';
      if (ok) vis++;
    });
    count.textContent = nq ? (vis + ' de ' + cards.length + ' {LABEL_PLURAL}') : (cards.length + ' {LABEL_PLURAL}');
    empty.style.display = (nq && vis === 0) ? 'block' : 'none';
    clearBtn.style.display = nq ? 'flex' : 'none';
  }

  clearBtn.addEventListener('mousedown', (e) => {
    e.preventDefault();
    input.value = '';
    apply('');
    dd.style.display = 'none';
    input.focus();
  });

  input.addEventListener('input', () => {
    const q = input.value;
    apply(q);
    const nq = norm(q);
    dd.innerHTML = '';
    if (q) {
      const matches = getNames().filter(n => norm(n).includes(nq)).slice(0, 8);
      matches.forEach(n => {
        const item = pdoc.createElement('div');
        item.textContent = n;
        item.style.cssText = 'padding:8px 12px;font-size:0.8125rem;color:#e8eaf2;cursor:pointer;' ;
        item.addEventListener('mouseenter', () => { item.style.background = '#1c2436'; });
        item.addEventListener('mouseleave', () => { item.style.background = 'transparent'; });
        item.addEventListener('mousedown', (e) => {
          e.preventDefault();
          input.value = n;
          apply(n);
          dd.style.display = 'none';
        });
        dd.appendChild(item);
      });
      dd.style.display = matches.length ? 'block' : 'none';
    } else {
      dd.style.display = 'none';
    }
  });
  input.addEventListener('blur', () => setTimeout(() => { dd.style.display = 'none'; }, 150));
  input.addEventListener('focus', () => {
    if (input.value) input.dispatchEvent(new Event('input'));
  });

  // Reintentar mientras las filas terminan de renderizarse (máx. ~5s)
  let tries = 0;
  const init = () => {
    apply('');
    if (getCards().length === 0 && tries < 20) { tries++; setTimeout(init, 250); }
  };
  init();
})();
</script>
</body></html>"""


def _search_js(root_id: str, row_class: str, label_singular: str, label_plural: str, placeholder: str) -> str:
    """Generar JS del buscador en vivo con los parámetros de la pestaña."""
    return (
        _SEARCH_JS_TEMPLATE
        .replace("{ROOT_ID}", root_id)
        .replace("{ROW_CLASS}", row_class)
        .replace("{LABEL_SINGULAR}", label_singular)
        .replace("{LABEL_PLURAL}", label_plural)
        .replace("{PLACEHOLDER}", placeholder)
    )


def render_explorar_crm(db: CAVADatabase):
    """
    Renderizar explorador de CRM.

    Args:
        db: Instancia de base de datos CAVADatabase
    """
    # Contadores del header (excluyendo empresas de prueba)
    try:
        n_empresas = db.conn.execute(
            "SELECT COUNT(*) FROM empresas WHERE "
            "LOWER(nombre) NOT LIKE '%test%' AND LOWER(nombre) NOT LIKE '%pytest%' "
            "AND LOWER(nombre) NOT LIKE '%demo%' AND LOWER(nombre) NOT LIKE '%dummy%' "
            "AND LOWER(nombre) NOT LIKE '%fixture%'"
        ).fetchone()[0]
        n_oportunidades = db.conn.execute(
            "SELECT COUNT(*) FROM v_pipeline_completo WHERE "
            "LOWER(empresa_nombre) NOT LIKE '%test%' AND LOWER(empresa_nombre) NOT LIKE '%pytest%' "
            "AND LOWER(empresa_nombre) NOT LIKE '%demo%' AND LOWER(empresa_nombre) NOT LIKE '%dummy%' "
            "AND LOWER(empresa_nombre) NOT LIKE '%fixture%'"
        ).fetchone()[0]
        n_contactos = db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0]
        n_documentos = db.conn.execute("SELECT COUNT(*) FROM documentos_conocimiento").fetchone()[0]
    except Exception:
        n_empresas = n_oportunidades = n_contactos = n_documentos = 0

    st.markdown(
        '<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.25rem 0; text-align:center;">'
        "Explorar CRM</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div style="font-size:0.8125rem;color:#9ca3af;margin:0 0 1rem 0;text-align:center;">'
        f'{n_empresas} empresas · {n_oportunidades} oportunidades · {n_contactos} contactos · {n_documentos} documentos'
        f'</div>',
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Empresas", "Contactos", "Oportunidades", "Documentos Conocimiento"]
    )

    with tab1:
        try:
            empresas = db.buscar_empresas(limite=50)
        except Exception as e:
            st.error(f"Error cargando empresas: {e}")
            empresas = []
        # Excluir empresas de prueba (contaminan la vista real)
        empresas = [
            emp for emp in empresas
            if not any(p in str(emp.get("nombre", "")).lower()
                       for p in ("test", "pytest", "demo", "dummy", "fixture"))
        ]

        # Ordenar por Score descendente (los mejores leads primero)
        empresas.sort(key=lambda e: float(e.get("score_calidad") or 0), reverse=True)

        if not empresas:
            st.info("Sin empresas registradas.")
        else:
            # Badge de score con color semántico: verde >=80, ámbar 60-79, gris <60
            def _badge_score(score: float) -> str:
                if score >= 80:
                    color, bg, borde = "#4ade80", "rgba(74,222,128,0.12)", "rgba(74,222,128,0.35)"
                elif score >= 60:
                    color, bg, borde = "#fbbf24", "rgba(251,191,36,0.12)", "rgba(251,191,36,0.35)"
                else:
                    color, bg, borde = "#9ca3af", "rgba(156,163,175,0.12)", "rgba(156,163,175,0.35)"
                return (
                    f'<span style="display:inline-block;background:{bg};color:{color};'
                    f'border:1px solid {borde};border-radius:999px;padding:2px 10px;'
                    f'font-size:0.75rem;font-weight:600;">{score:.0f}</span>'
                )

            cards = []
            for emp in empresas:
                score = float(emp.get("score_calidad") or 0)
                region = emp.get("region") or "—"
                ciudad = emp.get("ciudad") or ""
                ubic = f"{ciudad}, {region}".strip(", ") if ciudad else region
                tam = emp.get("tamaño") or "—"
                ind = emp.get("industria") or "—"
                # Texto de búsqueda normalizado (sin tildes) para match flexible
                searchable = _norm_text(f"{emp.get('nombre', '')} {ind} {ciudad} {region}")
                cards.append(
                    f'<div class="crm-card" data-name="{emp.get("nombre", "")}" data-search="{searchable}" '
                    'style="background:#121826;border:1px solid #2a3446;'
                    'border-radius:6px;padding:14px 16px;height:100%;box-sizing:border-box;">'
                    '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">'
                    f'<div style="font-weight:700;font-size:0.9375rem;color:#e8eaf2;line-height:1.3;">{emp.get("nombre", "—")}</div>'
                    f'{_badge_score(score)}'
                    '</div>'
                    f'<div style="font-size:0.75rem;color:#a5a9b8;margin-top:6px;">{ind} · {tam} · {ubic}</div>'
                    f'<div style="font-size:0.75rem;color:#6b7280;margin-top:10px;line-height:1.45;">{emp.get("descripcion", "")}</div>'
                    '</div>'
                )

            # Ancla para el buscador (se inyecta desde el iframe del componente)
            st.markdown('<div id="crm-search-root"></div>', unsafe_allow_html=True)

            # Cuadrícula ecuanime 3 columnas: un solo grid con celdas 1fr —
            # todas las filas quedan con la misma altura entre sí.
            st.markdown(
                '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;align-items:stretch;">'
                + "".join(cards) + "</div>",
                unsafe_allow_html=True,
            )

            # Buscador en vivo: filtra mientras se escribe (sin Enter), ignora
            # tildes/mayúsculas y muestra sugerencias de nombres. Todo corre
            # en el navegador (client-side) sobre las cards ya renderizadas.
            components.html(_search_js("crm-search-root", ".crm-card", "empresa", "empresas", "Buscar por nombre, industria o ciudad…"), height=0, scrolling=False)

    with tab2:
        try:
            rows = db.conn.execute(
                """
                SELECT c.id, c.empresa_id, c.nombre, c.cargo, e.nombre AS empresa_nombre,
                       c.email, c.telefono, c.linkedin_url, c.es_decisor, c.notas,
                       c.fecha_creacion
                FROM contactos c
                LEFT JOIN empresas e ON c.empresa_id = e.id
                ORDER BY c.fecha_creacion DESC LIMIT 50
                """
            ).fetchall()
            cols = [desc[0] for desc in db.conn.description]
            contactos = [dict(zip(cols, r)) for r in rows]
            # Excluir contactos de empresas de prueba
            contactos = [
                c for c in contactos
                if not any(p in str(c.get("empresa_nombre", "")).lower()
                           for p in ("test", "pytest", "demo", "dummy", "fixture"))
            ]
        except Exception as e:
            st.error(f"Error cargando contactos: {e}")
            contactos = []

        if not contactos:
            st.info("Sin contactos registrados.")
        else:
            # Buscador en vivo para contactos (arriba de la lista; el JS consulta
            # las filas en vivo con reintentos, así el orden de render no importa)
            st.markdown('<div id="crm-search-contactos"></div>', unsafe_allow_html=True)
            components.html(_search_js("crm-search-contactos", ".crm-row-contactos", "contacto", "contactos", "Buscar por nombre, cargo o empresa…"), height=0, scrolling=False)

            for c in contactos:
                cid = c.get("id", "—")
                nombre = c.get("nombre", "—")
                cargo = c.get("cargo") or "—"
                empresa = c.get("empresa_nombre") or "—"
                es_decisor = bool(c.get("es_decisor"))
                decisor_badge = (
                    '<span style="display:inline-block;background:rgba(74,222,128,0.12);'
                    'color:#4ade80;border:1px solid rgba(74,222,128,0.35);border-radius:999px;'
                    'padding:1px 8px;font-size:0.7rem;font-weight:600;">Decisor</span>'
                    if es_decisor else ""
                )
                searchable = _norm_text(f"{nombre} {cargo} {empresa}")
                st.markdown(
                    f'<div class="crm-row-contactos" data-search="{searchable}" data-name="{nombre}" style="display:flex;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #2a3446;background:#121826;">'
                    f'<div style="font-weight:700;font-size:0.875rem;color:#e8eaf2;">{nombre}</div>'
                    f'<div style="font-size:0.8125rem;color:#9ca3af;">{cargo}</div>'
                    f'<div style="font-size:0.8125rem;color:#a5a9b8;">{empresa}</div>'
                    f'{decisor_badge}'
                    f'<div style="margin-left:auto;"></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                with st.expander(f"Detalle #{cid}", expanded=False):
                    st.json({k: v for k, v in c.items() if k != "_vp"})

    with tab3:
        try:
            pipeline = db.obtener_pipeline()
        except Exception as e:
            st.error(f"Error cargando oportunidades: {e}")
            pipeline = []
        # Excluir oportunidades de prueba (contaminan la vista real)
        pipeline = [
            o for o in pipeline
            if not any(p in str(o.get("empresa_nombre", "")).lower()
                       for p in ("test", "pytest", "demo", "dummy", "fixture"))
        ]
        # Valor ponderado = valor_estimado * probabilidad / 100
        for o in pipeline:
            o["_vp"] = float(o.get("valor_estimado", 0) or 0) * (float(o.get("probabilidad", 0) or 0) / 100)
        # Ordenar por valor ponderado descendente (las mejores oportunidades primero)
        pipeline.sort(key=lambda o: o["_vp"], reverse=True)

        if not pipeline:
            st.info("Sin oportunidades registradas.")
        else:
            # Vocabulario de etapas igual al Kanban del Dashboard
            _ETAPA_LABELS = {
                "nuevo": "Nuevo",
                "contactado": "Contactado",
                "reunion": "Reunion",
                "propuesta": "Propuesta",
                "negociacion": "Negociacion",
                "cerrado_ganado": "Cerrado ganado",
                "cerrado_perdido": "Cerrado perdido",
            }
            _ETAPA_COLORS = {
                "nuevo": ("#60a5fa", "rgba(96,165,250,0.12)", "rgba(96,165,250,0.35)"),
                "contactado": ("#3b82f6", "rgba(59,130,246,0.12)", "rgba(59,130,246,0.35)"),
                "reunion": ("#8b5cf6", "rgba(139,92,246,0.12)", "rgba(139,92,246,0.35)"),
                "propuesta": ("#fbbf24", "rgba(251,191,36,0.12)", "rgba(251,191,36,0.35)"),
                "negociacion": ("#f59e0b", "rgba(245,158,11,0.12)", "rgba(245,158,11,0.35)"),
                "cerrado_ganado": ("#4ade80", "rgba(74,222,128,0.12)", "rgba(74,222,128,0.35)"),
                "cerrado_perdido": ("#9ca3af", "rgba(156,163,175,0.12)", "rgba(156,163,175,0.35)"),
            }

            def _fmt_compacto(v) -> str:
                """Formato compacto de montos: $31.4M / $850K."""
                v = float(v)
                av = abs(v)
                if av >= 1e9:
                    return f"${v/1e9:,.1f}B"
                if av >= 1e6:
                    return f"${v/1e6:,.1f}M"
                if av >= 1e3:
                    return f"${v/1e3:,.0f}K"
                return f"${v:,.0f}"

            def _badge_etapa(etapa: str) -> str:
                label = _ETAPA_LABELS.get(etapa, etapa.replace("_", " ").title())
                color, bg, borde = _ETAPA_COLORS.get(
                    etapa, ("#9ca3af", "rgba(156,163,175,0.12)", "rgba(156,163,175,0.35)")
                )
                return (
                    f'<span style="display:inline-block;background:{bg};color:{color};'
                    f'border:1px solid {borde};border-radius:999px;padding:2px 10px;'
                    f'font-size:0.75rem;font-weight:600;">{label}</span>'
                )

            filas = []
            for opp in pipeline:
                oid = opp.get("oportunidad_id", "N/A")
                empresa = opp.get("empresa_nombre", "—")
                etapa = opp.get("etapa", "nuevo")
                vp = float(opp.get("_vp", 0))
                prob = float(opp.get("probabilidad", 0) or 0)
                fecha = opp.get("fecha_cierre_estimada", "—") or "—"
                searchable = _norm_text(f"{empresa} {etapa}")
                filas.append(
                    f'<div class="crm-row-oportunidades" data-search="{searchable}" data-name="{empresa} - {etapa}" style="display:flex;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #2a3446;background:#121826;">'
                    f'<div style="font-weight:700;font-size:0.875rem;color:#e8eaf2;">#{oid} {empresa}</div>'
                    f'{_badge_etapa(etapa)}'
                    f'<div style="margin-left:auto;display:flex;align-items:center;gap:8px;font-size:0.8125rem;color:#9ca3af;">'
                    f'<span style="color:#e8eaf2;font-weight:600;">{_fmt_compacto(vp)}</span>'
                    f'<span>{prob:.0f}%</span>'
                    f'<span>{fecha}</span>'
                    f'</div>'
                    f'</div>'
                )

            # Buscador en vivo para oportunidades
            st.markdown('<div id="crm-search-oportunidades"></div>', unsafe_allow_html=True)
            components.html(_search_js("crm-search-oportunidades", ".crm-row-oportunidades", "oportunidad", "oportunidades", "Buscar por empresa o etapa…"), height=0, scrolling=False)

            st.markdown(
                '<div style="display:flex;flex-direction:column;gap:0;">' + "".join(filas) + "</div>",
                unsafe_allow_html=True,
            )

    with tab4:
        try:
            rows = db.conn.execute(
                "SELECT id, titulo, categoria, fecha_creacion FROM documentos_conocimiento ORDER BY fecha_creacion DESC LIMIT 20"
            ).fetchall()
            cols = [desc[0] for desc in db.conn.description]
            documentos = [dict(zip(cols, r)) for r in rows]
        except Exception as e:
            st.error(f"Error cargando documentos: {e}")
            documentos = []

        if not documentos:
            st.info("Sin documentos de conocimiento registrados.")
        else:
            # Buscador en vivo para documentos (arriba de la lista; el JS consulta
            # las filas en vivo con reintentos, así el orden de render no importa)
            st.markdown('<div id="crm-search-documentos"></div>', unsafe_allow_html=True)
            components.html(_search_js("crm-search-documentos", ".crm-row-documentos", "documento", "documentos", "Buscar por título o categoría…"), height=0, scrolling=False)

            for d in documentos:
                did = d.get("id", "—")
                titulo = d.get("titulo", "—")
                categoria = d.get("categoria") or "—"
                fecha = d.get("fecha_creacion", "—") or "—"
                if hasattr(fecha, "strftime"):
                    fecha = fecha.strftime("%Y-%m-%d")
                searchable = _norm_text(f"{titulo} {categoria}")
                st.markdown(
                    f'<div class="crm-row-documentos" data-search="{searchable}" data-name="{titulo}" style="display:flex;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #2a3446;background:#121826;">'
                    f'<div style="font-weight:700;font-size:0.875rem;color:#e8eaf2;">{titulo}</div>'
                    f'<div style="font-size:0.8125rem;color:#9ca3af;">{categoria}</div>'
                    f'<div style="margin-left:auto;display:flex;align-items:center;gap:8px;font-size:0.8125rem;color:#a5a9b8;">'
                    f'<span>{fecha}</span>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                with st.expander(f"Detalle #{did}", expanded=False):
                    st.json(d)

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


# Buscador en vivo: se inyecta en el DOM padre (mismo origen) y filtra las
# cards client-side. Sin Enter, sin tildes, con sugerencias al escribir.
_SEARCH_JS = """
<!DOCTYPE html>
<html><body>
<script>
(function () {
  const pdoc = window.parent.document;
  const root = pdoc.getElementById('crm-search-root');
  if (!root || root.dataset.init === '1') return;
  root.dataset.init = '1';

  const cards = [...pdoc.querySelectorAll('.crm-card')];
  if (!cards.length) return;
  const norm = s => (s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  const names = [...new Set(cards.map(c => c.dataset.name || ''))].filter(Boolean);

  root.innerHTML = `
    <div style="position:relative;max-width:504px;margin:0 0 12px 0;">
      <div style="display:flex;gap:8px;align-items:center;">
        <input id="crm-q" type="text" placeholder="Buscar por nombre, industria o ciudad…"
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
    const nq = norm(q);
    let vis = 0;
    cards.forEach(c => {
      const ok = !nq || norm(c.dataset.search).includes(nq);
      c.style.display = ok ? '' : 'none';
      if (ok) vis++;
    });
    count.textContent = nq ? (vis + ' de ' + cards.length + ' empresas') : (cards.length + ' empresas');
    empty.style.display = (nq && vis === 0) ? 'block' : 'none';
    clearBtn.style.display = nq ? 'flex' : 'none';
  }

  clearBtn.addEventListener('mousedown', (e) => {
    e.preventDefault(); // evita perder el foco del input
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
      const matches = names.filter(n => norm(n).includes(nq)).slice(0, 8);
      matches.forEach(n => {
        const item = pdoc.createElement('div');
        item.textContent = n;
        item.style.cssText = 'padding:8px 12px;font-size:0.8125rem;color:#e8eaf2;cursor:pointer;';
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

  apply('');
})();
</script>
</body></html>
"""


def render_explorar_crm(db: CAVADatabase):
    """
    Renderizar explorador de CRM.

    Args:
        db: Instancia de base de datos CAVADatabase
    """
    st.markdown(
        '<div style="font-size:2rem; font-weight:700; letter-spacing:-0.02em; color:#e8eaf2; margin:0 0 0.5rem 0; text-align:center;">'
        "Explorar CRM</div>",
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
            components.html(_SEARCH_JS, height=0, scrolling=False)

    with tab2:
        try:
            rows = db.conn.execute(
                "SELECT * FROM contactos ORDER BY fecha_creacion DESC LIMIT 50"
            ).fetchall()
            cols = [desc[0] for desc in db.conn.description]
            for c in rows:
                st.json(dict(zip(cols, c)))
        except Exception as e:
            st.error(f"Error cargando contactos: {e}")

    with tab3:
        try:
            pipeline = db.obtener_pipeline()
        except Exception as e:
            st.error(f"Error cargando oportunidades: {e}")
            pipeline = []
        for opp in pipeline:
            with st.expander(
                f"#{opp.get('oportunidad_id', 'N/A')} {opp.get('empresa_nombre', 'N/A')} - {opp.get('etapa', 'N/A')}"
            ):
                st.json(opp)

    with tab4:
        try:
            rows = db.conn.execute(
                "SELECT id, titulo, categoria, fecha_creacion FROM documentos_conocimiento ORDER BY fecha_creacion DESC LIMIT 20"
            ).fetchall()
            cols = [desc[0] for desc in db.conn.description]
            for d in rows:
                st.json(dict(zip(cols, d)))
        except Exception as e:
            st.error(f"Error cargando documentos: {e}")

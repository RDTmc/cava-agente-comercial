"""Sidebar estilo Linear.app — UNA SOLO LINEA HTML, CERO elementos intermedios."""

import streamlit as st
from src.rag.database import CAVADatabase


_NAV = [
    ("chat",       ":material/chat: Chat"),
    ("dashboard",  ":material/dashboard: Dashboard"),
    ("metrics",    ":material/insights: Metrics"),
    ("crm",        ":material/database: CRM"),
]


def render_sidebar(db: CAVADatabase) -> str:
    pagina_actual = st.session_state.get("pagina_activa", "Chat")
    page_map = {"chat": "Chat", "dashboard": "Dashboard", "metrics": "Metricas", "crm": "CRM"}

    try:
        empresas = db.conn.execute("SELECT COUNT(*) FROM empresas").fetchone()[0]
    except Exception:
        empresas = "—"
    try:
        opps = db.conn.execute(
            "SELECT COUNT(*) FROM oportunidades WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
        ).fetchone()[0]
    except Exception:
        opps = "—"
    try:
        contactos = db.conn.execute("SELECT COUNT(*) FROM contactos").fetchone()[0]
    except Exception:
        contactos = "—"
    try:
        row = db.conn.execute(
            "SELECT SUM(valor_estimado) FROM oportunidades "
            "WHERE etapa NOT IN ('cerrado_ganado','cerrado_perdido')"
        ).fetchone()
        val = row[0] if row and row[0] else 0
        pipeline = f"${val:,.0f}"
    except Exception:
        pipeline = "—"

    # NAVEGACION — TODO EN UNA SOLA STRING SIN BREAKS, DIVS, SPANS INTERMEDIOS
    nav_items = []
    for key, label in _NAV:
        activado = pagina_actual == page_map[key]
        bg = "rgba(255,255,255,0.08)" if activado else "transparent"
        c = "#ffffff" if activado else "#9ca3af"
        fw = "600" if activado else "400"
        onclick = (
            f"void(parent.postMessage({{__streamlit_callback__:true,data:"
            f"{{page:'{page_map[key]}'}}}},'*'))"
        )
        nav_items.append(
            '<span onclick="' + onclick + '" style="display:inline;padding:2px 4px;margin:0;'
            'background:' + bg + ';color:' + c + ';font-size:0.7rem;font-weight:' + fw + ';'
            'border-radius:3px;cursor:pointer;" onmouseover="this.style.background=\'rgba(255,255,255,0.05)\';'
            'this.style.color=\'#fff\'" onmouseout="this.style.background=\'' + bg + '\';'
            'this.style.color=\'' + c + '\'">' + label + '</span>'
        )

    # TODO JUNTO: logo + nav + stats PEGADOS SIN breaks ni separadores
    html = (
        '<b style="font-size:0.9rem;color:#fff;">CAVA</b>'
        '<span style="font-size:0.5rem;color:#4b5060;margin-left:3px;">Agente Comercial</span>'
        ''.join(nav_items)
        '<br><span style="font-size:0.45rem;color:#4b5060;">'
        + f'{empresas}E {opps}O {contactos}C {pipeline}P' + '</span>'
    )

    st.sidebar.markdown(html, unsafe_allow_html=True)
    st.sidebar.caption('v0.2')

    return st.session_state.get("pagina_activa", "Chat")

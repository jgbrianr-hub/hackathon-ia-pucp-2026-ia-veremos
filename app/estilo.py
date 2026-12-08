"""
Estilo visual de Ventana de Cumbre: cabecera tipo boletín de montaña, tarjetas y grillas de colores.
Solo presentación; la lógica está en montana.py.
"""
from html import escape

import streamlit as st

COLOR = {0: "#2f9e62", 1: "#e3a21a", 2: "#d2453d", 3: "#9aa5b1"}
FONDO = {0: "#e3f4ea", 1: "#fdf1d6", 2: "#fadcd9", 3: "#eef1f4"}
TEXTO = {0: "Favorable", 1: "Precaución", 2: "No recomendable", 3: "Sin ventana"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stDataFrame { font-family: 'Inter', system-ui, sans-serif; }
.block-container { padding-top: 3.2rem; max-width: 1250px; }
section[data-testid="stSidebar"] { background: #0f2238; }
section[data-testid="stSidebar"] * { color: #e6edf5 !important; }
section[data-testid="stSidebar"] [data-testid="stSelectbox"] input,
section[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] * {
    color: #0f2238 !important; -webkit-text-fill-color: #0f2238 !important; font-weight: 600; }
h1, h2, h3 { color: #0f2238; letter-spacing: -0.01em; }
button[data-baseweb="tab"] p { font-size: 1.02rem; font-weight: 600; }
div[data-testid="stMetric"] { background: #ffffff; border: 1px solid #e3e8ee; border-radius: 12px;
    padding: 12px 16px; }
div[data-testid="stMetricLabel"] p { color: #5b6b7c; font-weight: 600; }

.vc-head { position: relative; overflow: hidden; border-radius: 16px; padding: 26px 30px 22px 30px;
    background: linear-gradient(120deg, #0f2238 0%, #17406b 55%, #2b6f9e 100%); color: #fff; margin-bottom: 18px; }
.vc-head svg { position: absolute; right: 0; bottom: 0; width: 62%; height: 100%; opacity: 0.9; }
.vc-head .vc-eyebrow { font-size: 0.78rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
    color: #9cc7e6; }
.vc-head .vc-title { font-size: 2.3rem; font-weight: 800; margin: 4px 0 2px 0; position: relative; }
.vc-head .vc-sub { font-size: 0.98rem; color: #d3e3f1; position: relative; max-width: 560px; }
.vc-head .vc-meta { margin-top: 14px; font-size: 0.82rem; color: #b8d1e6; position: relative; }

.vc-hero { border-radius: 14px; padding: 18px 22px; margin: 6px 0 16px 0; border-left: 8px solid; }
.vc-hero .k { font-size: 0.78rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; opacity: 0.75; }
.vc-hero .v { font-size: 1.65rem; font-weight: 800; color: #0f2238; margin-top: 2px; }
.vc-hero .d { font-size: 1rem; color: #33475b; margin-top: 2px; }

.vc-pill { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 700;
    color: #fff; white-space: nowrap; }
table.vc { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 0.92rem; background: #fff;
    border: 1px solid #e3e8ee; border-radius: 12px; overflow: hidden; }
table.vc th { background: #f4f7fa; color: #5b6b7c; font-weight: 700; font-size: 0.75rem; text-transform: uppercase;
    letter-spacing: 0.06em; text-align: left; padding: 10px 12px; border-bottom: 1px solid #e3e8ee; }
table.vc td { padding: 10px 12px; border-bottom: 1px solid #eef1f4; color: #1d2b3a; vertical-align: middle; }
table.vc tr:last-child td { border-bottom: none; }
table.vc .rank { font-weight: 800; color: #9aa5b1; width: 28px; }
table.vc .ruta { font-weight: 700; color: #0f2238; }
table.vc .alt { display: block; font-size: 0.78rem; color: #7b8a99; font-weight: 500; }
table.vc .num { font-variant-numeric: tabular-nums; font-weight: 600; white-space: nowrap; }
table.vc .lim { color: #5b6b7c; font-size: 0.86rem; }
table.vc td.dia { text-align: center; font-weight: 700; font-variant-numeric: tabular-nums; border-left: 3px solid #fff; }
table.vc th.dia { text-align: center; }
.vc-leyenda { font-size: 0.82rem; color: #5b6b7c; margin: 8px 0 4px 0; }
.vc-leyenda span { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin: 0 4px -1px 12px; }
</style>
"""

MONTANA_SVG = """
<svg viewBox="0 0 600 160" preserveAspectRatio="xMaxYMax slice" xmlns="http://www.w3.org/2000/svg">
  <polygon points="0,160 70,92 115,118 190,40 232,78 270,58 330,112 372,70 420,20 470,80 510,62 560,104 600,86 600,160"
           fill="#ffffff" fill-opacity="0.08"/>
  <polygon points="0,160 90,118 150,134 230,84 290,122 350,96 410,128 470,100 540,132 600,116 600,160"
           fill="#ffffff" fill-opacity="0.10"/>
  <polygon points="420,20 404,42 414,40 420,48 428,38 437,44" fill="#ffffff" fill-opacity="0.55"/>
  <polygon points="190,40 178,58 188,55 194,62 200,54" fill="#ffffff" fill-opacity="0.45"/>
</svg>
"""


def aplicar():
    st.markdown(CSS, unsafe_allow_html=True)


def cabecera(titulo, subtitulo, meta):
    st.markdown(
        f'<div class="vc-head">{MONTANA_SVG}<div class="vc-eyebrow">Boletín de montaña · Cordillera Blanca</div>'
        f'<div class="vc-title">{escape(titulo)}</div><div class="vc-sub">{escape(subtitulo)}</div>'
        f'<div class="vc-meta">{escape(meta)}</div></div>', unsafe_allow_html=True)


def tarjeta(etiqueta, valor, detalle, nivel):
    st.markdown(
        f'<div class="vc-hero" style="background:{FONDO[nivel]};border-color:{COLOR[nivel]}">'
        f'<div class="k" style="color:{COLOR[nivel]}">{escape(etiqueta)}</div>'
        f'<div class="v">{escape(valor)}</div><div class="d">{escape(detalle)}</div></div>',
        unsafe_allow_html=True)


def pastilla(nivel, texto=None):
    return f'<span class="vc-pill" style="background:{COLOR[nivel]}">{escape(texto or TEXTO[nivel])}</span>'


def leyenda():
    st.markdown('<div class="vc-leyenda">' + "".join(
        f'<span style="background:{COLOR[k]}"></span>{TEXTO[k]}' for k in (0, 1, 2)) + "</div>",
        unsafe_allow_html=True)


def tabla_rutas(filas):
    """filas: dicts con ruta, altura, nivel, ventana, st, viento, limitante."""
    cuerpo = "".join(
        f'<tr><td class="rank">{k}</td>'
        f'<td class="ruta">{escape(f["ruta"])}<span class="alt">celda a ~{f["altura"]:,.0f} m</span></td>'
        f'<td>{pastilla(f["nivel"])}</td><td class="num">{escape(f["ventana"])}</td>'
        f'<td class="num">{escape(f["st"])}</td><td class="num">{escape(f["viento"])}</td>'
        f'<td class="lim">{escape(f["limitante"])}</td></tr>'
        for k, f in enumerate(filas, 1))
    st.markdown(
        '<table class="vc"><thead><tr><th>#</th><th>Ruta</th><th>Estado</th><th>Mejor ventana</th>'
        '<th>Sensación mín.</th><th>Viento máx.</th><th>Lo más limitante</th></tr></thead>'
        f'<tbody>{cuerpo}</tbody></table>', unsafe_allow_html=True)


def grilla_dias(rutas, dias, celdas):
    """celdas[ruta][dia] = (nivel, 'HH:00') o None."""
    cab = "".join(f'<th class="dia">{escape(d)}</th>' for d in dias)
    filas = ""
    for r in rutas:
        tds = ""
        for d in dias:
            c = celdas[r].get(d)
            if c is None:
                tds += f'<td class="dia" style="background:{FONDO[3]};color:#9aa5b1">–</td>'
            else:
                tds += (f'<td class="dia" style="background:{FONDO[c[0]]};color:{COLOR[c[0]]}">'
                        f'{escape(c[1])}</td>')
        filas += f'<tr><td class="ruta">{escape(r)}</td>{tds}</tr>'
    st.markdown(f'<table class="vc"><thead><tr><th>Ruta</th>{cab}</tr></thead><tbody>{filas}</tbody></table>',
                unsafe_allow_html=True)

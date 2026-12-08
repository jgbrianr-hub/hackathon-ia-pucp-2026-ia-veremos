"""
Mapa interactivo de la cordillera: la grilla de 3 km de nuestro modelo sobre un mapa real.
Usa pydeck (incluido con Streamlit) y el mapa base de CARTO, que no requiere clave.
"""
import numpy as np
import pydeck as pdk
from matplotlib import colormaps

import montana as mt

CAPAS = {
    "Riesgo": None,
    "Sensación térmica": ("ST", "°C", "coolwarm"),
    "Viento": ("viento_kmh", "km/h", "YlOrRd"),
    "Temperatura": ("T", "°C", "coolwarm"),
    "Humedad": ("RH", "%", "Blues"),
}
RIESGO_RGB = {0: [47, 158, 98], 1: [227, 162, 26], 2: [210, 69, 61]}
AJUSTE_ETIQUETA = {"Laguna Parón": [-10, 0], "Refugio Perú (Pisco)": [10, -10], "Laguna 69 / Llanganuco": [10, 10]}
TEXTO_RIESGO = {0: "Favorable", 1: "Precaución", 2: "No recomendable"}


def _celdas(static):
    lats = [float(x) for x in static["wrf_lats"]]
    lons = [float(x) for x in static["wrf_lons"]]
    dla, dlo = float(np.median(np.diff(lats))) / 2, float(np.median(np.diff(lons))) / 2
    return lats, lons, dla, dlo


def datos_celdas(Yk, static, capa):
    """Una fila por celda de 3 km con su polígono, color y valores para el tooltip."""
    v = mt.variables(Yk)
    v["viento_kmh"] = v["viento"] * 3.6
    riesgo = mt.nivel_riesgo(v["ST"], v["viento"], v["RH"])
    lats, lons, dla, dlo = _celdas(static)
    if CAPAS[capa] is None:
        rgb = np.array([RIESGO_RGB[r] for r in riesgo.ravel()]).reshape(*riesgo.shape, 3)
        rango = None
    else:
        clave, _, cmap = CAPAS[capa]
        x = v[clave]
        lo, hi = float(np.nanpercentile(x, 2)), float(np.nanpercentile(x, 98))
        if clave in ("ST", "T"):                       # centrar el color en 0 °C
            m = max(abs(lo), abs(hi)); lo, hi = -m, m
        z = np.clip((x - lo) / (hi - lo + 1e-9), 0, 1)
        rgb = (colormaps[cmap](z)[..., :3] * 255).astype(int)
        rango = (lo, hi, CAPAS[capa][1], cmap)
    filas = []
    for i, la in enumerate(lats):
        for j, lo_ in enumerate(lons):
            filas.append({
                "poly": [[lo_ - dlo, la - dla], [lo_ + dlo, la - dla], [lo_ + dlo, la + dla], [lo_ - dlo, la + dla]],
                "color": [int(c) for c in rgb[i, j]] + [150],
                "alt": f"{static['dem'][i, j]:,.0f}",
                "estado": TEXTO_RIESGO[int(riesgo[i, j])],
                "T": f"{v['T'][i, j]:.1f}", "ST": f"{v['ST'][i, j]:.1f}",
                "viento": f"{v['viento_kmh'][i, j]:.0f}", "RH": f"{v['RH'][i, j]:.0f}",
            })
    return filas, rango


def deck(Yk, static, capa, ruta_sel=None):
    filas, rango = datos_celdas(Yk, static, capa)
    rutas = [{"nombre": n.split(" (")[0] if n != ruta_sel else n, "pos": [float(lo), float(la)],
              "anchor": "end" if n.startswith("Laguna Parón") else "start",
              "off": AJUSTE_ETIQUETA.get(n, [10, 0])}
             for n, (la, lo) in mt.RUTAS.items()]
    capas = [
        pdk.Layer("PolygonLayer", filas, get_polygon="poly", get_fill_color="color", stroked=False,
                  pickable=True, auto_highlight=True, highlight_color=[255, 255, 255, 90]),
        pdk.Layer("ScatterplotLayer", rutas, get_position="pos", get_radius=900, radius_min_pixels=5,
                  get_fill_color=[255, 255, 255], get_line_color=[15, 34, 56], line_width_min_pixels=2,
                  stroked=True, pickable=False),
        pdk.Layer("TextLayer", rutas, get_position="pos", get_text="nombre", get_size=12,
                  get_color=[15, 34, 56], get_text_anchor="anchor", get_alignment_baseline="'center'",
                  get_pixel_offset="off", font_weight=700,
                  character_set="'auto'", background=True, get_background_color=[255, 255, 255, 215],
                  background_padding=[3, 1]),
    ]
    tooltip = {"html": "<b>Celda de 3 km · {alt} m</b><br/>{estado}<br/>Temperatura {T} °C · sensación {ST} °C"
                       "<br/>Viento {viento} km/h · humedad {RH} %",
               "style": {"backgroundColor": "#0f2238", "color": "white", "fontSize": "12px"}}
    vista = pdk.ViewState(latitude=-9.38, longitude=-77.55, zoom=8.35, pitch=0)
    return pdk.Deck(layers=capas, initial_view_state=vista, tooltip=tooltip,
                    map_provider="carto", map_style=pdk.map_styles.CARTO_ROAD), rango


def leyenda_html(rango):
    if rango is None:
        return ('<div class="vc-leyenda">' + "".join(
            f'<span style="background:rgb({c[0]},{c[1]},{c[2]})"></span>{TEXTO_RIESGO[k]}'
            for k, c in RIESGO_RGB.items()) + "</div>")
    lo, hi, unidad, cmap = rango
    stops = ", ".join(
        "rgb({},{},{})".format(*(np.array(colormaps[cmap](t)[:3]) * 255).astype(int)) for t in np.linspace(0, 1, 7))
    return (f'<div class="vc-leyenda" style="display:flex;align-items:center;gap:8px">{lo:.0f} {unidad}'
            f'<div style="width:220px;height:10px;border-radius:5px;background:linear-gradient(90deg,{stops})"></div>'
            f'{hi:.0f} {unidad}</div>')

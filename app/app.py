"""
Ventana de Cumbre · Cordillera Blanca
El pronóstico a 3 km que necesita un andinista para decidir cuándo salir.

    streamlit run app/app.py

Flujo: GFS actual (Open-Meteo, 27 km) -> nuestro modelo de Kaggle (3 km) -> sensación térmica,
viento y humedad en la ruta -> mejor ventana para salir + parte para WhatsApp.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

APP = Path(__file__).resolve().parent
RAIZ = APP.parent
sys.path.insert(0, str(APP))

from gfs_forecast import get_gfs_forecast, make_windows  # noqa: E402
from modelo import Modelo, interpolar_gfs  # noqa: E402
import montana as mt  # noqa: E402

st.set_page_config(page_title="Ventana de Cumbre · Cordillera Blanca", page_icon="⛰️", layout="wide")

STATIC_PATH = RAIZ / "data" / "static.npz"
CACHE = APP / "gfs_cache.npz"
HORAS_CONTEXTO = 2


@st.cache_resource
def cargar_static():
    if not STATIC_PATH.exists():
        st.error(f"No encuentro {STATIC_PATH}. Baja la data de Kaggle a data/ (ver README).")
        st.stop()
    return dict(np.load(STATIC_PATH))


@st.cache_resource
def cargar_modelo(_static):
    return Modelo(_static)


@st.cache_data(ttl=3600, show_spinner="Descargando el GFS y aplicando nuestro modelo…")
def downscaling(horas):
    static = cargar_static()
    X, t = get_gfs_forecast(forecast_hours=horas, past_hours=HORAS_CONTEXTO,
                            cache_path=str(CACHE), cache_max_age_h=1.0)
    if len(t) <= HORAS_CONTEXTO:
        raise ValueError(f"Open-Meteo devolvió solo {len(t)} horas de pronóstico.")
    Xw, t = make_windows(X, t)
    Xw, t = Xw[HORAS_CONTEXTO:], t[HORAS_CONTEXTO:]
    Y = cargar_modelo(static).predecir(Xw, t)
    Ygfs = interpolar_gfs(Xw[:, -1], static)
    return Y, Ygfs, t


static = cargar_static()

# --------------------------------------------------------------------------- barra lateral
st.sidebar.title("⛰️ Ventana de Cumbre")
st.sidebar.caption("Cordillera Blanca · pronóstico a 3 km con IA")
ruta = st.sidebar.selectbox("¿A dónde vas?", list(mt.RUTAS))
horas = st.sidebar.slider("Horas de pronóstico", 24, 72, 48, step=12)
duracion = st.sidebar.slider("¿Cuántas horas dura tu salida?", 3, 10, 6)
horario = st.sidebar.slider("¿Entre qué horas puedes estar en ruta? (hora de Lima)", 0, 23, (2, 18))
with st.sidebar.expander("Ajustar umbrales"):
    mt.UMBRALES["viento_alerta"] = st.slider("Viento de precaución (km/h)", 10, 40, 22) / 3.6
    mt.UMBRALES["viento_peligro"] = st.slider("Viento peligroso (km/h)", 20, 60, 32) / 3.6
    mt.UMBRALES["st_alerta"] = st.slider("Sensación de precaución (°C)", -10, 5, 0)
    mt.UMBRALES["st_peligro"] = st.slider("Sensación peligrosa (°C)", -20, 0, -6)

try:
    Y, Ygfs, times = downscaling(horas)
except FileNotFoundError as e:
    st.error(str(e)); st.stop()
except Exception as e:  # sin internet o límite de Open-Meteo
    st.error(f"No se pudo obtener el pronóstico: {e}"); st.stop()

lat, lon = mt.RUTAS[ruta]
filas, (i, j) = mt.serie_punto(Y, times, static, lat, lon)
alt = float(static["dem"][i, j])
ventana = mt.mejor_ventana(filas, horas=duracion, desde=horario[0], hasta=horario[1])

# --------------------------------------------------------------------------- respuesta principal
st.title(f"{ruta}")
st.caption(f"Celda de 3 km a ~{alt:,.0f} m · {mt.fh(filas[0]['hora_lima'], fecha=True)} a "
           f"{mt.fh(filas[-1]['hora_lima'], fecha=True)} (hora de Lima)")

if ventana:
    ini, fin, _, bloque = ventana
    peor = max(f["riesgo"] for f in bloque)
    color = ["success", "warning", "error"][peor]
    texto = ["Condiciones favorables", "Sal con precaución", "No recomendable ni en la mejor ventana"][peor]
    getattr(st, color)(f"**Mejor ventana para salir: {mt.fh(ini, fecha=True)} a {fin:%H}:00.** {texto}. "
                       f"Peor momento del bloque: {max(bloque, key=lambda f: f['riesgo'])['motivo']}.")
else:
    st.warning("No hay una ventana seguida de esa duración dentro del horario elegido.")

c1, c2, c3, c4 = st.columns(4)
fmin = min(filas, key=lambda f: f["ST"]); vmax = max(filas, key=lambda f: f["viento_kmh"])
c1.metric("Sensación térmica mínima", f"{mt.n0(fmin['ST'])} °C", mt.fh(fmin['hora_lima']), delta_color="off")
c2.metric("Viento máximo", f"{mt.n0(vmax['viento_kmh'])} km/h", mt.fh(vmax['hora_lima']), delta_color="off")
c3.metric("Temperatura mínima", f"{mt.n0(min(f['T'] for f in filas))} °C")
horas_rojas = sum(f["riesgo"] == 2 for f in filas)
c4.metric("Horas no recomendables", f"{horas_rojas} de {len(filas)}")

# --------------------------------------------------------------------------- hora por hora
st.subheader("Hora por hora en tu punto")
df = pd.DataFrame(filas)
df["Estado"] = df["riesgo"].map({0: "🟢", 1: "🟡", 2: "🔴"})
tabla = pd.DataFrame({
    "Hora": [mt.fh(d, fecha=True) for d in df["hora_lima"]],
    "Estado": df["Estado"],
    "Temp (°C)": df["T"].round(1),
    "Sensación (°C)": df["ST"].round(1),
    "Viento (km/h)": df["viento_kmh"].round(0),
    "Humedad (%)": df["RH"].round(0),
    "Por qué": df["motivo"],
})
graf = df.set_index("hora_lima")[["T", "ST"]].rename(columns={"T": "Temperatura (°C)", "ST": "Sensación térmica (°C)"})
st.line_chart(graf)
st.dataframe(tabla, hide_index=True, width="stretch", height=320)

# --------------------------------------------------------------------------- mapa 3 km vs 27 km
st.subheader("Lo que ve una app común vs. lo que ve nuestro modelo")
k = st.select_slider("Hora del mapa", options=list(range(len(times))),
                     value=int(np.argmin([f["ST"] for f in filas])),
                     format_func=lambda k: mt.fh(mt.a_lima(times[k]), fecha=True))
v3 = mt.variables(Y[k]); vg = mt.variables(Ygfs[k])

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

lats, lons = static["wrf_lats"], static["wrf_lons"]
ext = [lons.min(), lons.max(), lats.min(), lats.max()]
vmin = float(min(v3["ST"].min(), vg["ST"].min())); vmx = float(max(v3["ST"].max(), vg["ST"].max()))
fig, ax = plt.subplots(1, 2, figsize=(9, 7.5), constrained_layout=True)
for a, v, tit in [(ax[0], vg, "GFS interpolado (~27 km)"), (ax[1], v3, "Nuestro modelo (3 km)")]:
    im = a.imshow(v["ST"], origin="lower", extent=ext, cmap="coolwarm", vmin=vmin, vmax=vmx)
    a.contour(np.linspace(ext[0], ext[1], 35), np.linspace(ext[2], ext[3], 70), static["dem"],
              levels=[3000, 4000, 5000], colors="k", linewidths=0.4, alpha=0.5)
    for nombre, (la, lo) in mt.RUTAS.items():
        a.plot(lo, la, "o", ms=4 if nombre != ruta else 8, color="k" if nombre != ruta else "gold",
               markeredgecolor="k")
    a.set_title(tit); a.set_xlabel("Longitud"); a.set_ylabel("Latitud")
fig.colorbar(im, ax=ax, shrink=0.6, label="Sensación térmica (°C)")
st.pyplot(fig)
st.caption(f"En {ruta} a esa hora: app común {vg['ST'][i, j]:.1f} °C · nuestro modelo {v3['ST'][i, j]:.1f} °C. "
           "Líneas: curvas de nivel de 3,000, 4,000 y 5,000 m.")

# --------------------------------------------------------------------------- compartir
st.subheader("Parte para el grupo de la cordada")
st.code(mt.parte_whatsapp(ruta, filas, ventana, alt), language=None)

st.divider()
st.caption("Pronóstico GFS de NOAA vía Open-Meteo, llevado a 3 km con el modelo del equipo IA veremos "
           "(Hackathon IA PUCP 2026), entrenado solo con la data oficial de la competencia. "
           "Es una herramienta de apoyo: no reemplaza el criterio del guía ni las condiciones en campo.")

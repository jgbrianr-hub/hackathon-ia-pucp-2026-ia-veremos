"""
Lógica del producto: de los mapas de 3 km a una decisión para andinistas y guías.

Todo aquí trabaja sobre la salida del modelo Y (N, 70, 35, 4) = RH, T, U, V.
"""
from datetime import datetime, timedelta

import numpy as np

# Puntos de partida y campamentos frecuentes en la Cordillera Blanca (coordenadas aproximadas).
# La altura que se muestra es la de la celda de 3 km, no la del punto exacto.
RUTAS = {
    "Huaraz (ciudad)": (-9.527, -77.528),
    "Laguna Churup": (-9.483, -77.427),
    "Laguna 69 / Llanganuco": (-9.012, -77.610),
    "Campo base Huascarán (Musho)": (-9.140, -77.660),
    "Refugio Perú (Pisco)": (-9.005, -77.620),
    "Laguna Parón": (-8.997, -77.683),
    "Campo base Ishinca": (-9.380, -77.450),
    "Vallunaraju (morrena)": (-9.430, -77.465),
    "Nevado Pastoruri": (-9.925, -77.183),
}

# Umbrales (ajustables desde la app)
UMBRALES = {
    "viento_alerta": 6.0,    # m/s (~22 km/h): incómodo, cuidado en aristas
    "viento_peligro": 9.0,   # m/s (~32 km/h): no exponerse en terreno técnico
    "st_alerta": 0.0,        # °C de sensación térmica
    "st_peligro": -6.0,
    "rh_nube": 90.0,         # % de humedad: probable nubosidad / baja visibilidad
}


DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def a_lima(t_utc):
    return datetime.strptime(str(t_utc), "%Y%m%d%H") - timedelta(hours=5)


def fh(d, dia=True, fecha=False, hora=True):
    """Formatea una fecha en español: 'mar 08 14:00'."""
    partes = []
    if dia:
        partes.append(DIAS[d.weekday()])
    if fecha:
        partes.append(f"{d:%d/%m}")
    if hora:
        partes.append(f"{d:%H}:00")
    return " ".join(partes)


def n0(x):
    """Redondea sin mostrar '-0'."""
    r = round(float(x))
    return f"{0 if r == 0 else r}"


def celda_mas_cercana(static, lat, lon):
    i = int(np.abs(static["wrf_lats"] - lat).argmin())
    j = int(np.abs(static["wrf_lons"] - lon).argmin())
    return i, j


def sensacion_termica(T_c, viento_ms):
    """Wind chill (fórmula de Environment Canada / NWS). Válida con T <= 10 °C y viento > 4.8 km/h;
    fuera de ese rango se devuelve la temperatura del aire."""
    v = viento_ms * 3.6
    wc = 13.12 + 0.6215 * T_c - 11.37 * np.power(np.maximum(v, 0.1), 0.16) \
        + 0.3965 * T_c * np.power(np.maximum(v, 0.1), 0.16)
    return np.where((T_c <= 10) & (v > 4.8), wc, T_c)


def variables(Y):
    """Convierte la salida del modelo en variables legibles."""
    T = Y[..., 1] - 273.15
    U, V = Y[..., 2], Y[..., 3]
    viento = np.sqrt(U ** 2 + V ** 2)
    return {
        "T": T,
        "RH": np.clip(Y[..., 0], 0, 100),
        "viento": viento,
        "dir": (np.degrees(np.arctan2(-U, -V)) + 360) % 360,   # de dónde viene el viento
        "ST": sensacion_termica(T, viento),
    }


def nivel_riesgo(st, viento, rh, u=UMBRALES):
    """0 = favorable, 1 = precaución, 2 = no recomendable."""
    rojo = (viento >= u["viento_peligro"]) | (st <= u["st_peligro"])
    ambar = (viento >= u["viento_alerta"]) | (st <= u["st_alerta"]) | (rh >= u["rh_nube"])
    return np.where(rojo, 2, np.where(ambar, 1, 0))


def motivo(st, viento, rh, u=UMBRALES):
    m = []
    if viento >= u["viento_peligro"]:
        m.append(f"viento fuerte ({n0(viento * 3.6)} km/h)")
    elif viento >= u["viento_alerta"]:
        m.append(f"viento moderado ({n0(viento * 3.6)} km/h)")
    if st <= u["st_peligro"]:
        m.append(f"frío extremo (sensación {n0(st)} °C)")
    elif st <= u["st_alerta"]:
        m.append(f"frío bajo cero (sensación {n0(st)} °C)")
    if rh >= u["rh_nube"]:
        m.append("humedad alta: posible nube o poca visibilidad")
    return ", ".join(m) if m else "condiciones favorables"


def serie_punto(Y, times, static, lat, lon):
    """Serie horaria de un punto: lista de dicts listos para tabla."""
    i, j = celda_mas_cercana(static, lat, lon)
    v = variables(Y[:, i, j][:, None, None, :])
    filas = []
    for k, t in enumerate(times):
        st, vi, rh = float(v["ST"][k, 0, 0]), float(v["viento"][k, 0, 0]), float(v["RH"][k, 0, 0])
        filas.append({
            "hora_lima": a_lima(t),
            "T": float(v["T"][k, 0, 0]),
            "ST": st,
            "viento_kmh": vi * 3.6,
            "dir": float(v["dir"][k, 0, 0]),
            "RH": rh,
            "riesgo": int(nivel_riesgo(st, vi, rh)),
            "motivo": motivo(st, vi, rh),
        })
    return filas, (i, j)


def mejor_ventana(filas, horas=6, desde=2, hasta=18):
    """Busca el bloque de menor riesgo entre `desde` y `hasta` (hora de Lima).

    Cada fila cubre la hora que empieza en su timestamp.
    Devuelve (inicio, fin, puntaje, bloque) o None.
    """
    mejor = None
    for a in range(len(filas)):
        bloque = filas[a:a + horas]
        if len(bloque) < horas:
            break
        if any(not (desde <= f["hora_lima"].hour < hasta) for f in bloque):
            continue
        if any((bloque[k + 1]["hora_lima"] - bloque[k]["hora_lima"]) != timedelta(hours=1)
               for k in range(len(bloque) - 1)):
            continue
        p = sum(f["riesgo"] for f in bloque) * 100 + sum(f["viento_kmh"] for f in bloque) / horas \
            - sum(f["ST"] for f in bloque) / horas
        if mejor is None or p < mejor[2]:
            fin = bloque[-1]["hora_lima"] + timedelta(hours=1)
            mejor = (bloque[0]["hora_lima"], fin, p, bloque)
    return mejor


def parte_whatsapp(nombre, filas, ventana, altura_celda):
    """Texto corto para pegar en el grupo de la cordada."""
    tmin = min(filas, key=lambda f: f["ST"])
    vmax = max(filas, key=lambda f: f["viento_kmh"])
    lineas = [
        f"⛰️ Parte de montaña · {nombre} (celda de 3 km a ~{altura_celda:.0f} m)",
        f"Periodo: {fh(filas[0]['hora_lima'], fecha=True)} a {fh(filas[-1]['hora_lima'], fecha=True)} (hora de Lima)",
        f"🥶 Sensación térmica mínima: {n0(tmin['ST'])} °C ({fh(tmin['hora_lima'])})",
        f"💨 Viento máximo: {n0(vmax['viento_kmh'])} km/h ({fh(vmax['hora_lima'])})",
    ]
    if ventana:
        ini, fin, _, bloque = ventana
        peor = max(f["riesgo"] for f in bloque)
        estado = ["🟢 favorable", "🟡 con precaución", "🔴 no recomendable"][peor]
        lineas.append(f"✅ Mejor ventana: {fh(ini, fecha=True)} a {fin:%H}:00 · {estado}")
    else:
        lineas.append("⚠️ No hay una ventana seguida de esa duración en el horario elegido.")
    lineas.append("Fuente: GFS (NOAA/Open-Meteo) llevado a 3 km con nuestro modelo de IA. "
                  "Es un pronóstico: confirma en campo y con tu guía.")
    return "\n".join(lineas)


ESTADO = {0: "🟢", 1: "🟡", 2: "🔴"}


def comparar_rutas(Y, times, static, horas=6, desde=2, hasta=18):
    """Para cada ruta: su mejor ventana en todo el periodo y el estado de cada día.

    Devuelve una lista de dicts ordenada de mejor a peor ventana."""
    filas_out = []
    for nombre, (lat, lon) in RUTAS.items():
        if nombre.startswith("Huaraz"):   # punto de partida, no destino
            continue
        filas, (i, j) = serie_punto(Y, times, static, lat, lon)
        v = mejor_ventana(filas, horas=horas, desde=desde, hasta=hasta)
        por_dia = {}
        for d in sorted({f["hora_lima"].date() for f in filas}):
            vd = mejor_ventana([f for f in filas if f["hora_lima"].date() == d],
                               horas=horas, desde=desde, hasta=hasta)
            por_dia[d] = None if vd is None else (max(f["riesgo"] for f in vd[3]), vd[0])
        fila = {"ruta": nombre, "altura": float(static["dem"][i, j]), "ventana": v, "por_dia": por_dia}
        if v:
            b = v[3]
            fila.update(riesgo=max(f["riesgo"] for f in b), puntaje=v[2],
                        st_min=min(f["ST"] for f in b), viento_max=max(f["viento_kmh"] for f in b),
                        motivo=max(b, key=lambda f: (f["riesgo"], f["viento_kmh"]))["motivo"])
        else:
            fila.update(riesgo=3, puntaje=np.inf, st_min=np.nan, viento_max=np.nan,
                        motivo="sin ventana de esa duración en el horario elegido")
        filas_out.append(fila)
    return sorted(filas_out, key=lambda r: (r["riesgo"], r["puntaje"]))

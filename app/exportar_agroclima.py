"""
Genera el forecast.json de Agroclima Áncash con el pronóstico de HOY:
GFS actual (Open-Meteo) -> nuestro modelo a 3 km -> resumen diario por celda.

Uso (desde la raíz del repo):
    python app/exportar_agroclima.py                      # 8 días desde hoy -> forecast.json
    python app/exportar_agroclima.py --dias 8 --salida ruta/forecast.json

Formato (el mismo que lee la app): "days" (fechas en hora de Lima) y, para cada día y cada una de
las 2,450 celdas (fila por fila desde el sur, índice = fila * 35 + columna): tmin, tmax, tmean (°C),
rh (% medio) y wind (km/h, máximo del día).
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parent
RAIZ = APP.parent
sys.path.insert(0, str(APP))

from gfs_forecast import get_gfs_forecast, make_windows  # noqa: E402
from modelo import Modelo  # noqa: E402

HORAS_CONTEXTO = 2


def resumen_diario(Y, times, horas_min=18):
    """Y: (n, 70, 35, 4) con RH, T (K), U, V. Agrupa por día de Lima y devuelve el dict del JSON."""
    lima = [datetime.strptime(str(t), "%Y%m%d%H") - timedelta(hours=5) for t in times]
    fechas = np.array([d.date().isoformat() for d in lima])
    Y = np.asarray(Y, dtype=np.float64)
    T = Y[..., 1] - 273.15
    RH = np.clip(Y[..., 0], 0, 100)
    W = np.hypot(Y[..., 2], Y[..., 3]) * 3.6
    out = {"days": [], "tmin": [], "tmax": [], "tmean": [], "rh": [], "wind": []}
    for f in sorted(set(fechas)):
        m = fechas == f
        if m.sum() < horas_min:          # días incompletos (el de hoy si ya pasó medio día, el último)
            continue
        out["days"].append(str(f))
        out["tmin"] += np.round(T[m].min(0), 1).ravel().tolist()
        out["tmax"] += np.round(T[m].max(0), 1).ravel().tolist()
        out["tmean"] += np.round(T[m].mean(0), 1).ravel().tolist()
        out["rh"] += np.round(RH[m].mean(0)).astype(int).ravel().tolist()
        out["wind"] += np.round(W[m].max(0)).astype(int).ravel().tolist()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=8, help="días de pronóstico a pedir al GFS (máx. 16)")
    ap.add_argument("--salida", default=str(RAIZ / "forecast.json"))
    ap.add_argument("--cache", default=None, help="opcional: gfs_cache.npz para no volver a descargar")
    a = ap.parse_args()

    static = dict(np.load(RAIZ / "data" / "static.npz"))
    X, t = get_gfs_forecast(forecast_hours=24 * a.dias, past_hours=HORAS_CONTEXTO,
                            cache_path=a.cache, cache_max_age_h=1.0)
    Xw, t = make_windows(X, t)
    Xw, t = Xw[HORAS_CONTEXTO:], t[HORAS_CONTEXTO:]
    Y = Modelo(static).predecir(Xw, t)

    out = resumen_diario(Y, t)
    emitido = datetime.now(timezone(timedelta(hours=-5))).strftime("%Y-%m-%d %H:%M")
    data = {"source": f"GFS (Open-Meteo) del {emitido} hora de Lima, llevado a 3 km con el modelo de IA veremos",
            "issued": emitido, **out}
    Path(a.salida).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"{a.salida}: {len(out['days'])} días ({out['days'][0]} a {out['days'][-1]}), "
          f"{len(out['tmin'])} valores por variable")


if __name__ == "__main__":
    main()

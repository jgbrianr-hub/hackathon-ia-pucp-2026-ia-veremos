"""
Entrena el ensamble final (Ridge por pixel, U-Net A y B con dos semillas y una
U-Net que corrige el error de Ridge) y genera la submission.
Es la receta reproducible del equipo: solo usa la data oficial de la competencia.

Uso:
    python entrenar_final.py --data carpeta_con_npz                # entrena con todo y crea submission
    python entrenar_final.py --data carpeta_con_npz --validar      # puntajes en las dos ultimas semanas

Salidas: submission.csv, submission.zip y la carpeta modelo/ (para el producto).
Tiempo aproximado: 45 a 60 min en CPU; 10 a 15 min con GPU.
"""
import argparse, json, os, time, zipfile
import numpy as np
import nucleo_modelo as nm


def cargar(data):
    tr = np.load(f"{data}/train.npz", allow_pickle=True)
    te = np.load(f"{data}/test.npz", allow_pickle=True)
    st = np.load(f"{data}/static.npz", allow_pickle=True)
    return (tr["X"].astype(np.float32), tr["Y"].astype(np.float32), tr["times"].astype(str),
            te["X"].astype(np.float32), te["times"].astype(str), {k: st[k] for k in st.files})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--salida", default=".")
    p.add_argument("--validar", action="store_true")
    a = p.parse_args()
    X, Y, t, Xte, tte, static = cargar(a.data)
    comps = nm.COMPONENTES

    if a.validar:
        f = nm.a_fechas(t)
        corte = f.max() - np.timedelta64(14, "D")
        mf, mv = f < corte, f >= corte
        hv = nm.horas_utc(t[mv])
        preds = []
        for c in comps:
            t0 = time.time()
            prep, obj = nm.entrenar_componente(c, static, X[mf], Y[mf], t[mf])
            preds.append(nm.predecir_componente(c, prep, obj, X[mv], t[mv]))
            s, r = nm.puntaje(preds[-1], Y[mv], hv)
            print(f"{c['nombre']:8s} puntaje {s:.4f} RMSE {np.round(r, 3)} ({time.time()-t0:.0f} s)", flush=True)
        s, r = nm.puntaje(sum(np.asarray(w, np.float32) * p for w, p in zip(nm.PESOS, preds)), Y[mv], hv)
        print(f"ENSAMBLE puntaje {s:.4f} RMSE {np.round(r, 3)}")
        return

    carpeta = os.path.join(a.salida, "modelo")
    cargados = []
    for c in comps:
        t0 = time.time()
        prep, obj = nm.entrenar_componente(c, static, X, Y, t)
        nm.guardar_componente(c, prep, obj, carpeta)
        cargados.append((prep, obj))
        print(f"{c['nombre']} entrenado ({time.time()-t0:.0f} s)", flush=True)
    with open(os.path.join(carpeta, "config.json"), "w") as fh:
        json.dump({"componentes": comps, "pesos": nm.PESOS}, fh, indent=2)
    P = nm.predecir_ensamble(comps, cargados, Xte, tte, nm.PESOS)
    sub = nm.construir_submission(P, tte, f"{a.data}/sample_submission.csv")
    ruta = os.path.join(a.salida, "submission.csv")
    sub.to_csv(ruta, index=False)
    with zipfile.ZipFile(os.path.join(a.salida, "submission.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        z.write(ruta, "submission.csv")
    print(f"Listo: {len(sub)} filas en submission.csv y submission.zip; modelo guardado en {carpeta}")


if __name__ == "__main__":
    main()

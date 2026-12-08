"""
Promedia dos o más submissions de Kaggle (mismo formato, mismos ids).

    python train/promediar_submissions.py sub_unet.csv sub_v3.csv -o submission_promedio.csv
    python train/promediar_submissions.py sub_unet.csv sub_v3.csv -w 0.6 0.4 -o submission_promedio.csv
"""
import argparse
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("archivos", nargs="+")
ap.add_argument("-w", "--pesos", nargs="+", type=float)
ap.add_argument("-o", "--salida", default="submission_promedio.csv")
a = ap.parse_args()

subs = [pd.read_csv(f) for f in a.archivos]
for s in subs[1:]:
    assert (s["id"].values == subs[0]["id"].values).all(), "Los ids no coinciden"
w = np.array(a.pesos if a.pesos else [1.0] * len(subs)); w = w / w.sum()
out = subs[0][["id"]].copy()
for v in ["RH", "T", "U", "V"]:
    out[v] = sum(wi * s[v].values for wi, s in zip(w, subs)).round(3)
out["RH"] = out["RH"].clip(0, 100)
out.to_csv(a.salida, index=False)
print(f"{a.salida}: {len(out)} filas, pesos {w.round(2).tolist()}")

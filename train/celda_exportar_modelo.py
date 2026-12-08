# ---------------------------------------------------------------------------
# Pegar como ÚLTIMA celda del notebook de entrenamiento (submission_notebook.ipynb),
# después de entrenar el modelo que generó la submission final.
#
# Guarda lo que la app necesita para usar EXACTAMENTE ese modelo:
#   models/modelo.pt          -> pesos de la red (sin optimizador)
#   models/normalizacion.npz  -> estadísticas de normalización y climatología de train
#
# Usa los nombres de variables del starter: model, mu_x, sd_x, clim_all, anom_sd.
# Si su notebook usa otros nombres, cámbienlos aquí.
# ---------------------------------------------------------------------------
import os
import numpy as np
import torch

carpeta = "../models" if os.path.isdir("../models") else "models"
os.makedirs(carpeta, exist_ok=True)

torch.save(model.state_dict(), os.path.join(carpeta, "modelo.pt"))
np.savez_compressed(
    os.path.join(carpeta, "normalizacion.npz"),
    mu_x=np.asarray(mu_x, dtype=np.float32),
    sd_x=np.asarray(sd_x, dtype=np.float32),
    clim=np.asarray(clim_all, dtype=np.float32),     # (24, 70, 35, 4)
    anom_sd=np.asarray(anom_sd, dtype=np.float32),   # (4,)
)
for f in ["modelo.pt", "normalizacion.npz"]:
    p = os.path.join(carpeta, f)
    print(f"{p}: {os.path.getsize(p) / 1e6:.1f} MB")

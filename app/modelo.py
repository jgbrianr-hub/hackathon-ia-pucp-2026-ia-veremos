"""
Carga el modelo de downscaling del equipo (el mismo de la submission de Kaggle)
y lo aplica al GFS de Open-Meteo.

Necesita dos archivos en models/ que genera el notebook de entrenamiento:
    models/modelo.pt          -> state_dict de la red (solo pesos)
    models/normalizacion.npz  -> mu_x, sd_x, clim (24,70,35,4), anom_sd (4,)

Si su arquitectura final no es la CNN del starter, reemplacen la clase Net
(y, si hace falta, _prep) por la de su notebook. El resto de la app no cambia:
solo necesita predecir(Xw, times, static) -> (N, 70, 35, 4).
"""
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
PESOS = RAIZ / "models" / "modelo.pt"
NORM = RAIZ / "models" / "normalizacion.npz"


def _construir_red(static, dev):
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    glat, glon = static["gfs_lats"], static["gfs_lons"]
    wlat, wlon = static["wrf_lats"], static["wrf_lons"]
    LAT, LON = np.meshgrid(wlat, wlon, indexing="ij")
    gy = (LAT - glat[0]) / (glat[-1] - glat[0]) * 2 - 1
    gx = (LON - glon[0]) / (glon[-1] - glon[0]) * 2 - 1
    GRID = torch.tensor(np.stack([gx, gy], -1)[None], dtype=torch.float32, device=dev)
    dem = static["dem"]
    DEM = torch.tensor((dem - dem.mean()) / dem.std(), dtype=torch.float32, device=dev)[None, None]

    class Net(nn.Module):
        # Misma arquitectura que la CNN del starter notebook.
        def __init__(self, w=64):
            super().__init__()
            self.enc = nn.Sequential(nn.Conv2d(14, w, 3, padding=1), nn.GELU(),
                                     nn.Conv2d(w, w, 3, padding=1), nn.GELU())
            self.static = nn.Parameter(torch.zeros(1, 8, 70, 35))
            self.dec = nn.Sequential(
                nn.Conv2d(w + 9, w, 3, padding=1), nn.GELU(),
                nn.Conv2d(w, w, 3, padding=1), nn.GELU(),
                nn.Conv2d(w, 4, 1))

        def forward(self, x, h):
            B = x.shape[0]
            x = x.permute(0, 1, 4, 2, 3).reshape(B, 12, 17, 13)
            ang = 2 * np.pi * h / 24
            hh = torch.stack([torch.sin(ang), torch.cos(ang)], 1)[..., None, None].expand(B, 2, 17, 13)
            f = self.enc(torch.cat([x, hh], 1))
            f = F.grid_sample(f, GRID.expand(B, -1, -1, -1), align_corners=True)
            f = torch.cat([f, DEM.expand(B, -1, -1, -1), self.static.expand(B, -1, -1, -1)], 1)
            return self.dec(f).permute(0, 2, 3, 1)

    return Net()


class Modelo:
    def __init__(self, static, pesos=PESOS, norm=NORM):
        import torch
        if not Path(pesos).exists() or not Path(norm).exists():
            raise FileNotFoundError(
                f"Faltan los pesos del modelo: {pesos} y/o {norm}. "
                "Córranse las últimas celdas del notebook de entrenamiento (ver README).")
        self.torch = torch
        self.dev = "cpu"
        n = np.load(norm)
        self.mu_x, self.sd_x = n["mu_x"], n["sd_x"]
        self.clim = torch.tensor(n["clim"], dtype=torch.float32)
        self.asd = torch.tensor(n["anom_sd"], dtype=torch.float32)
        self.red = _construir_red(static, self.dev)
        self.red.load_state_dict(torch.load(pesos, map_location=self.dev))
        self.red.eval()

    def predecir(self, Xw, times, bs=64):
        """Xw: (N, 3, 17, 13, 4) en unidades físicas. Devuelve (N, 70, 35, 4), fila 0 = sur."""
        torch = self.torch
        h = np.array([int(str(t)[-2:]) for t in times])
        out = []
        with torch.no_grad():
            for s in range(0, len(Xw), bs):
                x = torch.tensor((Xw[s:s + bs] - self.mu_x) / self.sd_x, dtype=torch.float32)
                hh = torch.tensor(h[s:s + bs], dtype=torch.long)
                y = self.clim[hh] + self.red(x, hh.float()) * self.asd
                out.append(y.numpy())
        return np.concatenate(out).astype(np.float32)


def interpolar_gfs(Xt, static):
    """GFS de la hora t interpolado bilinealmente a la grilla de 3 km, SIN el modelo.
    Solo se usa para mostrar 'lo que diría una app común' frente a nuestro modelo."""
    lat_g = static["gfs_lats"][::-1]
    lon_g = static["gfs_lons"]
    Xs = Xt[:, ::-1]
    fi = np.interp(static["wrf_lats"], lat_g, np.arange(len(lat_g)))
    fj = np.interp(static["wrf_lons"], lon_g, np.arange(len(lon_g)))
    i0 = np.clip(np.floor(fi).astype(int), 0, len(lat_g) - 2); di = (fi - i0)[None, :, None, None]
    j0 = np.clip(np.floor(fj).astype(int), 0, len(lon_g) - 2); dj = (fj - j0)[None, None, :, None]
    A = Xs[:, i0][:, :, j0]; B = Xs[:, i0][:, :, j0 + 1]
    C = Xs[:, i0 + 1][:, :, j0]; D = Xs[:, i0 + 1][:, :, j0 + 1]
    return ((A * (1 - dj) + B * dj) * (1 - di) + (C * (1 - dj) + D * dj) * di).astype(np.float32)

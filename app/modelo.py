"""
Carga el modelo de downscaling del equipo (el mismo de la submission de Kaggle)
y lo aplica al GFS de Open-Meteo.

Necesita dos archivos en models/ que genera train/submission_notebook.ipynb:
    models/modelo.pt          -> pesos del ensamble de RedUNet (arquitectura en app/red.py)
    models/normalizacion.npz  -> mu_x, sd_x, clim (24,70,35,4), anom_sd, y_mu, y_sd

También acepta un state_dict de la CNN del starter (por compatibilidad).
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
    """Carga el modelo final (ensamble de RedUNet) y lo aplica igual que el notebook."""

    def __init__(self, static, pesos=PESOS, norm=NORM):
        import torch
        if not Path(pesos).exists() or not Path(norm).exists():
            raise FileNotFoundError(
                f"Faltan los pesos del modelo: {pesos} y/o {norm}. "
                "Se generan al final de train/submission_notebook.ipynb (ver README).")
        self.torch = torch
        self.S = {k: v for k, v in np.load(norm).items()}
        ckpt = torch.load(pesos, map_location="cpu")
        self.static = static
        if isinstance(ckpt, dict) and "estados" in ckpt:        # modelo final: ensamble de RedUNet
            from red import RedUNet
            self.tipo = "unet"
            self.modo = ckpt.get("modo", "clim")
            self.redes = []
            for sd in ckpt["estados"]:
                r = RedUNet(static, w=ckpt.get("ancho", 48)); r.load_state_dict(sd); r.eval(); self.redes.append(r)
        else:                                                   # CNN del starter (un solo state_dict)
            self.tipo = "starter"
            r = _construir_red(static, "cpu"); r.load_state_dict(ckpt); r.eval(); self.redes = [r]

    def predecir(self, Xw, times, bs=64):
        """Xw: (N, 3, 17, 13, 4) en unidades físicas. Devuelve (N, 70, 35, 4), fila 0 = sur."""
        torch, S = self.torch, self.S
        h = np.array([int(str(t)[-2:]) for t in times])
        CL = torch.tensor(S["clim"], dtype=torch.float32)
        ESC = torch.tensor(S["rsd"] if "rsd" in S else S["anom_sd"], dtype=torch.float32)
        if self.tipo == "unet" and self.modo == "gfs":
            from red import base_gfs
            BASE = torch.tensor(base_gfs(Xw[:, -1], self.static), dtype=torch.float32)
        ymu = torch.tensor(S.get("y_mu", np.zeros(4)), dtype=torch.float32)
        ysd = torch.tensor(S.get("y_sd", np.ones(4)), dtype=torch.float32)
        out = []
        with torch.no_grad():
            for s in range(0, len(Xw), bs):
                x = torch.tensor((Xw[s:s + bs] - S["mu_x"]) / S["sd_x"], dtype=torch.float32)
                hh = torch.tensor(h[s:s + bs], dtype=torch.long)
                if self.tipo == "unet":
                    R = BASE[s:s + bs] if self.modo == "gfs" else CL[hh]
                    Rn = ((R - ymu) / ysd).permute(0, 3, 1, 2)
                    preds = [r(x, hh.float(), Rn) for r in self.redes]
                else:
                    R = CL[hh]
                    preds = [r(x, hh.float()) for r in self.redes]
                y = R + torch.stack(preds).mean(0) * ESC
                out.append(y.numpy())
        Y = np.concatenate(out).astype(np.float32)
        Y[..., 0] = np.clip(Y[..., 0], 0, 100)
        return Y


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

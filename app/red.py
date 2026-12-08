"""
Arquitectura del modelo final de IA veremos (U-Net a 3 km con relieve).
Este mismo código está copiado tal cual en train/submission_notebook.ipynb.
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

C_METRICA = np.array([25.360, 2.0652, 2.6776, 2.0876], dtype=np.float32)  # RMSE de la climatología (métrica oficial)


def _suavizar(a, k=9):
    p = k // 2
    ap = np.pad(a, p, mode="edge")
    out = np.zeros_like(a, dtype=np.float32)
    for di in range(k):
        for dj in range(k):
            out += ap[di:di + a.shape[0], dj:dj + a.shape[1]]
    return out / (k * k)


def rasgos_estaticos(static):
    """(6, 70, 35): relieve, pendientes, relieve local, latitud y longitud, normalizados."""
    dem = static["dem"].astype(np.float32)
    dy, dx = np.gradient(dem)
    local = dem - _suavizar(dem, 9)
    LAT, LON = np.meshgrid(static["wrf_lats"], static["wrf_lons"], indexing="ij")
    z = lambda a: (a - a.mean()) / (a.std() + 1e-6)
    return np.stack([z(dem), z(dy), z(dx), z(local), z(LAT), z(LON)]).astype(np.float32)


def grilla_muestreo(static):
    """Coordenadas de cada celda WRF dentro de la grilla GFS, para grid_sample (1, 70, 35, 2)."""
    glat, glon = static["gfs_lats"], static["gfs_lons"]
    LAT, LON = np.meshgrid(static["wrf_lats"], static["wrf_lons"], indexing="ij")
    gy = (LAT - glat[0]) / (glat[-1] - glat[0]) * 2 - 1
    gx = (LON - glon[0]) / (glon[-1] - glon[0]) * 2 - 1
    return np.stack([gx, gy], -1)[None].astype(np.float32)


def base_gfs(Xt, static):
    """Referencia física a 3 km: GFS de la hora t interpolado bilinealmente a la grilla WRF,
    con la temperatura corregida por altura (-6.5 °C/km respecto del relieve suavizado a ~27 km).
    Xt: (N, 17, 13, 4) en unidades físicas, fila 0 = norte. Devuelve (N, 70, 35, 4), fila 0 = sur."""
    lat_g = static["gfs_lats"][::-1]
    lon_g = static["gfs_lons"]
    Xs = Xt[:, ::-1]
    fi = np.interp(static["wrf_lats"], lat_g, np.arange(len(lat_g)))
    fj = np.interp(static["wrf_lons"], lon_g, np.arange(len(lon_g)))
    i0 = np.clip(np.floor(fi).astype(int), 0, len(lat_g) - 2); di = (fi - i0)[None, :, None, None]
    j0 = np.clip(np.floor(fj).astype(int), 0, len(lon_g) - 2); dj = (fj - j0)[None, None, :, None]
    A = Xs[:, i0][:, :, j0]; B = Xs[:, i0][:, :, j0 + 1]
    C = Xs[:, i0 + 1][:, :, j0]; D = Xs[:, i0 + 1][:, :, j0 + 1]
    out = ((A * (1 - dj) + B * dj) * (1 - di) + (C * (1 - dj) + D * dj) * di).astype(np.float32)
    dem = static["dem"].astype(np.float32)
    out[..., 1] -= 0.0065 * (dem - _suavizar(dem, 9))
    return out


def _bloque(cin, cout):
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, padding=1), nn.GroupNorm(8, cout), nn.GELU(),
        nn.Conv2d(cout, cout, 3, padding=1), nn.GroupNorm(8, cout), nn.GELU())


class RedUNet(nn.Module):
    """
    Entrada: x (B, n_t, 17, 13, 4) GFS normalizado (ventana de n_t horas), h (B,) hora UTC,
             climn (B, 4, 70, 35) referencia normalizada: la climatología de esa hora (modo "clim")
             o el GFS interpolado a 3 km con corrección por altura (modo "gfs").
    Salida : (B, 70, 35, 4) desviación normalizada respecto de esa referencia.
    """

    def __init__(self, static, w=48, wb=64, n_t=3):
        super().__init__()
        self.n_t = n_t                                                   # horas de GFS en la ventana
        self.register_buffer("grid", torch.tensor(grilla_muestreo(static)))
        self.register_buffer("est", torch.tensor(rasgos_estaticos(static))[None])
        self.enc = nn.Sequential(
            nn.Conv2d(4 * n_t + 2, wb, 3, padding=1), nn.GELU(),
            nn.Conv2d(wb, wb, 3, padding=1), nn.GELU(),
            nn.Conv2d(wb, wb, 3, padding=1), nn.GELU())
        self.aprendido = nn.Parameter(torch.zeros(1, 8, 70, 35))
        cin = wb + 4 * n_t + 6 + 8 + 4 + 2
        self.d1 = _bloque(cin, w)
        self.d2 = _bloque(w, 2 * w)
        self.d3 = _bloque(2 * w, 4 * w)
        self.u2 = _bloque(4 * w + 2 * w, 2 * w)
        self.u1 = _bloque(2 * w + w, w)
        self.sal = nn.Conv2d(w, 4, 1)

    def forward(self, x, h, climn):
        B = x.shape[0]
        x = x.permute(0, 1, 4, 2, 3).reshape(B, 4 * self.n_t, 17, 13)
        ang = 2 * np.pi * h / 24
        hh = torch.stack([torch.sin(ang), torch.cos(ang)], 1)[..., None, None]
        g = self.grid.expand(B, -1, -1, -1)
        f = self.enc(torch.cat([x, hh.expand(B, 2, 17, 13)], 1))
        f = F.grid_sample(f, g, align_corners=True)                      # rasgos de gran escala a 3 km
        xr = F.grid_sample(x, g, align_corners=True)                     # GFS interpolado a 3 km
        z = torch.cat([f, xr, self.est.expand(B, -1, -1, -1), self.aprendido.expand(B, -1, -1, -1),
                       climn, hh.expand(B, 2, 70, 35)], 1)
        z = F.pad(z, (0, 5, 0, 2), mode="replicate")                     # 70x35 -> 72x40
        a1 = self.d1(z)
        a2 = self.d2(F.avg_pool2d(a1, 2))                                # 36x20
        a3 = self.d3(F.avg_pool2d(a2, 2))                                # 18x10
        b2 = self.u2(torch.cat([F.interpolate(a3, size=a2.shape[-2:], mode="bilinear", align_corners=False), a2], 1))
        b1 = self.u1(torch.cat([F.interpolate(b2, size=a1.shape[-2:], mode="bilinear", align_corners=False), a1], 1))
        return self.sal(b1)[:, :, :70, :35].permute(0, 2, 3, 1)

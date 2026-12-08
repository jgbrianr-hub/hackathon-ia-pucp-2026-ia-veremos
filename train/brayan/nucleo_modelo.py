"""
Nucleo del modelo de downscaling GFS (17 x 13, ~27 km) -> WRF (70 x 35, 3 km).
Hackathon IA PUCP 2026, Cordillera Blanca.

Este mismo codigo lo usan el notebook de Kaggle y el producto, para que el
producto corra exactamente el mismo modelo (regla 7d de las bases).

Modelos:
  1. Ridge por pixel: regresion lineal regularizada, una por cada pixel WRF,
     sobre anomalias del GFS interpolado (t, t-1, t-2), contexto de gran escala
     y ciclo diario. Predice la anomalia respecto de la climatologia.
  2. U-Net: red convolucional pequena que recibe los mismos insumos como
     "imagen" mas el relieve (DEM) y predice la anomalia normalizada.
  3. Ensamble: promedio ponderado por variable, con pesos elegidos en validacion.
"""

import json
import numpy as np
import pandas as pd

VARS = ["RH", "T", "U", "V"]
# Divisores oficiales de la metrica (RMSE de la climatologia en test)
NORM = np.array([25.360, 2.0652, 2.6776, 2.0876], dtype=np.float32)
HORAS_EVAL = (0, 3, 6, 9, 12, 15, 18, 21)
LAGS = (1, 2)
MAX_HUECO_H = 6  # si el rezago esta a mas de 6 h, se repite la hora actual


# --------------------------------------------------------------------- tiempo
def a_fechas(times):
    return pd.to_datetime(pd.Series(np.asarray(times).astype(str)), format="%Y%m%d%H").values


def horas_utc(times):
    return pd.DatetimeIndex(a_fechas(times)).hour.values.astype(int)


def indices_rezago(times, k):
    """Para cada fila, indice de la hora t-k (o la anterior mas cercana disponible).
    Si no hay ninguna razonablemente cerca, devuelve la misma fila."""
    t = a_fechas(times)
    orden = np.argsort(t, kind="stable")
    ts = t[orden]
    objetivo = t - np.timedelta64(k, "h")
    pos = np.searchsorted(ts, objetivo, side="right") - 1
    idx = np.where(pos >= 0, orden[np.clip(pos, 0, None)], np.arange(len(t)))
    hueco = (t - t[idx]) / np.timedelta64(1, "h")
    return np.where((hueco > MAX_HUECO_H) | (hueco <= 0), np.arange(len(t)), idx)


# --------------------------------------------------------------- interpolacion
def pesos_bilineales(src_lats, src_lons, dst_lats, dst_lons):
    """Matriz W (ny*nx, 17*13) que interpola de la grilla GFS a la WRF.
    Usa las coordenadas, asi que la orientacion (norte/sur) se resuelve sola."""
    def eje(src, dst):
        src = np.asarray(src, float); dst = np.asarray(dst, float)
        orden = np.argsort(src); s = src[orden]
        pos = np.clip(np.searchsorted(s, dst) - 1, 0, len(s) - 2)
        f = np.clip((dst - s[pos]) / (s[pos + 1] - s[pos]), 0, 1)
        M = np.zeros((len(dst), len(src)))
        filas = np.arange(len(dst))
        np.add.at(M, (filas, orden[pos]), 1 - f)
        np.add.at(M, (filas, orden[pos + 1]), f)
        return M
    A = eje(src_lats, dst_lats)
    B = eje(src_lons, dst_lons)
    W = np.einsum("ia,jb->ijab", A, B).reshape(len(dst_lats) * len(dst_lons), -1)
    return W.astype(np.float32)


def interpolar(X, W, ny, nx):
    n, c = X.shape[0], X.shape[-1]
    Z = np.einsum("pq,nqc->npc", W, X.reshape(n, -1, c).astype(np.float32), optimize=True)
    return Z.reshape(n, ny, nx, c)


# --------------------------------------------------------------- climatologia
def climatologia_horaria(A, horas):
    """Promedio por hora UTC (24, ...). Horas sin datos usan el promedio general."""
    clim = np.empty((24,) + A.shape[1:], dtype=np.float32)
    general = A.mean(0)
    for h in range(24):
        m = horas == h
        clim[h] = A[m].mean(0) if m.any() else general
    return clim


# ---------------------------------------------------------------- insumos
class Preparador:
    """Guarda todo lo que se aprende del train (climatologias, interpolacion,
    componentes principales del GFS) y transforma cualquier X del GFS en
    insumos para los modelos.

    dias_clim: dias finales del train usados para la climatologia (None = todos).
               El test es julio-agosto (epoca seca); una climatologia reciente
               se parece mas a ese periodo que una que incluye febrero y marzo.
    npc: numero de componentes principales de la grilla GFS completa (contexto
         de gran escala, incluido el margen de costa y Amazonia)."""

    def __init__(self, static, dias_clim=45, npc=48, npc_cnn=16):
        self.dem = np.asarray(static["dem"], np.float32)
        self.wrf_lats = np.asarray(static["wrf_lats"], float)
        self.wrf_lons = np.asarray(static["wrf_lons"], float)
        self.gfs_lats = np.asarray(static["gfs_lats"], float)
        self.gfs_lons = np.asarray(static["gfs_lons"], float)
        self.ny, self.nx = self.dem.shape
        self.W = pesos_bilineales(self.gfs_lats, self.gfs_lons, self.wrf_lats, self.wrf_lons)
        self.dias_clim, self.npc, self.npc_cnn = dias_clim, npc, npc_cnn

    # -- ajuste con el train
    def ajustar(self, X, Y, times):
        h = horas_utc(times)
        m = np.ones(len(times), bool)
        if self.dias_clim:
            f = a_fechas(times)
            m = f >= f.max() - np.timedelta64(int(self.dias_clim), "D")
        G = interpolar(X[m], self.W, self.ny, self.nx)
        self.climY = climatologia_horaria(Y[m], h[m])                 # (24,70,35,4)
        self.climG = climatologia_horaria(G, h[m])                    # (24,70,35,4)
        self.climXm = climatologia_horaria(X[m].mean((1, 2)), h[m])   # (24,4)
        self.climX = climatologia_horaria(X[m], h[m])                 # (24,17,13,4)
        self.mediaY = self.climY.mean(0)
        # Componentes principales de la anomalia de toda la grilla GFS
        Z = self._z(X, h)
        self.pc_mu = Z.mean(0)
        _, _, Vt = np.linalg.svd(Z - self.pc_mu, full_matrices=False)
        self.pc_vt = Vt[: self.npc].astype(np.float32)
        self.pc_sd = ((Z - self.pc_mu) @ self.pc_vt.T).std(0) + 1e-6
        return self

    def _z(self, X, h):
        return ((X - self.climX[h]) / NORM).reshape(len(X), -1).astype(np.float32)

    def componentes(self, X, h):
        return (((self._z(X, h) - self.pc_mu) @ self.pc_vt.T) / self.pc_sd).astype(np.float32)

    # -- piezas comunes
    def piezas(self, X, times):
        h = horas_utc(times)
        G = interpolar(X, self.W, self.ny, self.nx)
        ref = self.climG[h]
        anom = [G - ref]
        for k in LAGS:
            j = indices_rezago(times, k)
            anom.append(G[j] - ref)
        gran_escala = X.mean((1, 2)) - self.climXm[h]              # (n,4)
        ang = 2 * np.pi * h / 24.0
        ciclo = np.stack([np.sin(ang), np.cos(ang)], 1).astype(np.float32)
        return h, anom, gran_escala, ciclo, self.componentes(X, h)

    # -- insumos tabulares para Ridge, por bloques de pixeles (ahorra memoria)
    def cache_ridge(self, X, times):
        h, anom, ge, ciclo, pcs = self.piezas(X, times)
        n, P = X.shape[0], self.ny * self.nx
        local = np.concatenate([a.reshape(n, P, 4) / NORM for a in anom], -1)   # (n,P,12)
        globales = np.concatenate([ge / NORM, ciclo, pcs], -1)                  # (n,6+npc)
        return {"h": h, "local": local.astype(np.float32), "glob": globales.astype(np.float32),
                "ciclo": ciclo}

    def rasgos_ridge(self, cache, a=0, b=None):
        loc = cache["local"][:, a:b]
        n, p, _ = loc.shape
        s = cache["ciclo"][:, 0][:, None, None]; c = cache["ciclo"][:, 1][:, None, None]
        partes = [loc, loc * s, loc * c,                                   # local y su ciclo diario
                  np.broadcast_to(cache["glob"][:, None, :], (n, p, cache["glob"].shape[1])),
                  np.ones((n, p, 1), np.float32)]
        return np.concatenate(partes, -1).astype(np.float32)

    # -- insumos tipo imagen para la U-Net: (n, canales, 72, 36)
    def rasgos_cnn(self, X, times):
        h, anom, ge, ciclo, pcs = self.piezas(X, times)
        n = X.shape[0]
        mapas = [a / NORM for a in anom]                                   # 12
        mapas.append((self.climY[h] - self.mediaY.mean((0, 1))) / NORM)   # 4
        z = (self.dem - self.dem.mean()) / (self.dem.std() + 1e-6)
        lat = np.linspace(-1, 1, self.ny)[:, None] * np.ones((1, self.nx))
        lon = np.ones((self.ny, 1)) * np.linspace(-1, 1, self.nx)[None, :]
        fijos = np.stack([z, lat, lon], -1).astype(np.float32)             # 3
        mapas.append(np.broadcast_to(fijos, (n, self.ny, self.nx, 3)))
        mapas.append(np.broadcast_to((ge / NORM)[:, None, None, :], (n, self.ny, self.nx, 4)))
        mapas.append(np.broadcast_to(ciclo[:, None, None, :], (n, self.ny, self.nx, 2)))
        pc = pcs[:, : self.npc_cnn]
        mapas.append(np.broadcast_to(pc[:, None, None, :], (n, self.ny, self.nx, pc.shape[1])))
        M = np.concatenate(mapas, -1).astype(np.float32)                   # (n,70,35,25+npc_cnn)
        M = np.transpose(M, (0, 3, 1, 2))
        py, px = (-self.ny) % 4, (-self.nx) % 4
        M = np.pad(M, ((0, 0), (0, 0), (0, py), (0, px)), mode="edge")
        return np.ascontiguousarray(M), h

    def objetivo(self, Y, h):
        return (Y - self.climY[h]) / NORM

    def desde_anomalia(self, A, h):
        P = self.climY[h] + A * NORM
        P[..., 0] = np.clip(P[..., 0], 0, 100)
        return P

    # -- guardar y cargar
    def guardar(self, ruta):
        np.savez_compressed(ruta, dem=self.dem, wrf_lats=self.wrf_lats, wrf_lons=self.wrf_lons,
                            gfs_lats=self.gfs_lats, gfs_lons=self.gfs_lons,
                            climY=self.climY, climG=self.climG, climXm=self.climXm, climX=self.climX,
                            pc_mu=self.pc_mu, pc_vt=self.pc_vt, pc_sd=self.pc_sd,
                            dias_clim=np.array(self.dias_clim or 0), npc=np.array(self.npc),
                            npc_cnn=np.array(self.npc_cnn))

    @classmethod
    def cargar(cls, ruta):
        d = np.load(ruta)
        p = cls(d, dias_clim=int(d["dias_clim"]) or None, npc=int(d["npc"]), npc_cnn=int(d["npc_cnn"]))
        for k in ("climY", "climG", "climXm", "climX", "pc_mu", "pc_vt", "pc_sd"):
            setattr(p, k, d[k])
        p.mediaY = p.climY.mean(0)
        return p


# --------------------------------------------------------------- Ridge por pixel
def ajustar_ridge(prep, X, times, Y, lam=10.0, bloque=250):
    """Una regresion Ridge por pixel (anomalia normalizada), resuelta por bloques.
    Devuelve beta (P, f, 4)."""
    cache = prep.cache_ridge(X, times)
    A = prep.objetivo(Y, cache["h"]).reshape(len(X), -1, 4)
    P = A.shape[1]
    beta = None
    for a in range(0, P, bloque):
        b = min(a + bloque, P)
        Fb = prep.rasgos_ridge(cache, a, b).astype(np.float64)
        f = Fb.shape[-1]
        if beta is None:
            beta = np.empty((P, f, 4), np.float32)
        I = np.eye(f) * lam
        I[-1, -1] = 1e-6  # no penalizar el intercepto
        XtX = np.einsum("npf,npg->pfg", Fb, Fb, optimize=True) + I
        XtY = np.einsum("npf,npk->pfk", Fb, A[:, a:b].astype(np.float64), optimize=True)
        beta[a:b] = np.linalg.solve(XtX, XtY).astype(np.float32)
    return beta


def predecir_ridge(prep, X, times, beta, bloque=500):
    """Devuelve la prediccion en unidades fisicas (n, 70, 35, 4)."""
    cache = prep.cache_ridge(X, times)
    n, P = len(X), prep.ny * prep.nx
    A = np.empty((n, P, 4), np.float32)
    for a in range(0, P, bloque):
        b = min(a + bloque, P)
        A[:, a:b] = np.einsum("npf,pfk->npk", prep.rasgos_ridge(cache, a, b), beta[a:b], optimize=True)
    return prep.desde_anomalia(A.reshape(n, prep.ny, prep.nx, 4), cache["h"])


# --------------------------------------------------------------- metrica
def puntaje(P, Y, horas=None):
    """Metrica oficial. Si se pasan las horas, evalua solo 00, 03, ..., 21 UTC."""
    if horas is not None:
        m = np.isin(horas, HORAS_EVAL)
        P, Y = P[m], Y[m]
    rmse = np.sqrt(((P - Y) ** 2).reshape(-1, 4).mean(0))
    return float(1 - (rmse / NORM).mean()), rmse


# --------------------------------------------------------------- U-Net
def construir_unet(canales_entrada=25, base=32):
    import torch.nn as nn

    def bloque(a, b):
        return nn.Sequential(
            nn.Conv2d(a, b, 3, padding=1), nn.BatchNorm2d(b), nn.GELU(),
            nn.Conv2d(b, b, 3, padding=1), nn.BatchNorm2d(b), nn.GELU())

    class UNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.e1 = bloque(canales_entrada, base)
            self.e2 = bloque(base, base * 2)
            self.b = bloque(base * 2, base * 4)
            self.pool = nn.MaxPool2d(2)
            self.u2 = nn.ConvTranspose2d(base * 4, base * 2, 2, stride=2)
            self.d2 = bloque(base * 4, base * 2)
            self.u1 = nn.ConvTranspose2d(base * 2, base, 2, stride=2)
            self.d1 = bloque(base * 2, base)
            self.out = nn.Conv2d(base, 4, 1)

        def forward(self, x):
            import torch
            e1 = self.e1(x)
            e2 = self.e2(self.pool(e1))
            b = self.b(self.pool(e2))
            d2 = self.d2(torch.cat([self.u2(b), e2], 1))
            d1 = self.d1(torch.cat([self.u1(d2), e1], 1))
            return self.out(d1)

    return UNet()


def entrenar_unet(Ftr, Atr, Fval=None, Aval=None, epocas=30, lote=32, lr=2e-3,
                  semilla=42, dispositivo=None, ny=70, nx=35, verbose=True):
    """Ftr: (n,C,72,36) insumos; Atr: (n,70,35,4) anomalias normalizadas.
    Si hay validacion, guarda el estado de la mejor epoca."""
    import copy
    import torch
    torch.manual_seed(semilla); np.random.seed(semilla)
    dev = dispositivo or ("cuda" if torch.cuda.is_available() else "cpu")
    modelo = construir_unet(Ftr.shape[1]).to(dev)
    opt = torch.optim.AdamW(modelo.parameters(), lr=lr, weight_decay=1e-4)
    pasos = epocas * int(np.ceil(len(Ftr) / lote))
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=pasos)
    Xt = torch.from_numpy(Ftr)
    Yt = torch.from_numpy(np.ascontiguousarray(np.transpose(Atr, (0, 3, 1, 2)))).float()
    mejor, mejor_estado, mejor_ep, historia = np.inf, None, epocas, []
    for ep in range(1, epocas + 1):
        modelo.train()
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), lote):
            idx = perm[i:i + lote]
            xb, yb = Xt[idx].to(dev), Yt[idx].to(dev)
            pred = modelo(xb)[:, :, :ny, :nx]
            loss = ((pred - yb) ** 2).mean()
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        if Fval is not None:
            Pv = predecir_unet(modelo, Fval, dev, ny, nx)
            err = float(np.sqrt(((Pv - Aval) ** 2).reshape(-1, 4).mean(0)).mean())
            historia.append(err)
            if err < mejor:
                mejor, mejor_ep = err, ep
                mejor_estado = copy.deepcopy(modelo.state_dict())
            if verbose:
                print(f"epoca {ep:2d}  error normalizado validacion {err:.4f}")
    if mejor_estado is not None:
        modelo.load_state_dict(mejor_estado)
    return modelo, mejor_ep, historia


def predecir_unet(modelo, F, dispositivo=None, ny=70, nx=35, lote=64):
    import torch
    dev = dispositivo or next(modelo.parameters()).device
    modelo.eval(); salida = []
    with torch.no_grad():
        for i in range(0, len(F), lote):
            xb = torch.from_numpy(F[i:i + lote]).to(dev)
            salida.append(modelo(xb)[:, :, :ny, :nx].cpu().numpy())
    return np.transpose(np.concatenate(salida), (0, 2, 3, 1))


# --------------------------------------------------------------- submission
def construir_submission(P, times, ruta_sample):
    """P: (n,70,35,4) en unidades fisicas, alineado con times.
    Respeta exactamente el orden de ids de sample_submission.csv."""
    ids = pd.read_csv(ruta_sample, usecols=["id"])["id"].astype(str)
    s = ids.str
    t_codigo = s.slice(0, 10)
    fila = s.slice(11, 13).astype(int).values
    col = s.slice(14, 16).astype(int).values
    pos = pd.Series(np.arange(len(times)), index=np.asarray(times).astype(str))
    ti = t_codigo.map(pos)
    if ti.isna().any():
        raise ValueError(f"{ti.isna().sum()} ids con horas que no estan en test")
    vals = P[ti.values.astype(int), fila, col]
    df = pd.DataFrame({"id": ids.values})
    for k, v in enumerate(VARS):
        df[v] = np.round(vals[:, k], 4)
    df["RH"] = df["RH"].clip(0, 100)
    return df


def guardar_config(ruta, **kw):
    with open(ruta, "w") as fh:
        json.dump(kw, fh, indent=2, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))


# --------------------------------------------------------------- receta final
# Puntajes en validacion con la data oficial (ultimas dos semanas de junio de 2024):
#   Ridge 0.441 | U-Net A 0.444 | U-Net B 0.431 | U-Net residual sobre Ridge 0.450
#   Promedio de Ridge + U-Net A + U-Net B: 0.465 | ensamble final por variable: 0.471
# Cada U-Net A y B se entrena con dos semillas y se promedia (mas estable).
COMPONENTES = [
    {"nombre": "ridge", "tipo": "ridge", "dias_clim": 45, "npc": 48, "lam": 300.0},
    {"nombre": "unet_a", "tipo": "unet", "dias_clim": None, "npc": 48, "npc_cnn": 0, "epocas": 10, "semilla": 42},
    {"nombre": "unet_a_s7", "tipo": "unet", "dias_clim": None, "npc": 48, "npc_cnn": 0, "epocas": 10, "semilla": 7},
    {"nombre": "unet_b", "tipo": "unet", "dias_clim": 45, "npc": 48, "npc_cnn": 16, "epocas": 12, "semilla": 42},
    {"nombre": "unet_b_s7", "tipo": "unet", "dias_clim": 45, "npc": 48, "npc_cnn": 16, "epocas": 12, "semilla": 7},
    {"nombre": "unet_res", "tipo": "unet_res", "dias_clim": 45, "npc": 48, "npc_cnn": 0, "lam": 300.0,
     "epocas": 10, "semilla": 42},
]
# Pesos por variable (RH, T, U, V). En validacion, la U-Net residual mejora T, U y V
# pero no RH, asi que para RH se usan solo Ridge, U-Net A y U-Net B.
_RH = [1 / 3, 1 / 6, 1 / 6, 1 / 6, 1 / 6, 0.0]
_TUV = [1 / 4, 1 / 8, 1 / 8, 1 / 8, 1 / 8, 1 / 4]
PESOS = [[_RH[i], _TUV[i], _TUV[i], _TUV[i]] for i in range(len(COMPONENTES))]


def _ridge_fuera_de_muestra(prep, X, times, Y, lam, bloques=5):
    """Predicciones de Ridge para el train sin usar cada bloque temporal en su propio ajuste,
    para que la U-Net residual aprenda los errores reales de Ridge."""
    f = a_fechas(times).astype("int64")
    cortes = np.quantile(f, np.linspace(0, 1, bloques + 1))
    R = np.empty_like(Y)
    for k in range(bloques):
        m = (f >= cortes[k]) & ((f < cortes[k + 1]) if k < bloques - 1 else True)
        beta = ajustar_ridge(prep, X[~m], times[~m], Y[~m], lam)
        R[m] = predecir_ridge(prep, X[m], times[m], beta)
    return R


def _insumos_res(prep, X, times, R):
    C, h = prep.rasgos_cnn(X, times)
    Ar = np.transpose(prep.objetivo(R, h), (0, 3, 1, 2)).astype(np.float32)
    Ar = np.pad(Ar, ((0, 0), (0, 0), (0, C.shape[2] - Ar.shape[2]), (0, C.shape[3] - Ar.shape[3])), mode="edge")
    return np.ascontiguousarray(np.concatenate([C, Ar], 1)), h


def entrenar_componente(c, static, X, Y, times, verbose=False):
    prep = Preparador(static, c.get("dias_clim"), c.get("npc", 48), c.get("npc_cnn", 16)).ajustar(X, Y, times)
    if c["tipo"] == "ridge":
        return prep, ajustar_ridge(prep, X, times, Y, c["lam"])
    if c["tipo"] == "unet":
        C, h = prep.rasgos_cnn(X, times)
        modelo, _, _ = entrenar_unet(C, prep.objetivo(Y, h), epocas=c["epocas"], semilla=c["semilla"], verbose=verbose)
        return prep, modelo
    # unet_res: U-Net que corrige el error de Ridge
    R = _ridge_fuera_de_muestra(prep, X, times, Y, c["lam"])
    C, h = _insumos_res(prep, X, times, R)
    T = prep.objetivo(Y, h) - prep.objetivo(R, h)
    modelo, _, _ = entrenar_unet(C, T, epocas=c["epocas"], semilla=c["semilla"], verbose=verbose)
    beta = ajustar_ridge(prep, X, times, Y, c["lam"])
    return prep, {"beta": beta, "unet": modelo}


def predecir_componente(c, prep, obj, X, times):
    if c["tipo"] == "ridge":
        return predecir_ridge(prep, X, times, obj)
    if c["tipo"] == "unet":
        C, h = prep.rasgos_cnn(X, times)
        return prep.desde_anomalia(predecir_unet(obj, C, None, prep.ny, prep.nx), h)
    R = predecir_ridge(prep, X, times, obj["beta"])
    C, h = _insumos_res(prep, X, times, R)
    return prep.desde_anomalia(prep.objetivo(R, h) + predecir_unet(obj["unet"], C, None, prep.ny, prep.nx), h)


def guardar_componente(c, prep, obj, carpeta):
    import os
    os.makedirs(carpeta, exist_ok=True)
    prep.guardar(os.path.join(carpeta, f"{c['nombre']}_preparador.npz"))
    if c["tipo"] == "ridge":
        np.save(os.path.join(carpeta, f"{c['nombre']}_beta.npy"), obj)
        return
    import torch
    if c["tipo"] == "unet_res":
        np.save(os.path.join(carpeta, f"{c['nombre']}_beta.npy"), obj["beta"])
        obj = obj["unet"]
    torch.save(obj.state_dict(), os.path.join(carpeta, f"{c['nombre']}.pt"))


def cargar_componente(c, carpeta):
    import os
    prep = Preparador.cargar(os.path.join(carpeta, f"{c['nombre']}_preparador.npz"))
    if c["tipo"] == "ridge":
        return prep, np.load(os.path.join(carpeta, f"{c['nombre']}_beta.npy"))
    import torch
    canales = 25 + (prep.npc_cnn or 0) + (4 if c["tipo"] == "unet_res" else 0)
    m = construir_unet(canales)
    m.load_state_dict(torch.load(os.path.join(carpeta, f"{c['nombre']}.pt"), map_location="cpu"))
    m.eval()
    if c["tipo"] == "unet_res":
        return prep, {"beta": np.load(os.path.join(carpeta, f"{c['nombre']}_beta.npy")), "unet": m}
    return prep, m


def predecir_ensamble(componentes, cargados, X, times, pesos=None):
    """Promedio ponderado; cada peso puede ser un numero o un vector por variable (RH, T, U, V)."""
    pesos = pesos or [1 / len(componentes)] * len(componentes)
    P = sum(np.asarray(w, np.float32) * predecir_componente(c, p, o, X, times)
            for w, c, (p, o) in zip(pesos, componentes, cargados))
    P[..., 0] = np.clip(P[..., 0], 0, 100)
    return P

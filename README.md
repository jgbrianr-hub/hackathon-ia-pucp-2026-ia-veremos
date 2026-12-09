# Agroclima Áncash + Ventana de Cumbre · Cordillera Blanca

**Equipo IA veremos · Hackathon IA PUCP 2026**

Dos apps sobre el mismo modelo de IA, que lleva el pronóstico global GFS (~27 km) a la grilla de 3 km del modelo físico WRF. Las apps de clima comunes dan un solo número para el valle, la chacra y el nevado; nosotros damos uno por cada celda de 3 km.

## 🌱 Agroclima Áncash (producto principal, desplegado)

**👉 https://hackaton-pucp.vercel.app/** (se abre en el celular o la computadora, sin instalar nada)

Para agricultores y comunidades de la Cordillera Blanca:

- **Mapa interactivo** de los próximos 7 días a 3 km: temperatura mínima y máxima, humedad y viento por celda.
- **¿Se puede cultivar?** Papa, maíz, quinua, haba, cebada y kiwicha: apto / con riesgo / no apto en cada celda, con el motivo.
- **Alertas urgentes** de helada o viento fuerte para hoy y mañana, "mi parcela" y notificaciones del navegador.
- **Datos en vivo de nuestro modelo:** `app/exportar_agroclima.py` baja el GFS de hoy, lo pasa por nuestra U-Net y genera el `forecast.json` que lee la web. Código en [`web/`](web/).

## ⛰️ Ventana de Cumbre (segunda app, local)

Para andinistas y guías: ¿a dónde y cuándo salir a la montaña? Toma el mismo GFS de hoy, lo pasa por nuestro modelo y responde lo que importa antes de salir:

- **Mapa interactivo de la cordillera:** la grilla de 3 km sobre un mapa real, por día y hora, con capas de riesgo, sensación térmica, viento, temperatura y humedad, y la opción de compararla con el GFS sin nuestro modelo.
- **¿A dónde conviene ir?** Comparador de las 8 rutas: la mejor ventana de cada una, ordenadas de mejor a peor, y un semáforo por día para elegir destino y fecha.
- **¿Cuál es la mejor ventana para salir** en las próximas 24 a 72 horas, según la duración de mi salida y el horario en que puedo estar en ruta?
- **Hora por hora en mi punto:** temperatura, sensación térmica, viento y humedad, con semáforo 🟢🟡🔴 y el motivo.
- **Mapa "app común vs. nuestro modelo":** la sensación térmica a 27 km frente a 3 km, con las rutas marcadas.
- **Parte para WhatsApp,** listo para pegar en el grupo de la cordada.

Puntos incluidos: Huaraz, Laguna Churup, Laguna 69 / Llanganuco, campo base Huascarán, Refugio Perú (Pisco), Laguna Parón, campo base Ishinca, Vallunaraju y Pastoruri.

**Video pitch:** [link]
**Integrantes:** Brayan Chumpitaz Angeles · Korayma Heleen Nieto Ramirez · Jose Cortez Flores · Brian Jurado Gamero

---

## Cómo correrlo (5 minutos)

```bash
git clone https://github.com/jgbrianr-hub/hackathon-ia-pucp-2026-ia-veremos.git
cd hackathon-ia-pucp-2026-ia-veremos
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

1. **Relieve:** baja `static.npz` de la [pestaña Data de la competencia](https://www.kaggle.com/competitions/hackathon-ia-pucp-2026/data) y ponlo en `data/`. La data no se sube a este repositorio porque las reglas no permiten redistribuirla.
2. **Pesos:** `models/modelo.pt` y `models/normalizacion.npz` ya están en el repo (los genera el notebook de entrenamiento).
3. **Ejecuta:**

```bash
streamlit run app/app.py
```

Se abre en `http://localhost:8501`. La primera carga descarga el GFS actual de Open-Meteo (gratis, sin API key) y lo guarda en caché por una hora.

## Cómo funciona

```text
GFS actual (Open-Meteo, 17×13, ~27 km)
   └─ app/gfs_forecast.py        ventanas [t-2, t-1, t]
       └─ app/modelo.py          NUESTRO MODELO DE KAGGLE → mapas 70×35 a 3 km (RH, T, U, V)
           └─ app/montana.py     sensación térmica, viento, semáforo, mejor ventana, parte de WhatsApp
               └─ app/app.py     interfaz (Streamlit)
```

- El producto usa **nuestra U-Net** (`models/modelo.pt`), la misma de la submission `unet_v2_gfs` (0.48882 en Kaggle) y uno de los componentes de nuestro mejor envío, un ensamble de 4 modelos (0.50937). Detalle en [`REPORTE_PRODUCTO.md`](REPORTE_PRODUCTO.md). Para entrenar y para las submissions se usó **solo la data oficial**; el GFS de Open-Meteo es únicamente la entrada del modelo en el producto.
- Sensación térmica: fórmula de *wind chill* de Environment Canada / NWS (válida con T ≤ 10 °C y viento > 4.8 km/h).
- Semáforo (ajustable en la app): 🔴 viento ≥ 32 km/h o sensación ≤ −6 °C · 🟡 viento ≥ 22 km/h, sensación ≤ 0 °C o humedad ≥ 90 % · 🟢 el resto.

## Modelo y reproducibilidad

- `train/submission_notebook.ipynb`: notebook reproducible (ejecutado, con salidas) que entrena la U-Net de la app solo con la data oficial y genera su `submission.csv`. Corre en Kaggle, Colab o una GPU local (lo corrimos en una GTX 1650).
- `train/submission_notebook_v3_ejecutado.ipynb` y `train/submission_notebook_v3b.ipynb`: la variante con ventana temporal centrada (8 semillas) que entra al ensamble final. `train/promediar_submissions.py` arma el ensamble.
- `train/brayan/`: modelo de Brayan Chumpitaz (Ridge + U-Nets), con notebook, código y pesos.
- `train/ENSAMBLE.md`: cómo se combinan los 4 modelos en la submission final, con los comandos para reproducirla.
- `train/diagnostico_errores.ipynb`: diagnóstico del error fuera de muestra por variable, altitud y hora (resultados en `train/diagnostico/`).
- La última celda (`train/celda_exportar_modelo.py`) guarda `models/modelo.pt` y `models/normalizacion.npz`, que son los que carga la app.
- Detalle del modelo, validación y limitaciones: [`REPORTE_PRODUCTO.md`](REPORTE_PRODUCTO.md).

## Agroclima Áncash (web)

Segundo producto, en [`web/`](web/): una web responsive (celular y escritorio) para las comunidades de la zona.

- **Mapa interactivo** de las predicciones de nuestro ensamble en la grilla de 3 km: temperatura mínima y máxima, humedad y viento por día.
- **¿Se puede cultivar?** Papa, maíz, quinua, haba, cebada y kiwicha: apto / con riesgo / no apto por celda, con el motivo.
- **Alertas urgentes** de helada o viento fuerte (hoy y mañana), en la página y como notificación del navegador; cada usuario puede guardar "mi parcela".

Se conecta en vivo a nuestro modelo: `app/exportar_agroclima.py` descarga el GFS de hoy (Open-Meteo), lo lleva a 3 km con nuestra U-Net y escribe `web/public/data/forecast.json` con el resumen diario de los próximos días (mismo formato). Desde la raíz del repo:

```bash
python app/exportar_agroclima.py --salida web/public/data/forecast.json
```

Es una app Next.js independiente de la de Streamlit:

```bash
cd web
bun install      # o npm install
bun dev          # http://localhost:3000
```

Detalle en [`web/README.md`](web/README.md).

## Estructura

```text
├── app/
│   ├── app.py                 ← la app (Streamlit)
│   ├── modelo.py              ← carga y aplica nuestro modelo
│   ├── montana.py             ← lógica para andinistas
│   ├── estilo.py              ← diseño visual (boletín de montaña)
│   ├── mapa.py                ← mapa interactivo de la grilla de 3 km
│   ├── exportar_agroclima.py  ← genera el forecast.json de Agroclima con el GFS de hoy
│   ├── gfs_forecast.py        ← GFS actual desde Open-Meteo (plantilla oficial)
│   └── ejemplo_producto.py    ← ejemplo de la plantilla (no se usa)
├── train/
│   ├── submission_notebook.ipynb          ← U-Net de la app
│   ├── submission_notebook_v3*.ipynb      ← variante del ensamble
│   ├── diagnostico_errores.ipynb          ← dónde falla el modelo
│   ├── diagnostico/                       ← tablas del diagnóstico
│   ├── brayan/                            ← modelo de Brayan (40 % del ensamble)
│   ├── ENSAMBLE.md                        ← receta de la submission final
│   ├── promediar_submissions.py
│   └── celda_exportar_modelo.py
├── web/                       ← Agroclima Áncash (Next.js)
├── docs/                      ← figuras del reporte
├── models/                    ← pesos del modelo final
├── data/                      ← aquí va static.npz (no se sube)
└── REPORTE_PRODUCTO.md
```

## Data

Carhuancho, C., Villanueva, E., Yarlequé, C., Principe, R. E., & Castromonte, M. (2025). *Generating high-resolution climate data in the Andes using artificial intelligence: A lightweight alternative to the WRF model.* Artificial Intelligence in Geosciences, 6, 100143. https://doi.org/10.1016/j.aiig.2025.100143

Ventana de Cumbre es una herramienta de apoyo. No reemplaza el criterio de un guía certificado ni la observación en campo.

Licencia: MIT.

# ⛰️ Ventana de Cumbre · Cordillera Blanca

**Equipo IA veremos · Hackathon IA PUCP 2026**

El pronóstico a 3 km que necesita un andinista o un guía para decidir **cuándo salir a la ruta**.

Las apps de clima comunes usan el pronóstico global GFS, con celdas de ~27 km: un mismo número para Huaraz, un campo base y un nevado. Ventana de Cumbre toma ese mismo GFS, lo pasa por nuestro modelo de IA (entrenado para imitar al modelo físico WRF a 3 km) y responde lo que importa antes de salir:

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

- El producto usa **los mismos pesos** de nuestra submission final de Kaggle. Para entrenar y para la submission se usó **solo la data oficial**; el GFS de Open-Meteo es únicamente la entrada del modelo en el producto.
- Sensación térmica: fórmula de *wind chill* de Environment Canada / NWS (válida con T ≤ 10 °C y viento > 4.8 km/h).
- Semáforo (ajustable en la app): 🔴 viento ≥ 32 km/h o sensación ≤ −6 °C · 🟡 viento ≥ 22 km/h, sensación ≤ 0 °C o humedad ≥ 90 % · 🟢 el resto.

## Modelo y reproducibilidad

- `train/submission_notebook.ipynb`: notebook reproducible que entrena el modelo solo con la data oficial y genera el `submission.csv` de nuestra submission final. Corre en Kaggle (GPU T4) o Colab.
- La última celda (`train/celda_exportar_modelo.py`) guarda `models/modelo.pt` y `models/normalizacion.npz`, que son los que carga la app.
- Detalle del modelo, validación y limitaciones: [`REPORTE_PRODUCTO.md`](REPORTE_PRODUCTO.md).

## Estructura

```text
├── app/
│   ├── app.py                 ← la app (Streamlit)
│   ├── modelo.py              ← carga y aplica nuestro modelo
│   ├── montana.py             ← lógica para andinistas
│   ├── gfs_forecast.py        ← GFS actual desde Open-Meteo (plantilla oficial)
│   └── ejemplo_producto.py    ← ejemplo de la plantilla (no se usa)
├── train/
│   ├── submission_notebook.ipynb
│   └── celda_exportar_modelo.py
├── models/                    ← pesos del modelo final
├── data/                      ← aquí va static.npz (no se sube)
└── REPORTE_PRODUCTO.md
```

## Data

Carhuancho, C., Villanueva, E., Yarlequé, C., Principe, R. E., & Castromonte, M. (2025). *Generating high-resolution climate data in the Andes using artificial intelligence: A lightweight alternative to the WRF model.* Artificial Intelligence in Geosciences, 6, 100143. https://doi.org/10.1016/j.aiig.2025.100143

Ventana de Cumbre es una herramienta de apoyo. No reemplaza el criterio de un guía certificado ni la observación en campo.

Licencia: MIT.

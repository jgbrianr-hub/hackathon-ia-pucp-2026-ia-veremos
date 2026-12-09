# Reporte del producto · IA veremos

**Integrantes:** Brayan Chumpitaz Angeles, Korayma Heleen Nieto Ramirez, Jose Cortez Flores, Brian Jurado Gamero
**Producto principal:** Agroclima Áncash, desplegado en https://hackaton-pucp.vercel.app/ (código en `web/`, datos generados con `app/exportar_agroclima.py`)
**Segunda app:** Ventana de Cumbre, se ejecuta en local (`streamlit run app/app.py`)
**Video pitch:** [link]

---

## 1. ¿Qué modelo o arquitectura usaron?

Una **U-Net que trabaja directamente en la grilla de 3 km** (`app/red.py`, entrenada en `train/submission_notebook.ipynb`):

- **Entradas:** las horas t-2, t-1 y t del GFS (17×13×4), normalizadas. Pasan por dos caminos: un encoder convolucional a baja resolución, que capta la situación de gran escala (incluidos los ~1° de margen alrededor de la zona) y se lleva a la grilla de 3 km con `grid_sample` por coordenadas reales, y el GFS interpolado directamente a 3 km. A eso se suman el relieve (DEM), sus pendientes norte-sur y este-oeste, el relieve local (DEM menos su versión suavizada), latitud y longitud, un mapa estático aprendido, una referencia a 3 km y la hora del día.
- **Salida:** la desviación de RH, T, U y V respecto de la referencia (GFS interpolado a 3 km con corrección por altura), en la grilla de 70×35.
- **Pérdida:** MSE ponderado por variable según su peso en la métrica oficial (RMSE dividido entre el RMSE de la climatología).
- **Validación:** corte temporal, con las últimas dos semanas de junio de 2024 como validación y sin split aleatorio.
- **Modelo final:** reentrenado con toda la data de train (febrero a junio) y ensamble de semillas. La app carga esos mismos pesos y promedia igual que el notebook.

| | |
|---|---|
| Arquitectura | U-Net de 3 niveles (48 filtros) + encoder GFS a baja resolución; referencia GFS interpolado con corrección por altura; ensamble de 3 semillas |
| Parámetros / tamaño de los pesos | ~1.2 M parámetros por red · 14.7 MB los 3 pesos (`models/modelo.pt`) |
| Score en el leaderboard público | U-Net sola: 0.48882 · Ensamble final del equipo (4 modelos): 0.50937 |
| Score en tu validación local | 0.367 (últimas 2 semanas de junio; referencia climatológica: 0.352) |
| Tiempo de inferencia (24 horas de pronóstico) y hardware | Menos de 1 s en CPU de laptop (i5); entrenamiento ~30 min en GTX 1650 |

**Hallazgo clave.** El train va de febrero a junio (temporada de lluvias) y el test es julio–agosto (temporada seca). Predecir la desviación respecto de la climatología de train arrastra el patrón de lluvias; predecirla respecto del **GFS interpolado a 3 km con corrección de temperatura por altura (−6.5 °C/km)** sigue a la estación real. En validación esta referencia ganó (0.367 vs. 0.352) y la U-Net subió de 0.4737 a 0.4888 en el leaderboard.

**Ensamble.** La submission final promedia cuatro modelos del equipo que se equivocan distinto (sobre todo en viento), con pesos simples fijados de antemano: la v3 de Brayan (0.4886) 40 %, la U-Net v2 (0.4888) 25 %, una U-Net v3 con ventana t−2…t+2 y 64 filtros (8 semillas) 20 % y la U-Net v1 (0.4737) 15 % → **0.5094**. Ningún modelo solo pasa de 0.489. El producto usa la U-Net v2, el mejor modelo individual del equipo, que también es una de las dos submissions finales.

### Fundamentos del enfoque

- **Model Output Statistics (MOS).** Corregir estadísticamente la salida de un modelo numérico es la base del post-procesamiento meteorológico desde Glahn y Lowry (1972). Nuestro modelo es un MOS espacial: en vez de una regresión lineal por estación, una red neuronal aprende la corrección en toda la grilla de 3 km.
- **Combinación de pronósticos.** El ensamble final sigue a Bates y Granger (1969): combinar pronósticos que se equivocan distinto reduce el error. Usamos pesos simples y fijos, no afinados contra el leaderboard público, porque en la práctica el promedio simple suele rendir igual o mejor fuera de muestra que los pesos "óptimos" estimados.
- **Cambio de régimen estacional.** El entrenamiento cubre la temporada de lluvias y el test la temporada seca. Tomar como referencia el GFS contemporáneo, en vez del promedio histórico de entrenamiento, evita proyectar el régimen equivocado.
- **Downscaling con redes convolucionales.** Tratar el downscaling como super-resolución de imágenes tiene antecedente directo en DeepSD (Vandal et al., 2017). La data y el problema vienen de Carhuancho et al. (2025).

**Referencias**
- Bates, J. M., & Granger, C. W. J. (1969). The combination of forecasts. *Journal of the Operational Research Society*, 20(4), 451–468.
- Carhuancho, C., Villanueva, E., Yarlequé, C., Principe, R. E., & Castromonte, M. (2025). Generating high-resolution climate data in the Andes using artificial intelligence: A lightweight alternative to the WRF model. *Artificial Intelligence in Geosciences*, 6, 100143.
- Glahn, H. R., & Lowry, D. A. (1972). The use of Model Output Statistics (MOS) in objective weather forecasting. *Journal of Applied Meteorology*, 11(8), 1203–1211.
- Vandal, T., Kodra, E., Ganguly, S., Michaelis, A., Nemani, R., & Ganguly, A. R. (2017). DeepSD: Generating high resolution climate change projections through single image super-resolution. *Proceedings of the 23rd ACM SIGKDD*, 1663–1672.

## 2. ¿Para quién es y qué problema le resuelve?

**Agroclima Áncash** es para **agricultores y comunidades de la Cordillera Blanca** y para las agencias agrarias que los acompañan. Deciden qué sembrar y cuándo proteger sus cultivos de una helada o del viento con pronósticos de ~27 km que mezclan el valle del Santa con las punas. Con Agroclima ven, para su propia celda de 3 km, si cada cultivo está apto o en riesgo en los próximos 7 días y reciben alertas de helada o viento para hoy y mañana.

**Ventana de Cumbre** (segunda app) es para **andinistas y guías de montaña**:

Para **andinistas y guías de montaña de la Cordillera Blanca**: los guías que trabajan desde Huaraz y los visitantes que suben cada temporada a Laguna 69, Churup, Ishinca, Pisco o Vallunaraju.

Antes de salir tienen que decidir **qué día y a qué hora arrancar**. Hoy lo deciden con apps de clima globales que dan un solo valor para una celda de ~27 km, que mezcla la ciudad, el valle y el glaciar. Ese número no dice cuánto frío ni cuánto viento habrá en el campo base o en la morrena. Con Ventana de Cumbre ven la sensación térmica y el viento en su punto, hora por hora, y reciben una ventana concreta para salir y el motivo si una hora no es recomendable.

## 3. ¿Cuál es la propuesta de valor del producto?

**Agroclima** convierte el pronóstico de 3 km en una respuesta para la chacra (¿se puede cultivar?, ¿hay helada mañana?), gratis, desde el celular y sin instalar nada. Le avisa al agricultor con tiempo para proteger su cosecha.

Ventana de Cumbre responde **"¿cuándo salgo?"** con el detalle de un modelo físico de 3 km, en segundos y gratis, en vez de un número promedio de 27 km. Menos salidas abortadas, menos exposición a viento y frío extremo, y un parte listo para compartir con la cordada.

## 4. ¿Por qué tu producto es diferente a algo usual?

- **Resolución de 3 km sobre el relieve real**, frente a los ~27 km de las apps comunes. La propia app muestra los dos mapas lado a lado para que se vea la diferencia.
- **Responde una decisión, no solo muestra datos:** da la mejor ventana según la duración de la salida y el horario permitido, con un semáforo que explica el motivo.
- **Hecha para la montaña:** sensación térmica, viento en km/h, puntos de partida y campamentos reales, y umbrales que el guía puede ajustar.
- **Lista para compartir:** genera el parte en texto para WhatsApp, que es como se coordinan las cordadas.

## 5. ¿Cómo usa el producto la salida de tu modelo?

**Agroclima Áncash:**

1. `app/exportar_agroclima.py` descarga el GFS actual (Open-Meteo), aplica nuestra U-Net con los mismos pesos de Kaggle y obtiene RH, T, U y V cada hora en las 2,450 celdas de 3 km para los próximos días.
2. Resume cada día (hora de Lima) por celda: temperatura mínima, máxima y media, humedad media y viento máximo, y lo escribe en `web/public/data/forecast.json`.
3. La web (`web/`, Next.js + Leaflet) pinta esos valores sobre el mapa, evalúa la aptitud de seis cultivos con umbrales de temperatura, humedad y viento, y lanza alertas de helada (mínima ≤ −1 °C) o viento fuerte (≥ 60 km/h) para hoy y mañana.

**Ventana de Cumbre:**

1. `gfs_forecast.py` descarga el GFS actual de Open-Meteo para la grilla de 17×13 y lo guarda en caché por una hora.
2. `modelo.py` arma las ventanas [t-2, t-1, t], normaliza con las mismas estadísticas del entrenamiento y aplica **nuestro modelo de Kaggle, con los mismos pesos**. Devuelve mapas de 70×35 a 3 km de RH, T, U y V para cada hora.
3. `montana.py` convierte esos mapas en lo que entiende el usuario: temperatura en °C, velocidad y dirección del viento (a partir de U y V), sensación térmica (con T y viento) y probable nubosidad (con RH). Asigna un semáforo por hora y busca el bloque de horas seguidas con menor riesgo.
4. `app.py` abre con un **comparador de rutas**: para las 8 rutas busca la mejor ventana de la salida que el usuario indicó, las ordena de mejor a peor y arma un semáforo por día. Así responde a dónde conviene ir y qué día. Un **mapa interactivo** muestra la grilla de 3 km sobre un mapa real, por hora y por capa (riesgo, sensación térmica, viento, temperatura, humedad), y permite compararla con el GFS sin nuestro modelo. Luego, para la ruta elegida, muestra la recomendación, la tabla hora por hora, el mapa de 3 km frente al GFS interpolado y el parte de WhatsApp.

No se reentrena nada con Open-Meteo: el GFS es solo la entrada del modelo.

## 6. Limitaciones y próximos pasos

### Dónde se equivoca el modelo (diagnóstico fuera de muestra)

Para medir el error sin trampa, reentrenamos una semilla del modelo final (`k5_w64`) **sin** las dos últimas semanas de junio de 2024. La normalización y la climatología también se calcularon sin esas semanas. Luego comparamos, en ese bloque de 14 días y contra el WRF, tres pronósticos: nuestro modelo, el GFS interpolado a 3 km (lo que haría una app común) y la climatología horaria. Notebook: `train/diagnostico_errores.ipynb`; resultados en `train/diagnostico/`.

| RMSE en validación | Humedad (%) | Temperatura (°C) | Viento U (m/s) | Viento V (m/s) |
|---|---|---|---|---|
| GFS interpolado | 15.44 | 3.59 | 2.55 | 2.66 |
| Climatología horaria | 17.18 | 2.01 | 2.26 | 1.95 |
| **Nuestro modelo** | **9.96** | **0.91** | **1.63** | **1.55** |
| Reducción vs. GFS | 36 % | 75 % | 36 % | 42 % |

![Diagnóstico del error por altitud y hora](docs/diagnostico_error.png)

*a) Reducción del RMSE frente al GFS interpolado, por banda de altitud. b) Score de la competencia (1 − promedio de RMSE/C) por hora de Lima. Una semilla, 336 horas de validación (16–30 de junio de 2024).*

Lo que encontramos:

- **El modelo le gana al GFS y a la climatología los 14 días del bloque**, en todas las bandas de altitud y en las cuatro variables. La ganancia no depende de un par de días buenos.
- **La temperatura es lo más sólido:** el error baja 74–76 % en todas las alturas. La corrección por altura sola apenas mejora el GFS (de 3.76 a 3.59 °C); el resto lo aprende la red.
- **El viento es lo más débil.** En relación con la escala de la métrica, es la variable con más error (RMSE/C de 0.61 en U y 0.74 en V, frente a 0.39 en humedad). La ventaja en viento V cae con la altura, de 47 % bajo 3,000 m a 24 % sobre 5,000 m. En las 52 celdas sobre 5,000 m, el viento V del modelo es apenas 7 % mejor que la climatología.
- **La humedad falla más en altura:** el error sube de 8.6 % bajo 3,000 m a 11.5 % sobre 4,500 m, y la mejora frente al GFS es mínima entre 4,000 y 4,500 m (18 %).
- **Las horas difíciles** son la tarde (15:00–17:00, cuando el viento del modelo es peor) y la madrugada (03:00–08:00, cuando falla más la humedad). La tarde coincide con el descenso de muchas cumbres, así que el viento de esa hora se debe leer con margen. El pico de acierto a las 19:00 no es meteorológico: coincide con las 00 UTC, cuando casi con seguridad arranca cada corrida del WRF y sus campos todavía se parecen al GFS.

**Alcance:** es una sola semilla y un bloque de 2 semanas al final de la temporada de lluvias. El test de Kaggle y el uso real de la app (julio–agosto) son temporada seca, así que estos números describen ese bloque y no toda la Cordillera Blanca ni todo el año. El score de este bloque (0.454) no es comparable con el de Kaggle.

### Otras limitaciones

- **Agroclima se actualiza al correr el script** (hoy, a mano). Siguiente paso: programarlo cada 6 horas con GitHub Actions. Sus umbrales por cultivo son referenciales (validar con INIA y la Agencia Agraria) y no considera lluvia, riego ni suelo.
- **Altura:** una celda de 3 km promedia el relieve, así que una cumbre de 6,000 m aparece más baja y más templada. La app muestra la altura de la celda para que el usuario lo sepa. Siguiente paso: corrección por gradiente térmico hasta la altura exacta del punto.
- **Variables:** el modelo no predice precipitación, nieve ni tormentas eléctricas. La humedad alta solo se usa como señal de posible nube.
- **Datos de entrenamiento:** solo febrero a junio de 2024, temporada de lluvias. El modelo se usa en temporada seca; por eso la referencia es el GFS del día y no la climatología de entrenamiento. Falta validar con un año completo.
- Próximos pasos: mejorar el viento en cumbres (más contexto del relieve o datos de estaciones), alertas por WhatsApp o Telegram a una hora fija, más rutas, versión en quechua para comunidades y validación con estaciones del SENAMHI y con guías de la AGMP.

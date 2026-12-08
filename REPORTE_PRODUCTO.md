# Reporte del producto · IA veremos

**Integrantes:** Brayan Chumpitaz Angeles, Korayma Heleen Nieto Ramirez, Jose Cortez Flores, Brian Jurado Gamero
**Producto:** Ventana de Cumbre. Se ejecuta en local, ver README (`streamlit run app/app.py`)
**Video pitch:** [link]

---

## 1. ¿Qué modelo o arquitectura usaron?

Una **U-Net que trabaja directamente en la grilla de 3 km** (`app/red.py`, entrenada en `train/submission_notebook.ipynb`):

- **Entradas:** las horas t-2, t-1 y t del GFS (17×13×4), normalizadas. Pasan por dos caminos: un encoder convolucional a baja resolución, que capta la situación de gran escala (incluidos los ~1° de margen alrededor de la zona) y se lleva a la grilla de 3 km con `grid_sample` por coordenadas reales, y el GFS interpolado directamente a 3 km. A eso se suman el relieve (DEM), sus pendientes norte-sur y este-oeste, el relieve local (DEM menos su versión suavizada), latitud y longitud, un mapa estático aprendido, la climatología de esa hora y la hora del día.
- **Salida:** la anomalía de RH, T, U y V respecto de la climatología horaria, en la grilla de 70×35.
- **Pérdida:** MSE ponderado por variable según su peso en la métrica oficial (RMSE dividido entre el RMSE de la climatología).
- **Validación:** corte temporal, con las últimas dos semanas de junio de 2024 como validación y sin split aleatorio.
- **Modelo final:** reentrenado con toda la data de train (febrero a junio) y ensamble de semillas. La app carga esos mismos pesos y promedia igual que el notebook.

| | |
|---|---|
| Arquitectura | U-Net 3 niveles + encoder GFS a baja resolución, ensamble de semillas |
| Parámetros / tamaño de los pesos | ~1.2 M parámetros por red · [completar] MB |
| Score en el leaderboard público | [completar] |
| Score en tu validación local | [completar, sale en el notebook] |
| Tiempo de inferencia (24 horas de pronóstico) y hardware | [medir: segundos en CPU de laptop] |

## 2. ¿Para quién es y qué problema le resuelve?

Para **andinistas y guías de montaña de la Cordillera Blanca**: los guías que trabajan desde Huaraz y los visitantes que suben cada temporada a Laguna 69, Churup, Ishinca, Pisco o Vallunaraju.

Antes de salir tienen que decidir **qué día y a qué hora arrancar**. Hoy lo deciden con apps de clima globales que dan un solo valor para una celda de ~27 km, que mezcla la ciudad, el valle y el glaciar. Ese número no dice cuánto frío ni cuánto viento habrá en el campo base o en la morrena. Con Ventana de Cumbre ven la sensación térmica y el viento en su punto, hora por hora, y reciben una ventana concreta para salir y el motivo si una hora no es recomendable.

## 3. ¿Cuál es la propuesta de valor del producto?

Ventana de Cumbre responde **"¿cuándo salgo?"** con el detalle de un modelo físico de 3 km, en segundos y gratis, en vez de un número promedio de 27 km. Menos salidas abortadas, menos exposición a viento y frío extremo, y un parte listo para compartir con la cordada.

## 4. ¿Por qué tu producto es diferente a algo usual?

- **Resolución de 3 km sobre el relieve real**, frente a los ~27 km de las apps comunes. La propia app muestra los dos mapas lado a lado para que se vea la diferencia.
- **Responde una decisión, no solo muestra datos:** da la mejor ventana según la duración de la salida y el horario permitido, con un semáforo que explica el motivo.
- **Hecha para la montaña:** sensación térmica, viento en km/h, puntos de partida y campamentos reales, y umbrales que el guía puede ajustar.
- **Lista para compartir:** genera el parte en texto para WhatsApp, que es como se coordinan las cordadas.

## 5. ¿Cómo usa el producto la salida de tu modelo?

1. `gfs_forecast.py` descarga el GFS actual de Open-Meteo para la grilla de 17×13 y lo guarda en caché por una hora.
2. `modelo.py` arma las ventanas [t-2, t-1, t], normaliza con las mismas estadísticas del entrenamiento y aplica **nuestro modelo de Kaggle, con los mismos pesos**. Devuelve mapas de 70×35 a 3 km de RH, T, U y V para cada hora.
3. `montana.py` convierte esos mapas en lo que entiende el usuario: temperatura en °C, velocidad y dirección del viento (a partir de U y V), sensación térmica (con T y viento) y probable nubosidad (con RH). Asigna un semáforo por hora y busca el bloque de horas seguidas con menor riesgo.
4. `app.py` muestra la recomendación, la tabla hora por hora, el mapa de 3 km frente al GFS interpolado y el parte de WhatsApp.

No se reentrena nada con Open-Meteo: el GFS es solo la entrada del modelo.

## 6. Limitaciones y próximos pasos

- **Altura:** una celda de 3 km promedia el relieve, así que una cumbre de 6,000 m aparece más baja y más templada. La app muestra la altura de la celda para que el usuario lo sepa. Siguiente paso: corrección por gradiente térmico hasta la altura exacta del punto.
- **Variables:** el modelo no predice precipitación, nieve ni tormentas eléctricas. La humedad alta solo se usa como señal de posible nube.
- **Viento:** es la variable con más error del modelo, porque depende mucho del relieve fino.
- **Datos de entrenamiento:** solo febrero a junio de 2024. Falta validar en la temporada de lluvias.
- Próximos pasos: alertas por WhatsApp o Telegram a una hora fija, más rutas, versión en quechua para comunidades y validación con estaciones del SENAMHI y con guías de la AGMP.

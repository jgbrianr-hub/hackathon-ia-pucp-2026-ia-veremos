# Modelo de Brayan Chumpitaz (40 % del ensamble final)

Ensamble propio: **Ridge por píxel + U-Net A y B (dos semillas cada una) + U-Net residual sobre Ridge**. Predice la anomalía de cada píxel respecto de su climatología horaria, con pesos por variable (`modelo/config.json`).

| Archivo | Para qué sirve |
|---|---|
| `notebook-kaggle-cordillera-blanca.ipynb` | El entrenamiento completo dentro de Kaggle |
| `nucleo_modelo.py` | Código del modelo: interpolación, Ridge, U-Net, ensamble y submission |
| `entrenar_final.py` | Receta reproducible: entrena con la data oficial y genera `submission.csv` y `modelo/` |
| `modelo/` | Pesos ya entrenados con todo el train |

```bash
pip install -r train/brayan/requirements_brayan.txt
python train/brayan/entrenar_final.py --data data            # 45 a 60 min en CPU, 10 a 15 con GPU
python train/brayan/entrenar_final.py --data data --validar  # puntajes en las dos últimas semanas de junio
```

Verificado: cargando los pesos de `modelo/` y prediciendo sobre `test.npz` se obtiene la misma submission que usamos en el ensamble (diferencia máxima 0.0001, por redondeo).

Validación propia (últimas dos semanas de junio, misma métrica): climatología 0.149, GFS interpolado −0.136, Ridge 0.441, U-Net A 0.444, U-Net B 0.431, U-Net residual 0.450, ensamble con pesos por variable 0.471.

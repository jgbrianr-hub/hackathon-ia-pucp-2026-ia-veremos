# Cómo se arma la submission final (0.50937 en el leaderboard público)

Promedio ponderado de cuatro submissions, todas entrenadas solo con la data oficial:

| Peso | Componente | Cómo se genera |
|---|---|---|
| 40 % | Modelo de Brayan (Ridge + U-Nets) | `train/brayan/entrenar_final.py` → `submission.csv` |
| 25 % | U-Net v2 (referencia GFS, 3 semillas), la misma de la app | `train/submission_notebook.ipynb` → `submission.csv` |
| 20 % | U-Net v3 (ventana t−2…t+2, 64 filtros, 8 semillas) | promedio simple de `submission_v3.csv` (`submission_notebook_v3.ipynb`) y `submission_v3b.csv` (`submission_notebook_v3b.ipynb`) |
| 15 % | U-Net v1 (primera versión, referencia climatológica, CPU) | versión 1 del notebook de Kaggle "IA veremos - submission final UNet" |

```bash
python train/promediar_submissions.py submission_v3.csv submission_v3b.csv -o submission_v3_8semillas.csv
python train/promediar_submissions.py sub_brayan.csv sub_unet_v2.csv submission_v3_8semillas.csv sub_unet_v1.csv \
       -w 0.40 0.25 0.20 0.15 -o submission_final.csv
```

Verificado: con estos comandos se reproduce la submission enviada (diferencia máxima 0.001, por el redondeo del paso intermedio).

Los pesos son redondos: más peso al modelo más fuerte y algo a cada variante distinta. Probamos solo unas pocas combinaciones en el leaderboard público y no ajustamos pesos finos, porque con pocas observaciones los pesos simples suelen ser más robustos que los estimados (Bates y Granger, 1969).

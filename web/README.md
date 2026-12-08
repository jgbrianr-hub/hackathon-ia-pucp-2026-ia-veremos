# Agroclima Áncash

Responsive web app (mobile + desktop) for communities of the Cordillera Blanca (Áncash, Peru):

- **Interactive map** of the model's forecast on its 3 km grid (70 × 35 cells): daily min/max temperature, humidity and wind.
- **Crop suitability** (papa, maíz, quinua, haba, cebada, kiwicha): Apto / Con riesgo / No apto per cell, worst day of the next 7 days, with the reasons.
- **Urgent alerts**: frost (daily min ≤ -1 °C) or wind ≥ 60 km/h in inhabited cells for today and tomorrow, plus the user's saved parcel. Shown in the page and as browser notifications (Android/desktop; iPhone only when added to the home screen).

Demo data: model predictions for Jul–Aug 2024 (`promedio4_v3_8semillas.csv`, ensemble mean of 8 seeds). Crop thresholds are reference values; validate with INIA / Agencia Agraria. Only temperature, humidity and wind are used (no rain or soil).

## Run

```bash
bun install
bun dev          # http://localhost:3000
bun run test     # unit tests for lib/
```

## Rebuild the data

`public/data/forecast.json` is generated from the ensemble submission CSV (`id,RH,T,U,V`, e.g. `promedio4_v3_8semillas.csv` built with `../train/promediar_submissions.py`; not committed, the root `.gitignore` excludes `*.csv`). Daily aggregates per cell, local time UTC-5. Run from `web/`:

```bash
bun run build:data path/to/promedio4_v3_8semillas.csv
```

The script asserts the day count and checks one cell against the raw rows. The source has no 2024-07-31 UTC slots, so 31 complete local days remain.

## Layout

- `lib/` — pure logic: grid geometry, crop assessment, alerts, colour scales (tested with `bun test`).
- `scripts/build-forecast.ts` — CSV → `public/data/forecast.json`.
- `app/components/` — `climate-app.tsx` (state, panels) and `grid-map.tsx` (Leaflet map).
- `public/sw.js` — minimal service worker for notifications.

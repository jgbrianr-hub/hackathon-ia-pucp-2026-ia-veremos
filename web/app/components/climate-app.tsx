"use client";

import { useEffect, useMemo, useState } from "react";
import { alertText, findAlerts, type Alert } from "@/lib/alerts";
import { STATUS, humidityScale, temperatureScale, windScale, type Scale } from "@/lib/colors";
import { CROPS, assessWindow } from "@/lib/crops";
import { dayValues, periodMeans, type Forecast } from "@/lib/forecast";
import { CELLS, cellCenter, nearestCell } from "@/lib/grid";
import GridMap, { TOWNS } from "./grid-map";

const WINDOW_DAYS = 7;
const PARCEL_KEY = "parcel";
const NOTIFIED_KEY = "notified-alerts";

type Layer = "suitability" | "tmin" | "tmax" | "rh" | "wind";
const LAYERS: { id: Layer; label: string; scale?: Scale }[] = [
  { id: "suitability", label: "Aptitud de cultivo" },
  { id: "tmin", label: "Temp. mínima", scale: temperatureScale },
  { id: "tmax", label: "Temp. máxima", scale: temperatureScale },
  { id: "rh", label: "Humedad", scale: humidityScale },
  { id: "wind", label: "Viento", scale: windScale },
];

const formatDay = (d: string, opts: Intl.DateTimeFormatOptions = { weekday: "short", day: "numeric", month: "short" }) =>
  new Date(`${d}T12:00:00`).toLocaleDateString("es-PE", opts);

const huaraz = nearestCell(TOWNS[0].lat, TOWNS[0].lon)!;

type Permission = NotificationPermission | "unsupported";

export default function ClimateApp() {
  const [f, setF] = useState<Forecast | null>(null);
  const [error, setError] = useState(false);
  const [day, setDay] = useState(0);
  const [layer, setLayer] = useState<Layer>("suitability");
  const [cropId, setCropId] = useState(CROPS[0].id);
  const [selected, setSelected] = useState<number>(huaraz);
  const [parcel, setParcel] = useState<number | null>(null);
  const [permission, setPermission] = useState<Permission>("default");

  useEffect(() => {
    fetch("/data/forecast.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((data: Forecast) => {
        setF(data);
        const saved = Number(localStorage.getItem(PARCEL_KEY));
        if (localStorage.getItem(PARCEL_KEY) !== null && saved >= 0 && saved < CELLS) {
          setParcel(saved);
          setSelected(saved);
        }
        setPermission("Notification" in window && "serviceWorker" in navigator ? Notification.permission : "unsupported");
      })
      .catch(() => setError(true));
    // Android Chrome only shows notifications through a service worker registration.
    navigator.serviceWorker?.register("/sw.js").catch(() => {});
  }, []);

  const crop = CROPS.find((c) => c.id === cropId)!;
  const means = useMemo(() => (f ? periodMeans(f) : null), [f]);
  const alerts = useMemo(() => (f && means ? findAlerts(f, means, day, parcel) : []), [f, means, day, parcel]);
  const alertCells = useMemo(() => new Set(alerts.flatMap((a) => a.cells)), [alerts]);

  const colors = useMemo(() => {
    if (!f) return [];
    return Array.from({ length: CELLS }, (_, c) => {
      if (layer === "suitability") return STATUS[assessWindow(crop, f, c, day, WINDOW_DAYS).level].color;
      const v = dayValues(f, day, c)[layer];
      return LAYERS.find((l) => l.id === layer)!.scale!.color(v);
    });
  }, [f, layer, crop, day]);

  // Notify each urgent alert once per device.
  useEffect(() => {
    if (!f || permission !== "granted" || !alerts.length) return;
    const notified = new Set<string>(JSON.parse(localStorage.getItem(NOTIFIED_KEY) ?? "[]"));
    const fresh = alerts.filter((a) => !notified.has(a.key));
    if (!fresh.length) return;
    navigator.serviceWorker.ready.then((reg) => {
      for (const a of fresh) {
        const { title, body } = alertText(a, f);
        reg.showNotification(title, { body, tag: a.key, icon: "/favicon.ico" });
        notified.add(a.key);
      }
      localStorage.setItem(NOTIFIED_KEY, JSON.stringify([...notified]));
    });
  }, [alerts, f, permission]);

  if (error) return <p className="p-6">No se pudieron cargar los datos del pronóstico. Recarga la página.</p>;
  if (!f) return <p className="p-6" role="status">Cargando pronóstico…</p>;

  const tooltip = (c: number) => {
    const v = dayValues(f, day, c);
    if (layer === "suitability") {
      const s = STATUS[assessWindow(crop, f, c, day, WINDOW_DAYS).level];
      return `${crop.name}: ${s.icon} ${s.label}`;
    }
    const l = LAYERS.find((x) => x.id === layer)!;
    return `${l.label}: ${v[layer]} ${l.scale!.unit}`;
  };

  const toggleParcel = () => {
    const next = parcel === selected ? null : selected;
    setParcel(next);
    if (next === null) localStorage.removeItem(PARCEL_KEY);
    else localStorage.setItem(PARCEL_KEY, String(next));
  };

  const enableNotifications = async () => setPermission(await Notification.requestPermission());

  return (
    <div className="flex h-dvh flex-col">
      <header className="border-b border-black/10 px-4 py-2 dark:border-white/15">
        <h1 className="text-lg font-semibold">Agroclima Áncash</h1>
        <p className="text-xs text-zinc-600 dark:text-zinc-400">
          Datos de demostración: pronóstico del modelo para jul–ago 2024 (Cordillera Blanca). Es una guía, no un aviso oficial: consulta a SENAMHI y a
          tu Agencia Agraria.
        </p>
      </header>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <div className="relative h-[48dvh] shrink-0 lg:h-auto lg:flex-1">
          <GridMap colors={colors} alertCells={alertCells} selected={selected} parcel={parcel} tooltip={tooltip} onSelect={setSelected} />
        </div>

        <aside className="min-h-0 flex-1 space-y-5 overflow-y-auto border-t border-black/10 p-4 lg:w-[26rem] lg:flex-none lg:border-l lg:border-t-0 dark:border-white/15">
          <AlertList alerts={alerts} f={f} permission={permission} onEnable={enableNotifications} onShow={setSelected} />

          <section aria-labelledby="day-label" className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <button className="btn" onClick={() => setDay(Math.max(0, day - 1))} disabled={day === 0} aria-label="Día anterior">
                ‹
              </button>
              <h2 id="day-label" className="text-center text-sm font-medium first-letter:uppercase">
                {formatDay(f.days[day], { weekday: "long", day: "numeric", month: "long", year: "numeric" })}
              </h2>
              <button className="btn" onClick={() => setDay(Math.min(f.days.length - 1, day + 1))} disabled={day === f.days.length - 1} aria-label="Día siguiente">
                ›
              </button>
            </div>
            <input type="range" min={0} max={f.days.length - 1} value={day} onChange={(e) => setDay(Number(e.target.value))} className="w-full" aria-labelledby="day-label" />
          </section>

          <section className="space-y-2">
            <h2 className="text-sm font-medium">Qué ver en el mapa</h2>
            <div className="flex flex-wrap gap-1.5">
              {LAYERS.map((l) => (
                <button key={l.id} className="chip" aria-pressed={layer === l.id} onClick={() => setLayer(l.id)}>
                  {l.label}
                </button>
              ))}
            </div>
            {layer === "suitability" && (
              <div className="flex flex-wrap gap-1.5" aria-label="Cultivo">
                {CROPS.map((c) => (
                  <button key={c.id} className="chip" aria-pressed={cropId === c.id} onClick={() => setCropId(c.id)}>
                    {c.name}
                  </button>
                ))}
              </div>
            )}
            <Legend layer={layer} />
          </section>

          <CellDetail f={f} day={day} cell={selected} isParcel={parcel === selected} onToggleParcel={toggleParcel} />
        </aside>
      </div>
    </div>
  );
}

function Legend({ layer }: { layer: Layer }) {
  if (layer === "suitability")
    return (
      <div className="space-y-1 text-xs">
        <ul className="flex flex-wrap gap-3">
          {Object.values(STATUS).map((s) => (
            <li key={s.label} className="flex items-center gap-1">
              <span className="swatch" style={{ background: s.color }} aria-hidden /> {s.icon} {s.label}
            </li>
          ))}
        </ul>
        <p className="text-zinc-600 dark:text-zinc-400">Peor día de los próximos {WINDOW_DAYS} días. Borde rojo: alerta urgente.</p>
      </div>
    );
  const scale = LAYERS.find((l) => l.id === layer)!.scale!;
  const stops = Array.from({ length: 7 }, (_, i) => scale.color(scale.min + ((scale.max - scale.min) * i) / 6));
  return (
    <div className="text-xs">
      <div className="h-3 rounded" style={{ background: `linear-gradient(to right, ${stops.join(",")})` }} aria-hidden />
      <div className="flex justify-between text-zinc-600 dark:text-zinc-400">
        <span>
          {scale.min} {scale.unit}
        </span>
        {scale === temperatureScale && <span>0 °C (helada)</span>}
        <span>
          {scale.max} {scale.unit}
        </span>
      </div>
    </div>
  );
}

function AlertList(props: { alerts: Alert[]; f: Forecast; permission: Permission; onEnable: () => void; onShow: (cell: number) => void }) {
  const { alerts, f, permission } = props;
  return (
    <section aria-labelledby="alerts-title" className="space-y-2">
      <h2 id="alerts-title" className="text-sm font-medium">
        Alertas urgentes (hoy y mañana)
      </h2>
      {alerts.length === 0 ? (
        <p className="rounded-md bg-zinc-100 p-3 text-sm dark:bg-zinc-900">✓ Sin alertas urgentes.</p>
      ) : (
        <ul className="space-y-2" role="alert">
          {alerts.map((a) => {
            const { title, body } = alertText(a, f);
            return (
              <li key={a.key} className="rounded-md border-l-4 border-[#dc3c3d] bg-red-50 p-3 text-sm dark:bg-red-950/40">
                <p className="font-semibold">{title}</p>
                <p className="first-letter:uppercase">{body}</p>
                <button className="mt-1 text-xs underline" onClick={() => props.onShow(a.cells[0])}>
                  Ver en el mapa
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {permission === "default" && (
        <button className="btn w-full" onClick={props.onEnable}>
          🔔 Activar notificaciones de emergencia
        </button>
      )}
      {permission === "granted" && <p className="text-xs text-zinc-600 dark:text-zinc-400">🔔 Notificaciones activadas en este dispositivo.</p>}
      {permission === "denied" && <p className="text-xs text-zinc-600 dark:text-zinc-400">Notificaciones bloqueadas: actívalas en la configuración del navegador.</p>}
      {permission === "unsupported" && (
        <p className="text-xs text-zinc-600 dark:text-zinc-400">Este navegador no admite notificaciones. En iPhone, agrega la página a la pantalla de inicio.</p>
      )}
    </section>
  );
}

function CellDetail(props: { f: Forecast; day: number; cell: number; isParcel: boolean; onToggleParcel: () => void }) {
  const { f, day, cell } = props;
  const [lat, lon] = cellCenter(cell);
  const days = f.days.slice(day, day + WINDOW_DAYS).map((d, i) => ({ date: d, v: dayValues(f, day + i, cell) }));
  return (
    <section aria-labelledby="cell-title" className="space-y-3">
      <div className="flex items-start justify-between gap-2">
        <h2 id="cell-title" className="text-sm font-medium">
          Zona seleccionada
          <span className="block text-xs font-normal text-zinc-600 dark:text-zinc-400">
            {lat.toFixed(3)}, {lon.toFixed(3)} · celda de 3 km
          </span>
        </h2>
        <button className="btn text-xs" onClick={props.onToggleParcel}>
          {props.isParcel ? "★ Mi parcela (quitar)" : "☆ Guardar como mi parcela"}
        </button>
      </div>

      <div>
        <h3 className="mb-1 text-xs font-medium">¿Se puede cultivar? (próximos {days.length} días)</h3>
        <ul className="space-y-1.5 text-sm">
          {CROPS.map((c) => {
            const a = assessWindow(c, f, cell, day, WINDOW_DAYS);
            const s = STATUS[a.level];
            return (
              <li key={c.id}>
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <span className="swatch" style={{ background: s.color }} aria-hidden />
                  {c.name}: {s.icon} {s.label}
                </span>
                {a.reasons.length > 0 && <span className="block pl-5 text-xs text-zinc-600 dark:text-zinc-400">{[...new Set(a.reasons)][0]}</span>}
              </li>
            );
          })}
        </ul>
      </div>

      <table className="w-full text-right text-xs tabular-nums">
        <caption className="mb-1 text-left text-xs font-medium">Pronóstico diario</caption>
        <thead className="text-zinc-600 dark:text-zinc-400">
          <tr>
            <th className="text-left font-normal">Día</th>
            <th className="font-normal">Mín °C</th>
            <th className="font-normal">Máx °C</th>
            <th className="font-normal">Hum. %</th>
            <th className="font-normal">Viento km/h</th>
          </tr>
        </thead>
        <tbody>
          {days.map(({ date, v }) => (
            <tr key={date} className="border-t border-black/5 dark:border-white/10">
              <td className="py-1 text-left">{formatDay(date)}</td>
              <td className={v.tmin <= 0 ? "font-semibold text-[#1757ac] dark:text-[#6aabf1]" : ""}>{v.tmin}</td>
              <td>{v.tmax}</td>
              <td>{v.rh}</td>
              <td>{v.wind}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-zinc-600 dark:text-zinc-400">
        Solo considera temperatura, humedad y viento: no incluye lluvia, riego ni suelo. Umbrales referenciales por cultivo.
      </p>
    </section>
  );
}

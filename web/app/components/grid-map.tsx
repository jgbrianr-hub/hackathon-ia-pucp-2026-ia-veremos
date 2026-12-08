"use client";

import "leaflet/dist/leaflet.css";
import type { Map as LeafletMap, Rectangle } from "leaflet";
import { useEffect, useRef } from "react";
import { CELLS, GRID, cellBounds } from "@/lib/grid";

export const TOWNS: { name: string; lat: number; lon: number }[] = [
  { name: "Huaraz", lat: -9.5278, lon: -77.5278 },
  { name: "Carhuaz", lat: -9.2817, lon: -77.6456 },
  { name: "Yungay", lat: -9.1389, lon: -77.7442 },
  { name: "Caraz", lat: -9.0486, lon: -77.8097 },
  { name: "Recuay", lat: -9.7219, lon: -77.4558 },
  { name: "Chavín", lat: -9.5869, lon: -77.1775 },
];

type Style = { colors: string[]; alertCells: Set<number>; selected: number | null; parcel: number | null };

function paint(rects: Rectangle[], { colors, alertCells, selected, parcel }: Style) {
  rects.forEach((r, i) => {
    const marked = i === selected || i === parcel || alertCells.has(i);
    r.setStyle({
      fillColor: colors[i],
      weight: marked ? 2 : 0,
      color: i === selected ? "#191919" : i === parcel ? "#6a4ce2" : "#dc3c3d",
    });
    if (marked) r.bringToFront();
  });
}

type Props = {
  colors: string[]; // fill colour per cell
  alertCells: Set<number>;
  selected: number | null;
  parcel: number | null;
  tooltip: (cell: number) => string;
  onSelect: (cell: number) => void;
};

export default function GridMap({ colors, alertCells, selected, parcel, tooltip, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const rects = useRef<Rectangle[]>([]);
  // Leaflet handlers are bound once; refs keep them reading the latest props.
  const latest = useRef({ tooltip, onSelect, style: { colors, alertCells, selected, parcel } });
  useEffect(() => {
    latest.current = { tooltip, onSelect, style: { colors, alertCells, selected, parcel } };
  });

  useEffect(() => {
    let cancelled = false;
    // Leaflet touches `window` on import, so load it only in the browser.
    import("leaflet").then((L) => {
      if (cancelled || !container.current) return;
      const m = L.map(container.current, { preferCanvas: true, zoomSnap: 0.5 });
      m.fitBounds([
        [GRID.latMin, GRID.lonMin],
        [GRID.latMax, GRID.lonMax],
      ]);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 15,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(m);
      rects.current = Array.from({ length: CELLS }, (_, i) =>
        L.rectangle(cellBounds(i), { weight: 0, fillOpacity: 0.55 })
          .bindTooltip(() => latest.current.tooltip(i), { sticky: true })
          .on("click", () => latest.current.onSelect(i))
          .addTo(m),
      );
      for (const t of TOWNS)
        L.circleMarker([t.lat, t.lon], { radius: 4, color: "#191919", weight: 1, fillColor: "#fff", fillOpacity: 1, interactive: false })
          .bindTooltip(t.name, { permanent: true, direction: "right", className: "town-label" })
          .addTo(m);
      map.current = m;
      paint(rects.current, latest.current.style);
    });
    return () => {
      cancelled = true;
      map.current?.remove();
      map.current = null;
      rects.current = [];
    };
  }, []);

  useEffect(() => paint(rects.current, { colors, alertCells, selected, parcel }), [colors, alertCells, selected, parcel]);

  return <div ref={container} className="h-full w-full" role="application" aria-label="Mapa de la grilla del pronóstico. Toca una celda para ver su detalle." />;
}

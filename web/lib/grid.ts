// Model grid (WRF 3 km, Cordillera Blanca). Bounds from static_bundle.npz; row 0 = south, col 0 = west.
export const GRID = {
  rows: 70,
  cols: 35,
  latMin: -10.264,
  latMax: -8.403,
  lonMin: -78.033,
  lonMax: -77.104,
} as const;

export const CELLS = GRID.rows * GRID.cols;

const latStep = (GRID.latMax - GRID.latMin) / (GRID.rows - 1);
const lonStep = (GRID.lonMax - GRID.lonMin) / (GRID.cols - 1);

export const cellIndex = (row: number, col: number) => row * GRID.cols + col;

export function cellCenter(index: number): [number, number] {
  const row = Math.floor(index / GRID.cols);
  const col = index % GRID.cols;
  return [GRID.latMin + row * latStep, GRID.lonMin + col * lonStep];
}

/** Leaflet-style bounds [[south, west], [north, east]] of a cell. */
export function cellBounds(index: number): [[number, number], [number, number]] {
  const [lat, lon] = cellCenter(index);
  return [
    [lat - latStep / 2, lon - lonStep / 2],
    [lat + latStep / 2, lon + lonStep / 2],
  ];
}

/** Cell containing a point, or null when the point is outside the grid. */
export function nearestCell(lat: number, lon: number): number | null {
  const row = Math.round((lat - GRID.latMin) / latStep);
  const col = Math.round((lon - GRID.lonMin) / lonStep);
  if (row < 0 || row >= GRID.rows || col < 0 || col >= GRID.cols) return null;
  return cellIndex(row, col);
}

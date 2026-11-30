// Cifras del área pública listas para mostrar (RF-05-01, T-17). Lógica pura sobre la respuesta
// de `GET /api/public/stats`; la página solo pinta.
import { AGE_RANGES, COMUNAS, STICKERS, labelOf } from './catalogs';

const percentFormatter = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 1 });

/** Porcentaje de `count` sobre `total` con un decimal: `1651, 6043` → `27,3 %`. `0 %` sin total. */
export function formatPercent(count, total) {
  const value = total ? Math.round((count / total) * 1000) / 10 : 0;
  return `${percentFormatter.format(value)} %`;
}

/** Colores en orden de gravedad (rojo → amarillo → verde, como el mockup) con su conteo. */
export function stickerCounts(stats) {
  return STICKERS.map((sticker) => ({ ...sticker, count: stats.by_sticker[sticker.value] ?? 0 }));
}

/**
 * Filas de la tabla por comuna (RF-05-01 CA-2) con su etiqueta ("Comuna 3", "Rural"), de la
 * comuna con más edificaciones inspeccionadas a la que menos, como el mockup. Empates: por
 * número de comuna.
 */
export function comunaRows(stats) {
  return stats.by_comuna
    .map((row) => ({ ...row, label: labelOf(COMUNAS, row.comuna) || `Comuna ${row.comuna}` }))
    .sort((a, b) => b.total - a.total || a.comuna - b.comuna);
}

/**
 * Barras de personas por rango etario (RF-05-01 CA-3), en el orden de RF-03-03. `width` es el
 * porcentaje respecto del rango más grande (el mayor ocupa toda la pista).
 */
export function ageRangeBars(stats) {
  const counts = AGE_RANGES.map((range) => stats.people_by_age_range[range.value] ?? 0);
  const max = Math.max(...counts, 1);
  return AGE_RANGES.map((range, i) => ({
    value: range.value,
    label: range.label,
    count: counts[i],
    width: (counts[i] / max) * 100,
  }));
}

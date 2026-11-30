// Filtros de la consulta ⇄ query string de la URL (RF-04-01, TESTING §3.1). La URL es la fuente
// de verdad de la consulta: se puede compartir y recargar (T-15). Las claves son las mismas de
// `GET /api/buildings` (API §3.2).
import { buildQuery } from './api/client';

// RF-04-02 CA-2: resultados de 20 en 20
export const PAGE_SIZE = 20;

/** Filtros sin valor: todo vacío = "Todos" / "Indiferente" (RF-04-01 CA-3). */
export const EMPTY_FILTERS = Object.freeze({
  cadastral_code: '',
  comuna: '',
  neighborhood: '',
  sector: '',
  sticker: [],
  inspected_from: '',
  inspected_to: '',
  is_insured: '',
  has_mortgage: '',
  has_leasing: '',
  tenure: '',
  age_range: '',
  special_condition: '',
  population_type: '',
});

const FILTER_KEYS = Object.keys(EMPTY_FILTERS);
const LIST_KEYS = new Set(['sticker']);

// Un texto solo con espacios cuenta como vacío
const isEmpty = (value) => (Array.isArray(value) ? value.length === 0 : !value?.trim());
const clean = (value) => (typeof value === 'string' ? value.trim() : value);

/**
 * Lee `{ filters, page }` del query string (`?comuna=3&sticker=red&page=2` o un
 * `URLSearchParams`). Ignora las claves desconocidas: la API las rechazaría con 422. Una página
 * ausente o inválida es la 1.
 */
export function parseSearch(search) {
  const params = search instanceof URLSearchParams ? search : new URLSearchParams(search);
  const filters = { ...EMPTY_FILTERS };
  FILTER_KEYS.forEach((key) => {
    if (LIST_KEYS.has(key)) {
      filters[key] = [...new Set(params.getAll(key).filter(Boolean))];
    } else {
      // Sin recortar: la URL refleja lo que se está escribiendo ("San " antes de "San Antonio")
      filters[key] = params.get(key) ?? '';
    }
  });
  const page = Number(params.get('page'));
  return { filters, page: Number.isInteger(page) && page >= 1 ? page : 1 };
}

/** Query string para la URL: omite los filtros vacíos y la página 1. `''` si no hay nada. */
export function toSearch(filters, page = 1) {
  return buildQuery({ ...activeFilters(filters), page: page > 1 ? page : undefined });
}

/** Solo los filtros con valor, en el orden de `EMPTY_FILTERS`. */
export function activeFilters(filters) {
  return Object.fromEntries(
    FILTER_KEYS.filter((key) => !isEmpty(filters[key])).map((key) => [key, filters[key]]),
  );
}

/** `true` si hay algún filtro aplicado (para "Limpiar filtros" y el mensaje sin resultados). */
export function hasActiveFilters(filters) {
  return Object.keys(activeFilters(filters)).length > 0;
}

/** Parámetros de `GET /api/buildings` (API §3.2) para una página, con los textos recortados. */
export function toApiQuery(filters, page = 1) {
  const active = Object.entries(activeFilters(filters)).map(([key, value]) => [key, clean(value)]);
  return { ...Object.fromEntries(active), page, page_size: PAGE_SIZE };
}

/** El rango de fechas no puede ir al revés (la API responde 422). `''` si está bien. */
export function validateFilters(filters) {
  const { inspected_from: from, inspected_to: to } = filters;
  if (from && to && from > to) return 'La fecha "desde" no puede ser posterior a la fecha "hasta".';
  return '';
}

/** Número de páginas para `total` resultados (al menos 1). */
export function totalPages(total) {
  return Math.max(1, Math.ceil(total / PAGE_SIZE));
}

/**
 * Paginación compacta del mockup: primera, última y vecinas de la actual, con `null` donde hay
 * un salto (se pinta "…"). `pageNumbers(5, 10)` → `[1, null, 4, 5, 6, null, 10]`.
 */
export function pageNumbers(current, pages) {
  const numbers = [...new Set([1, current - 1, current, current + 1, pages])]
    .filter((n) => n >= 1 && n <= pages)
    .sort((a, b) => a - b);
  return numbers.flatMap((n, i) => (i > 0 && n - numbers[i - 1] > 1 ? [null, n] : [n]));
}

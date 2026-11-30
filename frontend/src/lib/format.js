// Formato de fechas y números para la interfaz. Siempre en hora de Colombia
// (API §1: el backend envía UTC). Ningún componente formatea fechas por su cuenta.

const TIME_ZONE = 'America/Bogota';
const LOCALE = 'es-CO';

const dateFormatter = new Intl.DateTimeFormat(LOCALE, {
  timeZone: TIME_ZONE,
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
});

const dateTimeFormatter = new Intl.DateTimeFormat(LOCALE, {
  timeZone: TIME_ZONE,
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
});

const numberFormatter = new Intl.NumberFormat(LOCALE);

/** `2026-11-28T15:04:00Z` → `28/11/2026`. Vacío si no hay valor. */
export function formatDate(isoString) {
  return isoString ? dateFormatter.format(new Date(isoString)) : '';
}

/** `2026-11-28T15:04:00Z` → `28/11/2026, 10:04`. Vacío si no hay valor. */
export function formatDateTime(isoString) {
  return isoString ? dateTimeFormatter.format(new Date(isoString)) : '';
}

/** `6043` → `6.043`. */
export function formatNumber(value) {
  return numberFormatter.format(value);
}

// Colombia no tiene horario de verano: UTC−5 todo el año (igual que el backend)
const COLOMBIA_OFFSET = '-05:00';
const COLOMBIA_OFFSET_MS = -5 * 60 * 60 * 1000;
const DATE_TIME_INPUT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;

/**
 * Valor para un `<input type="datetime-local">` en hora de Colombia, al minuto:
 * `2026-11-24T14:30:45Z` → `2026-11-24T09:30`. Por defecto, ahora.
 */
export function toDateTimeInput(date = new Date()) {
  return new Date(date.getTime() + COLOMBIA_OFFSET_MS).toISOString().slice(0, 16);
}

/**
 * Interpreta el valor de un `datetime-local` como hora de Colombia, sin importar la zona del
 * dispositivo: `2026-11-24T09:30` → `2026-11-24T09:30:00-05:00`. Vacío si no es válido.
 */
export function fromDateTimeInput(value) {
  if (!DATE_TIME_INPUT.test(value ?? '')) return '';
  const iso = `${value}:00${COLOMBIA_OFFSET}`;
  return Number.isNaN(new Date(iso).getTime()) ? '' : iso;
}

/**
 * Nombre del archivo del PDF de una edificación (RF-04-04): `edificacion-<código>-<AAAAMMDD>.pdf`,
 * con la fecha de hoy en Colombia. Del código solo quedan letras, dígitos y guiones, para que el
 * nombre sea válido en cualquier sistema de archivos.
 */
export function buildingPdfFileName(cadastralCode, now = new Date()) {
  const date = toDateTimeInput(now).slice(0, 10).replaceAll('-', '');
  const code = cadastralCode.replace(/[^A-Za-z0-9-]/g, '');
  return `edificacion-${code}-${date}.pdf`;
}

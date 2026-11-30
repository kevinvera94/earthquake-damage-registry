// Validaciones de formularios, una función pura por regla y con pruebas en Vitest
// (CODING-STANDARDS §2.3, TESTING §3.1). Las agrega cada módulo: T-10 (edificación), T-11
// (inspección), T-12 (persona), T-13b (usuario).
import { fromDateTimeInput } from './format';

// ---------------------------------------------------------------------------
// Edificación (T-10, MOD-02). Implementación de referencia: cada módulo agrega su bloque así
// ---------------------------------------------------------------------------

// RF-02-02 CA-4: entero ≥ 1. La cota superior es la de la columna `smallint` del backend
export const MIN_FLOORS = 1;
export const MAX_FLOORS = 32767;

/** RF-02-01: el código catastral es obligatorio para buscar o crear. */
export function validateCadastralCode(code) {
  return code?.trim() ? '' : 'Escriba el código catastral.';
}

/** RF-02-02 CA-4: número de pisos entero entre 1 y `MAX_FLOORS`. Acepta número o texto. */
export function isValidFloors(floors) {
  if (floors === '' || floors === null || floors === undefined) return false;
  const n = Number(floors);
  return Number.isInteger(n) && n >= MIN_FLOORS && n <= MAX_FLOORS;
}

/**
 * Valida el formulario de edificación (RF-02-02 CA-1). Devuelve `{ campo: mensaje }`; vacío si
 * todo está bien. Al editar (`includeCode: false`) el código catastral no se valida: no cambia.
 */
export function validateBuilding(values, { includeCode = true } = {}) {
  const errors = {};
  if (includeCode) {
    const codeError = validateCadastralCode(values.cadastral_code);
    if (codeError) errors.cadastral_code = codeError;
  }
  if (!values.address?.trim()) errors.address = 'Escriba la dirección.';
  if (!values.neighborhood?.trim()) errors.neighborhood = 'Escriba el barrio.';
  if (values.comuna === '' || values.comuna === null || values.comuna === undefined) {
    errors.comuna = 'Seleccione la comuna.';
  }
  if (!values.sector) errors.sector = 'Seleccione el sector o uso.';
  if (!isValidFloors(values.floors)) {
    errors.floors = 'El número de pisos debe ser un entero mayor o igual a 1.';
  }
  return errors;
}

/**
 * Cuerpo para la API (API §3.3): textos sin espacios sobrantes y números como número. Al
 * editar (`includeCode: false`) no se envía `cadastral_code`, que el backend rechaza.
 */
export function toBuildingPayload(values, { includeCode = true } = {}) {
  const payload = {
    address: values.address.trim(),
    comuna: Number(values.comuna),
    neighborhood: values.neighborhood.trim(),
    sector: values.sector,
    floors: Number(values.floors),
    // RN-08: tres coberturas independientes
    is_insured: Boolean(values.is_insured),
    has_mortgage: Boolean(values.has_mortgage),
    has_leasing: Boolean(values.has_leasing),
  };
  return includeCode ? { cadastral_code: values.cadastral_code.trim(), ...payload } : payload;
}

// ---------------------------------------------------------------------------
// Inspección (T-11, MOD-02)
// ---------------------------------------------------------------------------

// RF-02-04 CA-2: no antes del sismo (10-ago-2026, medianoche en Colombia), como el backend.
// Sirve también de `min` del campo de fecha
export const EARTHQUAKE_DATE_INPUT = '2026-08-10T00:00';
const EARTHQUAKE_AT = new Date(fromDateTimeInput(EARTHQUAKE_DATE_INPUT));

/** RF-02-04 CA-2: fecha-hora válida, ni anterior al sismo ni futura (`now` para probarla). */
export function validateInspectedAt(value, now = new Date()) {
  const iso = fromDateTimeInput(value);
  if (!iso) return 'Indique la fecha y la hora.';
  const inspectedAt = new Date(iso);
  if (inspectedAt < EARTHQUAKE_AT) {
    return 'La fecha no puede ser anterior al sismo (10 de agosto de 2026).';
  }
  if (inspectedAt > now) return 'La fecha no puede ser futura.';
  return '';
}

/** Valida el formulario de inspección. Devuelve `{ campo: mensaje }`; vacío si está bien. */
export function validateInspection(values, now = new Date()) {
  const errors = {};
  const dateError = validateInspectedAt(values.inspected_at, now);
  if (dateError) errors.inspected_at = dateError;
  if (!values.sticker) errors.sticker = 'Elija el sticker que instaló.';
  return errors;
}

/**
 * Cuerpo para la API (API §3.3). La fecha va con la zona de Colombia; observaciones en blanco
 * no se envían. El inspector no va: es el usuario de la sesión (RF-02-04 CA-1).
 */
export function toInspectionPayload(values) {
  const notes = values.notes?.trim();
  return {
    inspected_at: fromDateTimeInput(values.inspected_at),
    sticker: values.sticker,
    notes: notes || null,
  };
}

/**
 * RF-02-05 CA-1 / RN-02: id de la inspección que dio el sticker vigente. Es la de
 * `last_inspection_at`; si varias comparten esa fecha, la última registrada (el backend la toma
 * con `>=`). `null` si la edificación no tiene inspecciones.
 */
export function currentInspectionId(building) {
  if (!building?.last_inspection_at) return null;
  const last = new Date(building.last_inspection_at).getTime();
  const candidates = building.inspections.filter(
    (inspection) => new Date(inspection.inspected_at).getTime() === last,
  );
  if (!candidates.length) return null;
  return candidates.reduce((newest, inspection) =>
    new Date(inspection.created_at) > new Date(newest.created_at) ? inspection : newest,
  ).id;
}

// ---------------------------------------------------------------------------
// Consulta (T-15, MOD-04)
// ---------------------------------------------------------------------------

/**
 * RF-04-01: el rango de fechas de la última inspección no puede ir al revés (la API responde
 * 422). Fechas `AAAA-MM-DD`; `''` si está bien o falta un extremo.
 */
export function validateDateRange(from, to) {
  if (from && to && from > to) return 'La fecha "desde" no puede ser posterior a la fecha "hasta".';
  return '';
}

// ---------------------------------------------------------------------------
// Inicio de sesión (T-06, MOD-01)
// ---------------------------------------------------------------------------

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** RF-01-01: correo con forma válida y contraseña obligatoria. Devuelve `{ campo: mensaje }`. */
export function validateLogin({ email, password }) {
  const errors = {};
  if (!email?.trim()) errors.email = 'Escriba su correo.';
  else if (!EMAIL_PATTERN.test(email.trim())) errors.email = 'Escriba un correo válido.';
  if (!password) errors.password = 'Escriba su contraseña.';
  return errors;
}

// ---------------------------------------------------------------------------
// Usuario (T-13b, MOD-01)
// ---------------------------------------------------------------------------

// Mínimo del mockup para la contraseña inicial. El máximo es de bcrypt y se mide en bytes: una
// letra con tilde o la ñ ocupan 2
export const MIN_PASSWORD_LENGTH = 8;
const MAX_PASSWORD_BYTES = 72;

/** RF-01-04: nombre, correo válido, rol y contraseña inicial. Devuelve `{ campo: mensaje }`. */
export function validateUser({ full_name, email, role, password }) {
  const errors = {};
  if (!full_name?.trim()) errors.full_name = 'Escriba el nombre completo.';
  if (!email?.trim()) errors.email = 'Escriba el correo.';
  else if (!EMAIL_PATTERN.test(email.trim())) errors.email = 'Escriba un correo válido.';
  if (!role) errors.role = 'Elija el rol.';
  if (!password) errors.password = 'Escriba la contraseña inicial.';
  else if (password.length < MIN_PASSWORD_LENGTH) {
    errors.password = `La contraseña inicial debe tener al menos ${MIN_PASSWORD_LENGTH} caracteres.`;
  } else if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES) {
    errors.password = 'La contraseña inicial es demasiado larga. Use una más corta.';
  }
  return errors;
}

/** Cuerpo para la API (API §3.3). El correo va en minúsculas; la contraseña, tal cual. */
export function toUserPayload({ full_name, email, role, password }) {
  return { full_name: full_name.trim(), email: email.trim().toLowerCase(), role, password };
}

// ---------------------------------------------------------------------------
// Persona (T-12, MOD-03). Bloque al final del archivo para no chocar con los de otros módulos
// ---------------------------------------------------------------------------

const NO_DOCUMENT = 'none';

/** Fecha de hoy en Colombia como `AAAA-MM-DD` (la misma "fecha actual" del backend). */
export function todayInBogota(now = new Date()) {
  // `en-CA` formatea como AAAA-MM-DD
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(now);
}

/** Años cumplidos entre dos fechas `AAAA-MM-DD`; `null` si falta alguna o es futura. */
export function ageFromBirthDate(birthDate, today) {
  if (!birthDate || !today || birthDate > today) return null;
  const [by, bm, bd] = birthDate.split('-').map(Number);
  const [ty, tm, td] = today.split('-').map(Number);
  return ty - by - (tm < bm || (tm === bm && td < bd) ? 1 : 0);
}

/** Rango etario de RF-03-03 CA-2 (código de `AGE_RANGES`) para una edad en años. */
export function ageRangeOf(age) {
  if (age === null || age === undefined) return null;
  if (age < 10) return '0-9';
  if (age < 18) return '10-17';
  if (age < 60) return '18-59';
  return '60+';
}

/**
 * RF-03-01 CA-3: "Ninguna" es excluyente. `value === null` representa "Ninguna" y deja la lista
 * vacía; marcar otra condición la agrega (y con ello deja de estar "Ninguna").
 */
export function toggleCondition(conditions, value, checked) {
  if (value === null) return [];
  if (checked) return conditions.includes(value) ? conditions : [...conditions, value];
  return conditions.filter((c) => c !== value);
}

/**
 * Valida el formulario de persona. Devuelve `{ campo: mensaje }`; vacío si todo está bien.
 * - RF-03-01 CA-2: "Sin documento" no exige número; los demás tipos sí
 * - RF-03-01 CA-5: la fecha de nacimiento no puede ser futura
 */
export function validatePerson(values, today = todayInBogota()) {
  const errors = {};
  if (!values.first_names?.trim()) errors.first_names = 'Escriba los nombres.';
  if (!values.last_names?.trim()) errors.last_names = 'Escriba los apellidos.';
  if (values.document_type !== NO_DOCUMENT && !values.document_number?.trim()) {
    errors.document_number = 'Escriba el número de documento.';
  }
  if (!values.birth_date) errors.birth_date = 'Indique la fecha de nacimiento.';
  else if (values.birth_date > today) {
    errors.birth_date = 'La fecha de nacimiento no puede ser futura.';
  }
  return errors;
}

/** Cuerpo para la API: sin espacios sobrantes y sin número si es "Sin documento". */
export function toPersonPayload(values) {
  const noDocument = values.document_type === NO_DOCUMENT;
  return {
    first_names: values.first_names.trim(),
    last_names: values.last_names.trim(),
    document_type: values.document_type,
    document_number: noDocument ? null : values.document_number.trim(),
    tenure: values.tenure,
    birth_date: values.birth_date,
    special_conditions: values.special_conditions,
    population_type: values.population_type,
  };
}

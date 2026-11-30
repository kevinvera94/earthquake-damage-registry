// Validaciones de formularios, una función pura por regla y con pruebas en Vitest
// (CODING-STANDARDS §2.3, TESTING §3.1). Las agrega cada módulo: T-10 (edificación), T-11
// (inspección), T-12 (persona), T-13b (usuario).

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

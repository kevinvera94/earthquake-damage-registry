// Validaciones de formularios, una función pura por regla y con pruebas en Vitest
// (CODING-STANDARDS §2.3, TESTING §3.1). Las agrega cada módulo: T-10 (edificación), T-11
// (inspección), T-12 (persona), T-13b (usuario).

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

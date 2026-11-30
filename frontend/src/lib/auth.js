// Mensajes del inicio de sesión (RF-01-01, AUTH §4). Funciones puras: `AuthProvider` las usa con
// los errores de Supabase Auth y de `/api/me`.

export const INVALID_CREDENTIALS = 'Correo o contraseña incorrectos.';
export const DISABLED_USER = 'Su usuario está desactivado. Contacte al administrador.';
export const NOT_CONFIGURED = 'El inicio de sesión no está configurado en este ambiente.';
export const AUTH_UNAVAILABLE = 'No fue posible iniciar sesión. Intente de nuevo en un momento.';

/**
 * Mensaje para el error de `signInWithPassword`. RF-01-01 CA-2: con credenciales inválidas no se
 * dice si falló el correo o la contraseña. Un usuario desactivado está baneado en Supabase
 * (AUTH §3, RF-01-01 CA-3); una caída de red no es culpa de las credenciales.
 */
export function signInErrorMessage(error) {
  if (error?.code === 'user_banned') return DISABLED_USER;
  const status = error?.status;
  if (error?.name === 'AuthRetryableFetchError' || status === 0 || status >= 500) {
    return AUTH_UNAVAILABLE;
  }
  return INVALID_CREDENTIALS;
}

/** Mensaje para el error de `/api/me` al entrar: 403 = desactivado (AUTH §4). */
export function profileErrorMessage(error) {
  if (error?.status === 403) return DISABLED_USER;
  if (error?.status === 401) return INVALID_CREDENTIALS;
  return error?.detail ?? AUTH_UNAVAILABLE;
}

/** Ruta a la que vuelve el usuario tras entrar: la privada que pidió, o `/app` por defecto. */
export function redirectAfterLogin(from) {
  return typeof from === 'string' && from.startsWith('/app') ? from : '/app';
}

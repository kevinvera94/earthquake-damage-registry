// API de usuarios y perfil propio (MOD-01). T-06 agrega `getMe`; T-13b completa la gestión.
import { api } from './client';

/** RF-01-01: perfil de la sesión `{ id, full_name, email, role }`. 403 = usuario desactivado. */
export function getMe() {
  return api.get('/api/me');
}

// API de usuarios y perfil propio (MOD-01, API §2). T-06 agrega `getMe`; T-13b la gestión, que
// es solo para el administrador (el backend responde 403 a los demás).
import { api } from './client';

/** RF-01-01: perfil de la sesión `{ id, full_name, email, role }`. 403 = usuario desactivado. */
export function getMe() {
  return api.get('/api/me');
}

/** RF-01-05 CA-1: todos los usuarios `{ id, full_name, email, role, is_active, created_at }`. */
export function listUsers() {
  return api.get('/api/users');
}

/** RF-01-04: crea el usuario. 409 si el correo ya existe (CA-1). */
export function createUser(user) {
  return api.post('/api/users', user);
}

/** RF-01-05 CA-2: desactiva o reactiva. 400 si el administrador intenta desactivarse. */
export function setUserActive(userId, isActive) {
  return api.patch(`/api/users/${userId}`, { is_active: isActive });
}

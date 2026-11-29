// Salud del backend (INFRA §6). Render se duerme en la capa gratuita; esta llamada lo despierta.
import { api } from './client';

/** `{ status: "ok" }` cuando el backend y la base de datos responden. */
export function getHealth() {
  return api.get('/api/health');
}

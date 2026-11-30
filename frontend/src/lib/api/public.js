// API del área pública (MOD-05, API §3.1). No requiere sesión (RN-09).
import { api } from './client';

/**
 * RF-05-01: cifras agregadas. Responde `{ total_inspected, by_sticker, by_comuna,
 * people_by_age_range, last_updated_at }`, solo conteos y una fecha.
 */
export function getPublicStats() {
  return api.get('/api/public/stats');
}

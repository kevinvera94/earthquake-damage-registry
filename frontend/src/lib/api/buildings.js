// API de edificaciones (MOD-02, MOD-04, API §2). Implementación de referencia: los demás
// recursos copian esta forma (una función por endpoint, sin lógica de interfaz).
import { api } from './client';

/**
 * RF-04-01 y RF-04-02: consulta con filtros (API §3.2). `query` viene de `toApiQuery` en
 * `lib/filters.js`. Responde `{ items, total, page, page_size }`.
 */
export function searchBuildings(query) {
  return api.get('/api/buildings', query);
}

/** RF-02-01: busca por código catastral exacto. Si no existe lanza `ApiError` con status 404. */
export function lookupBuilding(cadastralCode) {
  return api.get('/api/buildings/lookup', { cadastral_code: cadastralCode });
}

/** RF-02-02: crea la edificación. 409 si el código catastral ya existe (RN-01). */
export function createBuilding(building) {
  return api.post('/api/buildings', building);
}

/** RF-04-03: ficha de la edificación con su historial de inspecciones. */
export function getBuilding(buildingId) {
  return api.get(`/api/buildings/${buildingId}`);
}

/** RF-02-03: edita la edificación. No acepta `cadastral_code` ni el sticker (422). */
export function updateBuilding(buildingId, changes) {
  return api.patch(`/api/buildings/${buildingId}`, changes);
}

/** RF-04-04: descarga el PDF con el token de la sesión. */
export function getBuildingPdf(buildingId) {
  return api.getBlob(`/api/buildings/${buildingId}/pdf`);
}

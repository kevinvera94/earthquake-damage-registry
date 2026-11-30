// API de inspecciones (RF-02-04). Misma forma que `buildings.js`: una función por endpoint.
import { api } from './client';

/**
 * RF-02-04: registra una inspección de la edificación. El inspector es el usuario de la sesión;
 * 422 si la fecha es futura o anterior al sismo. El historial y el sticker vigente se leen con
 * `getBuilding` (`lib/api/buildings.js`).
 */
export function createInspection(buildingId, inspection) {
  return api.post(`/api/buildings/${buildingId}/inspections`, inspection);
}

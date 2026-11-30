// Pruebas de las validaciones de inspección (T-11, TESTING §3.1)
import { describe, expect, it } from 'vitest';
import {
  EARTHQUAKE_DATE_INPUT,
  currentInspectionId,
  toInspectionPayload,
  validateInspectedAt,
  validateInspection,
} from './validation';

// 24-nov-2026 09:30 en Colombia
const NOW = new Date('2026-11-24T14:30:00Z');
const valid = { inspected_at: '2026-11-24T09:00', sticker: 'yellow', notes: 'Grietas en fachada' };

describe('validateInspectedAt', () => {
  it('acepta una fecha entre el sismo y ahora', () => {
    expect(validateInspectedAt('2026-09-01T10:00', NOW)).toBe('');
  });

  it('acepta el inicio del 10 de agosto de 2026 (límite incluido)', () => {
    expect(validateInspectedAt(EARTHQUAKE_DATE_INPUT, NOW)).toBe('');
  });

  it('acepta el minuto actual (el valor por defecto del formulario)', () => {
    expect(validateInspectedAt('2026-11-24T09:30', NOW)).toBe('');
  });

  it('rechaza una fecha anterior al sismo (RF-02-04 CA-2)', () => {
    expect(validateInspectedAt('2026-08-09T23:59', NOW)).toMatch(/anterior al sismo/);
  });

  it('rechaza una fecha futura (RF-02-04 CA-2)', () => {
    expect(validateInspectedAt('2026-11-24T09:31', NOW)).toMatch(/futura/);
  });

  it.each(['', null, 'ayer'])('pide la fecha si falta o no es válida: %s', (value) => {
    expect(validateInspectedAt(value, NOW)).toBe('Indique la fecha y la hora.');
  });
});

describe('validateInspection', () => {
  it('no devuelve errores con datos válidos', () => {
    expect(validateInspection(valid, NOW)).toEqual({});
  });

  it('exige el sticker', () => {
    expect(validateInspection({ ...valid, sticker: '' }, NOW)).toEqual({
      sticker: 'Elija el sticker que instaló.',
    });
  });

  it('reporta todos los campos con error a la vez', () => {
    expect(Object.keys(validateInspection({ inspected_at: '', sticker: '' }, NOW))).toEqual([
      'inspected_at',
      'sticker',
    ]);
  });

  it('las observaciones son opcionales', () => {
    expect(validateInspection({ ...valid, notes: '' }, NOW)).toEqual({});
  });
});

describe('toInspectionPayload', () => {
  it('arma el cuerpo de la API con la fecha en hora de Colombia', () => {
    expect(toInspectionPayload(valid)).toEqual({
      inspected_at: '2026-11-24T09:00:00-05:00',
      sticker: 'yellow',
      notes: 'Grietas en fachada',
    });
  });

  it('recorta las observaciones y envía null si quedan vacías', () => {
    expect(toInspectionPayload({ ...valid, notes: '  Grietas  ' }).notes).toBe('Grietas');
    expect(toInspectionPayload({ ...valid, notes: '   ' }).notes).toBeNull();
    expect(toInspectionPayload({ ...valid, notes: undefined }).notes).toBeNull();
  });

  it('no envía el inspector (RF-02-04 CA-1)', () => {
    expect(toInspectionPayload({ ...valid, inspector_id: 'x' })).not.toHaveProperty('inspector_id');
  });
});

describe('currentInspectionId', () => {
  const inspection = (id, inspectedAt, createdAt = '2026-11-24T15:00:00Z') => ({
    id,
    inspected_at: inspectedAt,
    created_at: createdAt,
  });

  it('es la inspección de la fecha más reciente (RN-02)', () => {
    const building = {
      last_inspection_at: '2026-11-01T10:00:00Z',
      inspections: [
        inspection('b', '2026-11-01T10:00:00Z'),
        inspection('a', '2026-09-01T10:00:00Z'),
      ],
    };
    expect(currentInspectionId(building)).toBe('b');
  });

  it('compara instantes aunque lleguen con distinta zona horaria', () => {
    const building = {
      last_inspection_at: '2026-11-01T10:00:00Z',
      inspections: [inspection('b', '2026-11-01T05:00:00-05:00')],
    };
    expect(currentInspectionId(building)).toBe('b');
  });

  it('con la misma fecha gana la última registrada, aunque venga después en la lista', () => {
    const building = {
      last_inspection_at: '2026-11-24T14:30:00Z',
      inspections: [
        inspection('first', '2026-11-24T14:30:00Z', '2026-11-24T14:31:00Z'),
        inspection('fix', '2026-11-24T14:30:00Z', '2026-11-24T14:33:00Z'),
      ],
    };
    expect(currentInspectionId(building)).toBe('fix');
  });

  it('es null sin inspecciones (RF-02-05 CA-2)', () => {
    expect(currentInspectionId({ last_inspection_at: null, inspections: [] })).toBeNull();
  });
});

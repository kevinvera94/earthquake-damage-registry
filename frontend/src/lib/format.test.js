// TESTING §3.1: fechas en America/Bogota (el backend envía UTC).
import { describe, expect, it } from 'vitest';
import {
  buildingPdfFileName,
  formatDate,
  formatDateTime,
  formatNumber,
  fromDateTimeInput,
  toDateTimeInput,
} from './format';

describe('formatDate', () => {
  it('convierte de UTC a la fecha de Colombia', () => {
    // 03:00 UTC del 11-ago son las 22:00 del 10-ago en Bogotá
    expect(formatDate('2026-08-11T03:00:00Z')).toBe('10/08/2026');
  });

  it('devuelve vacío sin valor', () => {
    expect(formatDate(null)).toBe('');
  });
});

describe('formatDateTime', () => {
  it('muestra la hora de Colombia en 24 h', () => {
    expect(formatDateTime('2026-11-28T15:04:00Z')).toMatch(/28\/11\/2026.*10:04/);
  });
});

describe('formatNumber', () => {
  it('usa punto de miles', () => {
    expect(formatNumber(6043)).toBe('6.043');
  });
});

describe('toDateTimeInput', () => {
  it('da la hora de Colombia al minuto para un datetime-local', () => {
    expect(toDateTimeInput(new Date('2026-11-24T14:30:45Z'))).toBe('2026-11-24T09:30');
  });

  it('cambia de día cuando en Colombia todavía es el día anterior', () => {
    expect(toDateTimeInput(new Date('2026-08-11T03:00:00Z'))).toBe('2026-08-10T22:00');
  });

  it('por defecto usa la hora actual', () => {
    expect(toDateTimeInput()).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
  });
});

describe('fromDateTimeInput', () => {
  it('interpreta el valor como hora de Colombia', () => {
    expect(fromDateTimeInput('2026-11-24T09:30')).toBe('2026-11-24T09:30:00-05:00');
  });

  it('ida y vuelta conserva el instante al minuto', () => {
    const value = toDateTimeInput(new Date('2026-09-01T15:07:00Z'));
    expect(new Date(fromDateTimeInput(value)).toISOString()).toBe('2026-09-01T15:07:00.000Z');
  });

  it.each(['', null, undefined, '2026-11-24', '24/11/2026 09:30', '2026-13-40T99:99'])(
    'devuelve vacío si el valor no es válido: %s',
    (value) => {
      expect(fromDateTimeInput(value)).toBe('');
    },
  );
});

describe('buildingPdfFileName', () => {
  it('código y fecha de hoy en Colombia (RF-04-04)', () => {
    const now = new Date('2026-11-24T15:00:00Z');
    expect(buildingPdfFileName('7600101020041', now)).toBe(
      'edificacion-7600101020041-20261124.pdf',
    );
  });

  it('a las 23:30 de Colombia ya es otro día en UTC, pero el nombre usa el día local', () => {
    const now = new Date('2026-11-25T04:30:00Z');
    expect(buildingPdfFileName('760010102', now)).toBe('edificacion-760010102-20261124.pdf');
  });

  it('quita del código los caracteres que no sirven en un nombre de archivo', () => {
    const now = new Date('2026-11-24T15:00:00Z');
    expect(buildingPdfFileName('76001/01 02*04', now)).toBe('edificacion-76001010204-20261124.pdf');
  });
});

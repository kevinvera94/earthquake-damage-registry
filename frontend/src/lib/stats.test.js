// Cifras del área pública listas para mostrar (RF-05-01, T-17).
import { describe, expect, it } from 'vitest';
import { ageRangeBars, comunaRows, formatPercent, stickerCounts } from './stats';

const stats = {
  total_inspected: 15,
  by_sticker: { green: 6, yellow: 7, red: 2 },
  by_comuna: [
    { comuna: 0, green: 0, yellow: 4, red: 0, total: 4 },
    { comuna: 1, green: 5, yellow: 3, red: 0, total: 8 },
    { comuna: 3, green: 1, yellow: 0, red: 2, total: 3 },
    { comuna: 2, green: 4, yellow: 0, red: 0, total: 4 },
  ],
  people_by_age_range: { '0-9': 5, '10-17': 0, '18-59': 20, '60+': 10 },
  last_updated_at: '2026-11-28T15:04:00Z',
};

describe('formatPercent', () => {
  it.each([
    [1651, 6043, '27,3 %'],
    [1, 3, '33,3 %'],
    [5, 5, '100 %'],
    [0, 10, '0 %'],
    [0, 0, '0 %'],
  ])('%i de %i → %s', (count, total, expected) => {
    expect(formatPercent(count, total)).toBe(expected);
  });
});

describe('stickerCounts', () => {
  it('rojo → amarillo → verde con su conteo (RF-05-01 CA-1)', () => {
    expect(stickerCounts(stats).map(({ value, count }) => [value, count])).toEqual([
      ['red', 2],
      ['yellow', 7],
      ['green', 6],
    ]);
  });
});

describe('comunaRows', () => {
  it('de mayor a menor total; los empates por número de comuna; Rural con su nombre', () => {
    expect(comunaRows(stats).map(({ label, total }) => [label, total])).toEqual([
      ['Comuna 1', 8],
      ['Rural', 4],
      ['Comuna 2', 4],
      ['Comuna 3', 3],
    ]);
  });

  it('no cambia la respuesta de la API', () => {
    comunaRows(stats);
    expect(stats.by_comuna[0].comuna).toBe(0);
  });

  it('sin comunas inspeccionadas, sin filas', () => {
    expect(comunaRows({ ...stats, by_comuna: [] })).toEqual([]);
  });
});

describe('ageRangeBars', () => {
  it('los cuatro rangos en orden; el mayor ocupa toda la pista (RF-05-01 CA-3)', () => {
    expect(ageRangeBars(stats)).toEqual([
      { value: '0-9', label: 'Niños menores de 10', count: 5, width: 25 },
      { value: '10-17', label: 'Niños y adolescentes', count: 0, width: 0 },
      { value: '18-59', label: 'Adultos', count: 20, width: 100 },
      { value: '60+', label: 'Adultos mayores', count: 10, width: 50 },
    ]);
  });

  it('sin personas, barras vacías', () => {
    const empty = { '0-9': 0, '10-17': 0, '18-59': 0, '60+': 0 };
    expect(ageRangeBars({ ...stats, people_by_age_range: empty }).map((b) => b.width)).toEqual([
      0, 0, 0, 0,
    ]);
  });
});

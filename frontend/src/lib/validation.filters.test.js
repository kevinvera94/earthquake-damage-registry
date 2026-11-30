// Pruebas de las validaciones de la consulta (T-15, TESTING §3.1)
import { describe, expect, it } from 'vitest';
import { validateDateRange } from './validation';

describe('validateDateRange', () => {
  it('acepta un rango en orden, el mismo día o un solo extremo', () => {
    expect(validateDateRange('2026-09-01', '2026-09-30')).toBe('');
    expect(validateDateRange('2026-09-01', '2026-09-01')).toBe('');
    expect(validateDateRange('2026-09-01', '')).toBe('');
    expect(validateDateRange('', '2026-09-01')).toBe('');
  });

  it('rechaza "desde" posterior a "hasta"', () => {
    expect(validateDateRange('2026-10-02', '2026-10-01')).toMatch(/posterior/);
  });
});

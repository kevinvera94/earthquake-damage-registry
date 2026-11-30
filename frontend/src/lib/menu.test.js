// Menú del área privada según el rol (RF-01-04 CA-3, T-13b).
import { describe, expect, it } from 'vitest';
import { privateMenuItems } from './menu';

const labels = (items) => items.map((item) => item.label);

describe('privateMenuItems', () => {
  it('el administrador ve Usuarios', () => {
    expect(labels(privateMenuItems('admin', '/app/edificaciones'))).toEqual([
      'Edificaciones',
      'Registrar edificación',
      'Usuarios',
    ]);
  });

  it('el inspector no ve Usuarios', () => {
    expect(labels(privateMenuItems('inspector', '/app/edificaciones'))).not.toContain('Usuarios');
  });

  it.each([
    ['/app/edificaciones', 'Edificaciones'],
    ['/app/edificaciones/123/editar', 'Edificaciones'],
    ['/app/edificaciones/nueva', 'Registrar edificación'],
    ['/app/usuarios', 'Usuarios'],
  ])('en %s solo marca "%s"', (pathname, expected) => {
    const current = privateMenuItems('admin', pathname).filter((item) => item.current);
    expect(labels(current)).toEqual([expected]);
  });
});

// Menú del área privada según el rol (RF-01-04 CA-3, T-13b).
import { describe, expect, it } from 'vitest';
import { privateMenuItems, userIdentity } from './menu';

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

describe('userIdentity', () => {
  it('muestra nombre y rol (RF-01-01 CA-1)', () => {
    expect(userIdentity({ full_name: 'Ana Gómez', role: 'inspector' })).toBe(
      'Ana Gómez · Inspector',
    );
    expect(userIdentity({ full_name: 'Ana Gómez', role: 'admin' })).toBe(
      'Ana Gómez · Administrador',
    );
  });

  it('sin rol conocido o sin nombre, no deja el separador suelto', () => {
    expect(userIdentity({ full_name: 'Ana Gómez', role: 'auditor' })).toBe('Ana Gómez');
    expect(userIdentity({ full_name: '  ', role: 'inspector' })).toBe('Inspector');
    expect(userIdentity(null)).toBe('');
  });
});

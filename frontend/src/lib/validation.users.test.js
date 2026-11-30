// Formulario de usuario (RF-01-04): correo y contraseña obligatorios (T-13b).
import { describe, expect, it } from 'vitest';
import { MIN_PASSWORD_LENGTH, toUserPayload, validateUser } from './validation';

const valid = {
  full_name: 'Juan Inspector',
  email: 'juan@example.com',
  role: 'inspector',
  password: 'temporal-123',
};

describe('validateUser', () => {
  it('datos completos → sin errores', () => {
    expect(validateUser(valid)).toEqual({});
  });

  it('campos vacíos → un error por campo', () => {
    expect(validateUser({ full_name: ' ', email: '', role: '', password: '' })).toEqual({
      full_name: 'Escriba el nombre completo.',
      email: 'Escriba el correo.',
      role: 'Elija el rol.',
      password: 'Escriba la contraseña inicial.',
    });
  });

  it('correo sin forma de correo → error de correo', () => {
    expect(validateUser({ ...valid, email: 'juan@example' }).email).toBe(
      'Escriba un correo válido.',
    );
  });

  it('contraseña en el límite: 7 no, 8 sí', () => {
    const short = 'x'.repeat(MIN_PASSWORD_LENGTH - 1);
    expect(validateUser({ ...valid, password: short }).password).toMatch(/al menos 8/);
    expect(validateUser({ ...valid, password: 'x'.repeat(MIN_PASSWORD_LENGTH) })).toEqual({});
  });

  it('contraseña de más de 72 caracteres → error', () => {
    expect(validateUser({ ...valid, password: 'x'.repeat(73) }).password).toMatch(/máximo 72/);
  });
});

describe('toUserPayload', () => {
  it('recorta el nombre y normaliza el correo; la contraseña no se toca', () => {
    expect(
      toUserPayload({
        ...valid,
        full_name: '  Juan  ',
        email: ' Juan@Example.COM ',
        password: ' a b ',
      }),
    ).toEqual({
      full_name: 'Juan',
      email: 'juan@example.com',
      role: 'inspector',
      password: ' a b ',
    });
  });
});

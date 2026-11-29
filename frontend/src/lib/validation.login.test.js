// Formulario de inicio de sesión (RF-01-01).
import { describe, expect, it } from 'vitest';
import { validateLogin } from './validation';

describe('validateLogin', () => {
  it('correo y contraseña válidos → sin errores', () => {
    expect(validateLogin({ email: ' ana@demo.test ', password: 'x' })).toEqual({});
  });

  it('campos vacíos → los dos errores', () => {
    expect(validateLogin({ email: '  ', password: '' })).toEqual({
      email: 'Escriba su correo.',
      password: 'Escriba su contraseña.',
    });
  });

  it('correo sin forma de correo → error de correo', () => {
    expect(validateLogin({ email: 'ana@demo', password: 'x' }).email).toBe(
      'Escriba un correo válido.',
    );
  });

  it('no recorta la contraseña: espacios cuentan', () => {
    expect(validateLogin({ email: 'ana@demo.test', password: ' ' })).toEqual({});
  });
});

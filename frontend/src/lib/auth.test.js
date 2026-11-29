// Mensajes del inicio de sesión (RF-01-01 CA-2 y CA-3, AUTH §4).
import { describe, expect, it } from 'vitest';
import {
  AUTH_UNAVAILABLE,
  DISABLED_USER,
  INVALID_CREDENTIALS,
  profileErrorMessage,
  redirectAfterLogin,
  signInErrorMessage,
} from './auth';

describe('signInErrorMessage', () => {
  it('no revela si falló el correo o la contraseña', () => {
    expect(signInErrorMessage({ status: 400, code: 'invalid_credentials' })).toBe(
      INVALID_CREDENTIALS,
    );
    expect(signInErrorMessage({ status: 400, code: 'email_not_confirmed' })).toBe(
      INVALID_CREDENTIALS,
    );
  });

  it('usuario baneado (desactivado) → mensaje de desactivado', () => {
    expect(signInErrorMessage({ status: 400, code: 'user_banned' })).toBe(DISABLED_USER);
  });

  it('caída de red o de Supabase → intentar de nuevo', () => {
    expect(signInErrorMessage({ name: 'AuthRetryableFetchError', status: 0 })).toBe(
      AUTH_UNAVAILABLE,
    );
    expect(signInErrorMessage({ status: 503 })).toBe(AUTH_UNAVAILABLE);
  });
});

describe('profileErrorMessage', () => {
  it('403 de /api/me → desactivado', () => {
    expect(profileErrorMessage({ status: 403, detail: 'otro texto' })).toBe(DISABLED_USER);
  });

  it('401 → credenciales inválidas', () => {
    expect(profileErrorMessage({ status: 401 })).toBe(INVALID_CREDENTIALS);
  });

  it('otro error → su detalle, o el genérico', () => {
    expect(profileErrorMessage({ status: 0, detail: 'Sin conexión.' })).toBe('Sin conexión.');
    expect(profileErrorMessage({})).toBe(AUTH_UNAVAILABLE);
  });
});

describe('redirectAfterLogin', () => {
  it('vuelve a la ruta privada que se pidió', () => {
    expect(redirectAfterLogin('/app/edificaciones/42')).toBe('/app/edificaciones/42');
  });

  it('cualquier otra cosa → /app', () => {
    expect(redirectAfterLogin(undefined)).toBe('/app');
    expect(redirectAfterLogin('/login')).toBe('/app');
    expect(redirectAfterLogin('https://otro.sitio/app')).toBe('/app');
  });
});

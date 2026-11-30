// Sesión del usuario (AUTH §4). `AuthProvider` llena el contexto; las páginas lo leen con `useAuth`.
import { createContext, useContext } from 'react';

export const AuthContext = createContext(null);

/**
 * `{ status, user, notice, signIn, signOut }`.
 * - `status`: 'loading' | 'signedOut' | 'signedIn'
 * - `user`: el perfil de `/api/me`; `notice`: aviso para el login (p. ej. desactivado)
 */
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth debe usarse dentro de <AuthProvider>.');
  return context;
}

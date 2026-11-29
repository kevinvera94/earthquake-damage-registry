// Sesión con Supabase Auth y perfil del backend (AUTH §4, RF-01-01 a RF-01-03).
// Supabase solo emite el token; rol y estado salen de `/api/me` (ARCHITECTURE P-1).
import { useCallback, useEffect, useMemo, useState } from 'react';
import { AuthContext } from '../hooks/useAuth';
import { getMe } from '../lib/api/users';
import { NOT_CONFIGURED, profileErrorMessage, signInErrorMessage } from '../lib/auth';
import { supabase } from '../lib/supabase';

// `loggedOutFrom`: ruta privada desde la que el usuario cerró sesión. En esa ruta RequireAuth lo
// lleva a la página pública (RF-01-02 CA-1); en cualquier otra, al login (RF-01-03 CA-1)
const SIGNED_OUT = { status: 'signedOut', user: null, notice: '', loggedOutFrom: null };

export default function AuthProvider({ children }) {
  const [state, setState] = useState(supabase ? { ...SIGNED_OUT, status: 'loading' } : SIGNED_OUT);

  // Perfil del backend. Si responde 401/403, la sesión de Supabase no sirve: se cierra
  const loadProfile = useCallback(async () => {
    try {
      const user = await getMe();
      setState({ status: 'signedIn', user, notice: '', loggedOutFrom: null });
    } catch (error) {
      if (error.status === 401 || error.status === 403) await supabase.auth.signOut();
      const notice = profileErrorMessage(error);
      setState({ ...SIGNED_OUT, notice });
      throw new Error(notice, { cause: error });
    }
  }, []);

  useEffect(() => {
    if (!supabase) return undefined;
    let active = true;

    // Sesión guardada de una visita anterior
    supabase.auth.getSession().then(({ data }) => {
      if (!active) return;
      if (data.session) loadProfile().catch(() => {});
      else setState(SIGNED_OUT);
    });

    // Cierre en otra pestaña o token vencido sin renovar. Sin llamadas a Supabase dentro del
    // callback: la librería lo desaconseja
    const { data } = supabase.auth.onAuthStateChange((event) => {
      if (active && event === 'SIGNED_OUT') {
        setState((prev) => ({
          ...SIGNED_OUT,
          notice: prev.notice,
          loggedOutFrom: prev.loggedOutFrom,
        }));
      }
    });

    return () => {
      active = false;
      data.subscription.unsubscribe();
    };
  }, [loadProfile]);

  /** RF-01-01. Lanza un `Error` cuyo `message` se muestra tal cual en el formulario. */
  const signIn = useCallback(
    async (email, password) => {
      if (!supabase) throw new Error(NOT_CONFIGURED);
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) throw new Error(signInErrorMessage(error), { cause: error });
      await loadProfile();
    },
    [loadProfile],
  );

  /** RF-01-02: cierra la sesión; las rutas privadas dejan de ser accesibles. */
  const signOut = useCallback(async () => {
    setState({ ...SIGNED_OUT, loggedOutFrom: window.location.pathname });
    if (supabase) await supabase.auth.signOut();
  }, []);

  const value = useMemo(() => ({ ...state, signIn, signOut }), [state, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

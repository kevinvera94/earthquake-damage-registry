// Protección del área privada (RF-01-03 CA-1). Sin sesión → /login, recordando la ruta pedida.
// La protección real es el 401/403 del backend; esto evita mostrar páginas que no servirían.
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import ServerWakeNotice from './ServerWakeNotice';

/** `role`: si se indica (p. ej. 'admin'), los demás roles ven un aviso en lugar de la página. */
export default function RequireAuth({ role, children }) {
  const { status, user, loggedOutFrom } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <section className="wrap mt">
        <ServerWakeNotice />
        <p role="status">Verificando la sesión…</p>
      </section>
    );
  }
  if (status !== 'signedIn') {
    // Tras "Cerrar sesión", a la página pública (RF-01-02 CA-1); si no, al login (RF-01-03 CA-1)
    if (loggedOutFrom === location.pathname) return <Navigate to="/" replace />;
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  if (role && user.role !== role) {
    return (
      <section className="wrap mt" aria-labelledby="t-sinpermiso">
        <h1 id="t-sinpermiso">Su rol no tiene acceso a esta sección</h1>
      </section>
    );
  }
  return children;
}

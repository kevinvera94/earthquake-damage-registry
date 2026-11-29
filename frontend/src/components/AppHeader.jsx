// Encabezado del área privada (mockup `#cabecera-privada`): nombre y rol del usuario y cerrar
// sesión (RF-01-01 CA-1, RF-01-02). Al salir, RequireAuth lleva a la página pública.
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { USER_ROLES, labelOf } from '../lib/catalogs';

export default function AppHeader() {
  const { user, signOut } = useAuth();

  return (
    <header className="cabecera cabecera--app">
      <div className="wrap wrap--app cabecera__in">
        <Link className="marca marca--compacta" to="/app" aria-label="Ir al área privada">
          <svg className="marca__icono" viewBox="0 0 40 40" aria-hidden="true">
            <rect width="40" height="40" rx="6" fill="currentColor" />
            <path
              d="M9 31V15l11-6 11 6v16H9Z"
              fill="none"
              stroke="#fff"
              strokeWidth="2.4"
              strokeLinejoin="round"
            />
            <path
              d="M21 13l-3 6 4 3-3 6"
              fill="none"
              stroke="#F2C200"
              strokeWidth="2.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span className="marca__texto">
            <span className="marca__nombre">Registro de Edificaciones</span>
            <span className="marca__sub">Área privada</span>
          </span>
        </Link>
        <div className="usuario">
          <span className="usuario__nombre">
            {user.full_name} · {labelOf(USER_ROLES, user.role)}
          </span>
          <button className="btn btn--fantasma btn--chico" type="button" onClick={signOut}>
            Cerrar sesión
          </button>
        </div>
      </div>
    </header>
  );
}

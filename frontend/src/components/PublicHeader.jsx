// Encabezado del área pública (mockup `#cabecera-publica`) con el botón "Iniciar sesión"
// (RF-05-01 CA-5). Con una sesión abierta, el botón lleva al área privada.
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';

export default function PublicHeader() {
  const { status } = useAuth();

  return (
    <header className="cabecera">
      <div className="wrap cabecera__in">
        <Link className="marca" to="/" aria-label="Registro de Edificaciones, ir al inicio">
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
            <span className="marca__sub">Sismo del 10 de agosto de 2026, Santiago de Cali</span>
          </span>
        </Link>
        <nav className="nav-publica" aria-label="Principal">
          <Link to="/" aria-current="page">
            Estado general
          </Link>
          {status === 'signedIn' ? (
            <Link className="btn btn--primario" to="/app">
              Ir al área privada
            </Link>
          ) : (
            <Link className="btn btn--primario" to="/login">
              Iniciar sesión
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}

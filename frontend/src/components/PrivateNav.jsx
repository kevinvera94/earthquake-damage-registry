// Menú del área privada (mockup `pintarMenu`). "Usuarios" solo aparece para el administrador
// (RF-01-04 CA-3); la protección real es el 403 del backend (AUTH §4).
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import './PrivateNav.css';

const NEW_BUILDING = '/app/edificaciones/nueva';

const ITEMS = [
  {
    to: '/app/edificaciones',
    label: 'Edificaciones',
    // La consulta, la ficha y la edición; "Registrar" tiene su propia opción
    isActive: (path) => path.startsWith('/app/edificaciones') && path !== NEW_BUILDING,
  },
  { to: NEW_BUILDING, label: 'Registrar edificación', isActive: (path) => path === NEW_BUILDING },
  {
    to: '/app/usuarios',
    label: 'Usuarios',
    role: 'admin',
    isActive: (path) => path.startsWith('/app/usuarios'),
  },
];

export default function PrivateNav() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const items = ITEMS.filter((item) => !item.role || item.role === user.role);

  return (
    <nav className="menu-privado" aria-label="Área privada">
      <ul className="wrap wrap--app">
        {items.map((item) => (
          <li key={item.to}>
            <Link to={item.to} aria-current={item.isActive(pathname) ? 'page' : undefined}>
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

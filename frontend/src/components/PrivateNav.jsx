// Menú del área privada (mockup `pintarMenu`). "Usuarios" solo aparece para el administrador
// (RF-01-04 CA-3); la protección real es el 403 del backend (AUTH §4).
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { privateMenuItems } from '../lib/menu';
import './PrivateNav.css';

export default function PrivateNav() {
  const { user } = useAuth();
  const { pathname } = useLocation();

  return (
    <nav className="menu-privado" aria-label="Área privada">
      <ul className="wrap wrap--app">
        {privateMenuItems(user.role, pathname).map((item) => (
          <li key={item.to}>
            <Link to={item.to} aria-current={item.current ? 'page' : undefined}>
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

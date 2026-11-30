// Opciones del menú del área privada según el rol (mockup `pintarMenu`). Función pura para
// probarla sin montar componentes; la usa `PrivateNav.jsx`.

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
    // RF-01-04 CA-3: el inspector no ve la gestión de usuarios
    role: 'admin',
    isActive: (path) => path.startsWith('/app/usuarios'),
  },
];

/** Opciones visibles para `role`, con `current` = la de `pathname`. */
export function privateMenuItems(role, pathname) {
  return ITEMS.filter((item) => !item.role || item.role === role).map(
    ({ to, label, isActive }) => ({ to, label, current: isActive(pathname) }),
  );
}

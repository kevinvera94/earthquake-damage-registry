// Marco del área privada: encabezado con el usuario y la página de la ruta (`Outlet`).
import { Outlet } from 'react-router-dom';
import AppHeader from './AppHeader';
import RequireAuth from './RequireAuth';

export default function PrivateLayout() {
  return (
    <RequireAuth>
      <AppHeader />
      <Outlet />
    </RequireAuth>
  );
}

// Marco del área privada: encabezado con el usuario, menú según el rol (T-13b) y la página de la
// ruta (`Outlet`).
import { Outlet } from 'react-router-dom';
import AppHeader from './AppHeader';
import PrivateNav from './PrivateNav';
import RequireAuth from './RequireAuth';

export default function PrivateLayout() {
  return (
    <RequireAuth>
      <AppHeader />
      <PrivateNav />
      <Outlet />
    </RequireAuth>
  );
}

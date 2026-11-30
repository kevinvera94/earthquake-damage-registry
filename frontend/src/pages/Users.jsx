// Gestión de usuarios, solo Administrador (RF-01-04, RF-01-05). Estructura del mockup
// (`data-vista="usuarios"`): tabla con nombre, correo, rol y estado, crear y desactivar o
// reactivar. La ruta exige rol admin (`RequireAuth`); la protección real es el 403 del backend.
import { useCallback, useState } from 'react';
import UserDialog from '../components/UserDialog';
import { useAsync } from '../hooks/useAsync';
import { useAuth } from '../hooks/useAuth';
import { listUsers, setUserActive } from '../lib/api/users';
import { USER_ROLES, labelOf } from '../lib/catalogs';

const TOGGLE_ERROR = 'No fue posible cambiar el estado del usuario.';

export default function Users() {
  const { user: currentUser } = useAuth();
  const loadUsers = useCallback(() => listUsers(), []);
  const { data: users, error, loading, setData } = useAsync(loadUsers);

  const [creating, setCreating] = useState(false);
  const [notice, setNotice] = useState('');
  const [actionError, setActionError] = useState('');
  // Id del usuario cuyo estado se está cambiando: evita dos clics seguidos
  const [togglingId, setTogglingId] = useState(null);

  function openCreate() {
    setNotice('');
    setActionError('');
    setCreating(true);
  }

  function handleCreated(created) {
    setCreating(false);
    // RF-01-05 CA-1: la tabla queda ordenada por nombre, como la devuelve el backend. Si la
    // lista no había cargado, al menos aparece el usuario creado
    setData(
      [...(users ?? []), created].sort((a, b) => a.full_name.localeCompare(b.full_name, 'es')),
    );
    setNotice(`Usuario creado: ${created.email}. Ya puede iniciar sesión.`);
  }

  async function handleToggle(target) {
    setNotice('');
    setActionError('');
    setTogglingId(target.id);
    try {
      const updated = await setUserActive(target.id, !target.is_active);
      setData(users.map((u) => (u.id === updated.id ? updated : u)));
      setNotice(
        updated.is_active
          ? `${updated.full_name} puede volver a iniciar sesión.`
          : `${updated.full_name} ya no puede iniciar sesión.`,
      );
    } catch (err) {
      setActionError(err.detail ?? TOGGLE_ERROR);
    } finally {
      setTogglingId(null);
    }
  }

  return (
    <section className="wrap mt" aria-labelledby="t-usuarios">
      <div className="app-cab">
        <h1 id="t-usuarios">Usuarios</h1>
        {/* Mientras se guarda un cambio de estado no se crea: las dos respuestas reescriben la
            lista y la que llegue última borraría a la otra */}
        <button
          className="btn btn--primario"
          type="button"
          onClick={openCreate}
          disabled={togglingId !== null}
        >
          Crear usuario
        </button>
      </div>
      <p className="lead lead--app">
        Solo el administrador crea cuentas. No existe registro público. Los usuarios no se borran:
        se desactivan.
      </p>

      {notice && (
        <p className="aviso aviso--ok" role="status">
          {notice}
        </p>
      )}
      {(actionError || error) && (
        <p className="aviso aviso--error" role="alert">
          {actionError || error.detail}
        </p>
      )}

      {loading && !users && <p aria-live="polite">Cargando los usuarios…</p>}

      {users && (
        <div className="tabla-envoltura">
          <table className="tabla tabla--datos">
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Correo</th>
                <th scope="col">Rol</th>
                <th scope="col">Estado</th>
                <th scope="col">
                  <span className="sr">Acciones</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>
                    <strong>{u.full_name}</strong>
                  </td>
                  <td>{u.email}</td>
                  <td>{labelOf(USER_ROLES, u.role)}</td>
                  <td>
                    {u.is_active ? (
                      <span className="etq etq--verde">Activo</span>
                    ) : (
                      <span className="etq etq--neutro">Inactivo</span>
                    )}
                  </td>
                  <td>
                    {/* RF-01-05 CA-2: no puede desactivarse a sí mismo */}
                    {u.id === currentUser.id ? (
                      <span className="caja__nota">Su cuenta</span>
                    ) : (
                      <button
                        className="btn btn--fantasma btn--chico"
                        type="button"
                        onClick={() => handleToggle(u)}
                        disabled={togglingId !== null}
                        aria-label={`${u.is_active ? 'Desactivar' : 'Activar'} a ${u.full_name}`}
                      >
                        {togglingId === u.id
                          ? 'Guardando…'
                          : u.is_active
                            ? 'Desactivar'
                            : 'Activar'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <UserDialog open={creating} onClose={() => setCreating(false)} onSaved={handleCreated} />
    </section>
  );
}

// Diálogo para crear un usuario (RF-01-04). Estructura del mockup (`#dlg-usuario`): nombre,
// correo, rol y contraseña inicial. Solo lo abre el administrador; el backend lo exige (403).
import { useEffect, useRef, useState } from 'react';
import { createUser } from '../lib/api/users';
import { USER_ROLES } from '../lib/catalogs';
import { MIN_PASSWORD_LENGTH, toUserPayload, validateUser } from '../lib/validation';

const SAVE_ERROR = 'No fue posible crear el usuario.';
const CONFLICT_STATUS = 409;

const emptyValues = () => ({ full_name: '', email: '', role: 'inspector', password: '' });

const FIELDS = [
  { name: 'full_name', label: 'Nombre completo', type: 'text', autoComplete: 'off' },
  { name: 'email', label: 'Correo electrónico', type: 'email', autoComplete: 'off' },
];

/** `open`: si está abierto. `onClose()`: cerrar sin guardar. `onSaved(user)`: se creó. */
export default function UserDialog({ open, onClose, onSaved }) {
  const dialogRef = useRef(null);
  const [values, setValues] = useState(emptyValues);
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState('');
  const [saving, setSaving] = useState(false);

  // <dialog> nativo: showModal() da el foco atrapado y Esc para cerrar
  useEffect(() => {
    const dialog = dialogRef.current;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  // Cada vez que se abre, el formulario parte de cero
  const [openedFor, setOpenedFor] = useState(open);
  if (open !== openedFor) {
    setOpenedFor(open);
    if (open) {
      setValues(emptyValues());
      setErrors({});
      setApiError('');
    }
  }

  const handleChange = (field, value) => setValues((prev) => ({ ...prev, [field]: value }));

  async function handleSubmit(event) {
    event.preventDefault();
    const found = validateUser(values);
    setErrors(found);
    setApiError('');
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const saved = await createUser(toUserPayload(values));
      onSaved(saved);
    } catch (err) {
      // RF-01-04 CA-1: el correo repetido se marca en su campo
      if (err.status === CONFLICT_STATUS) setErrors({ email: err.detail });
      else setApiError(err.detail ?? SAVE_ERROR);
    } finally {
      setSaving(false);
    }
  }

  const fieldProps = (name) => ({
    id: `du-${name}`,
    value: values[name],
    onChange: (event) => handleChange(name, event.target.value),
    'aria-invalid': errors[name] ? 'true' : undefined,
    'aria-describedby': errors[name] ? `du-${name}-error` : undefined,
  });

  const fieldError = (name) =>
    errors[name] && (
      <p className="campo__error" id={`du-${name}-error`}>
        {errors[name]}
      </p>
    );

  return (
    // Mientras se guarda no se cierra: el usuario creería que no se creó y lo repetiría
    <dialog
      className="dialogo"
      ref={dialogRef}
      aria-labelledby="t-dlg-usuario"
      onClose={onClose}
      onCancel={(event) => saving && event.preventDefault()}
    >
      <form onSubmit={handleSubmit} noValidate>
        <h2 id="t-dlg-usuario">Crear usuario</h2>
        {apiError && (
          <p className="aviso aviso--error" role="alert">
            {apiError}
          </p>
        )}

        {FIELDS.map(({ name, label, type, autoComplete }) => (
          <div className="campo" key={name}>
            <label htmlFor={`du-${name}`}>{label}</label>
            <input type={type} autoComplete={autoComplete} {...fieldProps(name)} />
            {fieldError(name)}
          </div>
        ))}

        <div className="campo">
          <label htmlFor="du-role">Rol</label>
          <select {...fieldProps('role')}>
            {USER_ROLES.map((role) => (
              <option key={role.value} value={role.value}>
                {role.label}
              </option>
            ))}
          </select>
          {fieldError('role')}
        </div>

        <div className="campo">
          <label htmlFor="du-password">Contraseña inicial</label>
          <input
            type="password"
            autoComplete="new-password"
            {...fieldProps('password')}
            aria-describedby={errors.password ? 'du-password-error' : 'du-password-ayuda'}
          />
          <p className="campo__ayuda" id="du-password-ayuda">
            Mínimo {MIN_PASSWORD_LENGTH} caracteres. Entréguela al usuario por un canal privado.
          </p>
          {fieldError('password')}
        </div>

        <div className="dialogo__pie">
          <button className="btn btn--fantasma" type="button" onClick={onClose} disabled={saving}>
            Cancelar
          </button>
          <button className="btn btn--primario" type="submit" disabled={saving}>
            {saving ? 'Creando…' : 'Crear usuario'}
          </button>
        </div>
      </form>
    </dialog>
  );
}

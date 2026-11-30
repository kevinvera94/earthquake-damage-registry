// Inicio de sesión (RF-01-01). Estructura del mockup (`data-vista="ingresar"`).
import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import ServerWakeNotice from '../components/ServerWakeNotice';
import { useAuth } from '../hooks/useAuth';
import { redirectAfterLogin } from '../lib/auth';
import { validateLogin } from '../lib/validation';

export default function Login() {
  const { status, notice, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [values, setValues] = useState({ email: '', password: '' });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const target = redirectAfterLogin(location.state?.from);

  if (status === 'signedIn') return <Navigate to={target} replace />;

  const set = (field) => (event) => setValues((prev) => ({ ...prev, [field]: event.target.value }));

  async function handleSubmit(event) {
    event.preventDefault();
    const found = validateLogin(values);
    setErrors(found);
    setFormError('');
    if (Object.keys(found).length) return;
    setSubmitting(true);
    try {
      await signIn(values.email.trim(), values.password);
      navigate(target, { replace: true });
    } catch (error) {
      setFormError(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  const message = formError || notice;

  return (
    <section className="wrap ingreso" aria-labelledby="t-ingresar">
      <div className="ingreso__caja">
        <h1 id="t-ingresar">Ingresar al área privada</h1>
        <p>Para personal autorizado: administradores e inspectores.</p>
        <ServerWakeNotice />
        {message && (
          <p className="aviso aviso--error" role="alert">
            {message}
          </p>
        )}
        <form onSubmit={handleSubmit} noValidate>
          <div className="campo">
            <label htmlFor="correo">Correo electrónico</label>
            <input
              id="correo"
              type="email"
              autoComplete="username"
              value={values.email}
              onChange={set('email')}
              aria-invalid={errors.email ? 'true' : undefined}
              aria-describedby={errors.email ? 'err-correo' : undefined}
            />
            {errors.email && (
              <p className="campo__error" id="err-correo">
                {errors.email}
              </p>
            )}
          </div>
          <div className="campo">
            <label htmlFor="clave">Contraseña</label>
            <input
              id="clave"
              type="password"
              autoComplete="current-password"
              value={values.password}
              onChange={set('password')}
              aria-invalid={errors.password ? 'true' : undefined}
              aria-describedby={errors.password ? 'err-clave' : undefined}
            />
            {errors.password && (
              <p className="campo__error" id="err-clave">
                {errors.password}
              </p>
            )}
          </div>
          <button
            className="btn btn--primario btn--ancho"
            type="submit"
            disabled={submitting || status === 'loading'}
          >
            {submitting ? 'Ingresando…' : 'Ingresar'}
          </button>
        </form>
        <p className="ingreso__nota">
          Las cuentas las crea el administrador del sistema. Si no tiene una, solicítela a su
          coordinador.
        </p>
      </div>
    </section>
  );
}

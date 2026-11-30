// Diálogo para registrar una inspección o reinspección desde la ficha (RF-02-04). Estructura del
// mockup (`camposInspeccion`, `#dlg-insp`): fecha-hora por defecto "ahora", sticker y
// observaciones. El inspector no se elige: es el usuario de la sesión (CA-1, RN-04).
import { useEffect, useRef, useState } from 'react';
import { createInspection } from '../lib/api/inspections';
import { STICKERS } from '../lib/catalogs';
import { toDateTimeInput } from '../lib/format';
import { EARTHQUAKE_DATE_INPUT, toInspectionPayload, validateInspection } from '../lib/validation';

// Mismo mapa que `StickerBadge.jsx`: un archivo de componente no puede exportar constantes sin
// romper el fast refresh de Vite. Para tener una sola copia habría que llevarlo a `catalogs.js`
// (archivo compartido, CODING-STANDARDS §3)
const CSS_MODIFIER = { red: 'rojo', yellow: 'amarillo', green: 'verde' };

const SAVE_ERROR = 'No fue posible registrar la inspección.';
const VALIDATION_STATUS = 422;
// El formulario ya validó sticker y observaciones: un 422 del servidor es por la fecha, p. ej. si
// el reloj del dispositivo va adelantado respecto al del servidor
const SERVER_DATE_ERROR =
  'El servidor rechazó la fecha: no puede ser futura ni anterior al sismo. Revise la hora.';

const emptyValues = () => ({ inspected_at: toDateTimeInput(), sticker: '', notes: '' });

/**
 * `open`: si el diálogo está abierto. `reinspection`: la edificación ya tiene inspecciones.
 * `onClose()`: cerrar sin guardar. `onSaved(inspection)`: se registró; la ficha se recarga.
 */
export default function InspectionDialog({ buildingId, open, reinspection, onClose, onSaved }) {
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

  // Cada vez que se abre, el formulario parte de cero con la hora actual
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
    const found = validateInspection(values);
    setErrors(found);
    setApiError('');
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const saved = await createInspection(buildingId, toInspectionPayload(values));
      onSaved(saved);
    } catch (err) {
      if (err.status === VALIDATION_STATUS) setErrors({ inspected_at: SERVER_DATE_ERROR });
      else setApiError(err.detail ?? SAVE_ERROR);
    } finally {
      setSaving(false);
    }
  }

  const title = reinspection ? 'Registrar reinspección' : 'Registrar inspección';

  return (
    // onClose: también cuando se cierra con Esc. Mientras se guarda no se puede cerrar: la
    // inspección no se puede borrar y el usuario creería que no quedó registrada
    <dialog
      className="dialogo dialogo--ancho"
      ref={dialogRef}
      aria-labelledby="t-dlg-insp"
      onClose={onClose}
      onCancel={(event) => saving && event.preventDefault()}
    >
      <form onSubmit={handleSubmit} noValidate>
        <h2 id="t-dlg-insp">{title}</h2>
        <p className="campo__ayuda">
          La inspección no se puede editar ni borrar después. Si hay un error, se registra una
          nueva.
        </p>
        {apiError && (
          <p className="aviso aviso--error" role="alert">
            {apiError}
          </p>
        )}

        <div className="rejilla">
          <div className="campo">
            <label htmlFor="di-inspected_at">Fecha y hora</label>
            <input
              id="di-inspected_at"
              type="datetime-local"
              min={EARTHQUAKE_DATE_INPUT}
              max={toDateTimeInput()}
              value={values.inspected_at}
              onChange={(event) => handleChange('inspected_at', event.target.value)}
              aria-invalid={errors.inspected_at ? 'true' : undefined}
              aria-describedby={errors.inspected_at ? 'di-inspected_at-error' : 'di-hora-ayuda'}
            />
            <p className="campo__ayuda" id="di-hora-ayuda">
              Hora de Colombia.
            </p>
            {errors.inspected_at && (
              <p className="campo__error" id="di-inspected_at-error">
                {errors.inspected_at}
              </p>
            )}
          </div>
          <p className="campo__ayuda">El inspector es el usuario que inició sesión; no se elige.</p>
        </div>

        <fieldset
          className="grupo"
          aria-invalid={errors.sticker ? 'true' : undefined}
          aria-describedby={errors.sticker ? 'di-sticker-error' : undefined}
        >
          <legend>Sticker instalado</legend>
          <div className="elige-sticker">
            {STICKERS.map((sticker) => (
              <div
                key={sticker.value}
                className={`opcion-sticker opcion-sticker--${CSS_MODIFIER[sticker.value]}`}
              >
                <input
                  type="radio"
                  name="di-sticker"
                  id={`di-st-${sticker.value}`}
                  value={sticker.value}
                  checked={values.sticker === sticker.value}
                  onChange={(event) => handleChange('sticker', event.target.value)}
                />
                <label htmlFor={`di-st-${sticker.value}`}>
                  <span className="sticker__banda">
                    {sticker.label}: {sticker.title.toLowerCase()}
                  </span>
                  <span className="desc">{sticker.description}</span>
                </label>
              </div>
            ))}
          </div>
          {errors.sticker && (
            <p className="campo__error" id="di-sticker-error">
              {errors.sticker}
            </p>
          )}
        </fieldset>

        <div className="campo">
          <label htmlFor="di-notes">Observaciones (opcional)</label>
          <textarea
            id="di-notes"
            rows={3}
            value={values.notes}
            onChange={(event) => handleChange('notes', event.target.value)}
          />
        </div>

        <div className="dialogo__pie">
          <button className="btn btn--fantasma" type="button" onClick={onClose} disabled={saving}>
            Cancelar
          </button>
          <button className="btn btn--primario" type="submit" disabled={saving}>
            {saving ? 'Registrando…' : title}
          </button>
        </div>
      </form>
    </dialog>
  );
}

// Campos de la edificación y su cobertura (RF-02-02, RF-02-03). Estructura del mockup
// (`camposEdificacion`): se reutilizan al crear y al editar. No incluye el código catastral,
// que la página maneja aparte porque no se puede editar.
import { COMUNAS, SECTORS } from '../lib/catalogs';
import { MAX_FLOORS, MIN_FLOORS } from '../lib/validation';

const COVERAGE = [
  { name: 'is_insured', label: 'Está asegurada' },
  { name: 'has_mortgage', label: 'Tiene hipoteca' },
  { name: 'has_leasing', label: 'Está en leasing' },
];

/**
 * `values`: valores del formulario (texto en los inputs, booleanos en la cobertura).
 * `errors`: `{ campo: mensaje }` de `validateBuilding`. `onChange(campo, valor)`.
 */
export default function BuildingFields({ values, errors, onChange }) {
  const inputProps = (name) => ({
    id: `ed-${name}`,
    value: values[name],
    onChange: (event) => onChange(name, event.target.value),
    'aria-invalid': errors[name] ? 'true' : undefined,
    'aria-describedby': errors[name] ? `ed-${name}-error` : undefined,
  });

  function field(name, label, input) {
    return (
      <div className="campo">
        <label htmlFor={`ed-${name}`}>{label}</label>
        {input}
        {errors[name] && (
          <p className="campo__error" id={`ed-${name}-error`}>
            {errors[name]}
          </p>
        )}
      </div>
    );
  }

  return (
    <>
      <div className="rejilla">
        {field(
          'address',
          'Dirección',
          <input {...inputProps('address')} placeholder="Ej.: Carrera 24 # 9-15" />,
        )}
        {field(
          'comuna',
          'Comuna',
          <select {...inputProps('comuna')}>
            {COMUNAS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>,
        )}
        {field('neighborhood', 'Barrio', <input {...inputProps('neighborhood')} />)}
        {field(
          'sector',
          'Sector / uso',
          <select {...inputProps('sector')}>
            {SECTORS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>,
        )}
        {field(
          'floors',
          'Número de pisos',
          <input
            {...inputProps('floors')}
            type="number"
            min={MIN_FLOORS}
            max={MAX_FLOORS}
            step="1"
            inputMode="numeric"
          />,
        )}
      </div>
      <fieldset className="grupo">
        <legend>Cobertura</legend>
        <p className="campo__ayuda">
          Cada opción es independiente: una edificación puede estar asegurada y tener hipoteca al
          mismo tiempo.
        </p>
        {COVERAGE.map((item) => (
          <label className="check" key={item.name}>
            <input
              type="checkbox"
              checked={values[item.name]}
              onChange={(event) => onChange(item.name, event.target.checked)}
            />{' '}
            {item.label}
          </label>
        ))}
      </fieldset>
    </>
  );
}

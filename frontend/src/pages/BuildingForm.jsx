// Buscar, crear y editar edificación (RF-02-01 a RF-02-03). Rutas (App.jsx):
// - /app/edificaciones/nueva: primero se busca el código catastral; si existe se ofrece la
//   ficha (RF-02-01 CA-1), si no, el formulario con el código ya diligenciado (CA-2)
// - /app/edificaciones/:id/editar: todos los campos menos el código catastral (RF-02-03 CA-1)
import { useCallback, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import BuildingFields from '../components/BuildingFields';
import StickerBadge from '../components/StickerBadge';
import { useAsync } from '../hooks/useAsync';
import { createBuilding, getBuilding, lookupBuilding, updateBuilding } from '../lib/api/buildings';
import { COMUNAS, labelOf } from '../lib/catalogs';
import { toBuildingPayload, validateBuilding, validateCadastralCode } from '../lib/validation';

// Valores por defecto del mockup; la cobertura arranca en "No" (RF-02-02 CA-3)
const EMPTY = {
  address: '',
  comuna: '1',
  neighborhood: '',
  sector: 'housing',
  floors: '1',
  is_insured: false,
  has_mortgage: false,
  has_leasing: false,
};

// Los inputs trabajan con texto; la API devuelve números
function valuesFromBuilding(building) {
  return {
    address: building.address,
    comuna: String(building.comuna),
    neighborhood: building.neighborhood,
    sector: building.sector,
    floors: String(building.floors),
    is_insured: building.is_insured,
    has_mortgage: building.has_mortgage,
    has_leasing: building.has_leasing,
  };
}

const NOT_FOUND = 404;
const SAVE_ERROR = 'No fue posible guardar la edificación.';

export default function BuildingForm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const editing = Boolean(id);

  // Edición: se carga la edificación. Creación: no hay nada que cargar
  const loadBuilding = useCallback(() => getBuilding(id), [id]);
  const loaded = useAsync(loadBuilding, { immediate: editing });

  // Búsqueda previa (solo al crear): null = sin buscar; { found } = resultado
  const [code, setCode] = useState('');
  const [codeError, setCodeError] = useState('');
  const [search, setSearch] = useState(null);
  const [searching, setSearching] = useState(false);

  // `edits` es null hasta el primer cambio: así el formulario de edición parte de lo cargado
  // sin copiar los datos en un efecto
  const [edits, setEdits] = useState(null);
  const base = editing && loaded.data ? valuesFromBuilding(loaded.data) : EMPTY;
  const values = edits ?? base;
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState('');
  const [saving, setSaving] = useState(false);

  const handleChange = (field, value) =>
    setEdits((prev) => ({ ...(prev ?? base), [field]: value }));

  async function handleSearch(event) {
    event.preventDefault();
    const error = validateCadastralCode(code);
    setCodeError(error);
    setApiError('');
    if (error) return;
    setSearching(true);
    try {
      setSearch({ found: await lookupBuilding(code.trim()) });
    } catch (err) {
      if (err.status === NOT_FOUND) setSearch({ found: null });
      else setApiError(err.detail);
    } finally {
      setSearching(false);
    }
  }

  function searchAgain() {
    setSearch(null);
    setEdits(null);
    setErrors({});
    setApiError('');
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const options = { includeCode: !editing };
    const formValues = editing ? values : { ...values, cadastral_code: code };
    const found = validateBuilding(formValues, options);
    setErrors(found);
    setApiError('');
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const payload = toBuildingPayload(formValues, options);
      const saved = editing ? await updateBuilding(id, payload) : await createBuilding(payload);
      navigate(`/app/edificaciones/${saved.id}`);
    } catch (err) {
      // 409 (RN-01): el detalle del backend ya explica que el código existe
      setApiError(err.detail ?? SAVE_ERROR);
      setSaving(false);
    }
  }

  const title = editing ? 'Editar edificación' : 'Registrar edificación';
  const cancelTo = editing ? `/app/edificaciones/${id}` : '/app/edificaciones';
  const showForm = editing ? Boolean(loaded.data) : search !== null && search.found === null;

  return (
    <section className="wrap mt">
      <div className="app-cab">
        <h1>{title}</h1>
      </div>

      {editing && loaded.loading && <p aria-live="polite">Cargando la edificación…</p>}
      {editing && loaded.error && (
        <p className="aviso aviso--error" role="alert">
          {loaded.error.detail}
        </p>
      )}

      {!editing && (
        <form className="caja" onSubmit={handleSearch} noValidate>
          <div className="campo">
            <label htmlFor="ed-cadastral_code">Código catastral</label>
            <input
              id="ed-cadastral_code"
              value={code}
              onChange={(event) => setCode(event.target.value)}
              readOnly={search !== null}
              inputMode="numeric"
              aria-invalid={codeError ? 'true' : undefined}
              aria-describedby={codeError ? 'ed-cadastral_code-error' : 'ayuda-catastral'}
            />
            <p className="campo__ayuda" id="ayuda-catastral">
              Primero se busca el código. Si la edificación ya existe, la reinspección se registra
              desde su ficha.
            </p>
            {codeError && (
              <p className="campo__error" id="ed-cadastral_code-error">
                {codeError}
              </p>
            )}
          </div>
          <p className="mt-chico">
            {search === null ? (
              <button className="btn btn--primario" type="submit" disabled={searching}>
                {searching ? 'Buscando…' : 'Buscar'}
              </button>
            ) : (
              <button className="btn btn--fantasma" type="button" onClick={searchAgain}>
                Buscar otro código
              </button>
            )}
          </p>
          {search?.found && (
            <p className="aviso aviso--info" role="status">
              Esta edificación ya está registrada: <strong>{search.found.address}</strong>,{' '}
              {labelOf(COMUNAS, search.found.comuna).toLowerCase()}. Sticker vigente:{' '}
              <StickerBadge sticker={search.found.current_sticker} />.{' '}
              <Link to={`/app/edificaciones/${search.found.id}`}>Abra su ficha</Link> para registrar
              la reinspección o editar sus datos.
            </p>
          )}
          {search?.found === null && (
            <p className="aviso aviso--info" role="status">
              No hay una edificación con ese código. Complete sus datos para registrarla.
            </p>
          )}
          {!showForm && apiError && (
            <p className="aviso aviso--error" role="alert">
              {apiError}
            </p>
          )}
        </form>
      )}

      {showForm && (
        <form className="caja form-insp mt-chico" onSubmit={handleSubmit} noValidate>
          {editing && (
            <p className="campo__ayuda">
              Código catastral {loaded.data.cadastral_code} (no se puede cambiar).
            </p>
          )}
          {apiError && (
            <p className="aviso aviso--error" role="alert">
              {apiError}
            </p>
          )}
          <BuildingFields values={values} errors={errors} onChange={handleChange} />
          <div className="form-insp__pie">
            <Link className="btn btn--fantasma" to={cancelTo}>
              Cancelar
            </Link>
            <button className="btn btn--primario" type="submit" disabled={saving}>
              {saving ? 'Guardando…' : editing ? 'Guardar cambios' : 'Registrar edificación'}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

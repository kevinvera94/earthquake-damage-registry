// Ficha de la edificación (RF-04-03, RF-02-05) y registro de inspecciones (RF-02-04). Estructura
// del mockup (`pintarFicha`): datos, cobertura, sticker vigente e historial. Las personas las
// agrega T-12 y la exportación a PDF, T-18.
import { useCallback, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import InspectionDialog from '../components/InspectionDialog';
import StickerBadge from '../components/StickerBadge';
import { useAsync } from '../hooks/useAsync';
import { getBuilding } from '../lib/api/buildings';
import { COMUNAS, SECTORS, labelOf } from '../lib/catalogs';
import { formatDateTime } from '../lib/format';

const NOT_FOUND = 404;
const yesNo = (value) => (value ? 'Sí' : 'No');

export default function BuildingDetail() {
  const { id } = useParams();
  const loadBuilding = useCallback(() => getBuilding(id), [id]);
  const { data: building, error, loading, run: reload } = useAsync(loadBuilding);

  const [inspecting, setInspecting] = useState(false);
  const [notice, setNotice] = useState('');

  async function handleInspectionSaved() {
    setInspecting(false);
    // RF-02-04 CA-3: la ficha se recarga y muestra el nuevo sticker vigente y el historial
    try {
      await reload();
      setNotice('Inspección registrada. El sticker vigente es el de la inspección más reciente.');
    } catch {
      // El error de la recarga ya queda en `error` y se muestra en la página
    }
  }

  if (loading && !building) {
    return (
      <section className="wrap mt">
        <p aria-live="polite">Cargando la ficha…</p>
      </section>
    );
  }

  if (error && !building) {
    return (
      <section className="wrap mt">
        {error.status === NOT_FOUND ? (
          <div className="vacio-grande">
            <h1>No encontramos esta edificación</h1>
            <p>Puede que el enlace no sea correcto.</p>
            <Link className="btn btn--primario" to="/app/edificaciones">
              Volver a la consulta
            </Link>
          </div>
        ) : (
          <p className="aviso aviso--error" role="alert">
            {error.detail}
          </p>
        )}
      </section>
    );
  }

  if (!building) return null;

  const comuna = labelOf(COMUNAS, building.comuna);
  const inspections = building.inspections;
  const reinspection = inspections.length > 0;

  return (
    <section className="wrap mt">
      <Link className="volver" to="/app/edificaciones">
        ‹ Volver a la consulta
      </Link>

      <div className="ficha-cab">
        <div>
          <h1>{building.address}</h1>
          <p>
            {comuna}, {building.neighborhood}. Código catastral {building.cadastral_code}
          </p>
          <p>
            Sticker vigente: <StickerBadge sticker={building.current_sticker} />
          </p>
        </div>
        <div className="ficha-acciones">
          <Link className="btn btn--fantasma" to={`/app/edificaciones/${building.id}/editar`}>
            Editar edificación
          </Link>
          <button className="btn btn--secundario" type="button" onClick={() => setInspecting(true)}>
            {reinspection ? 'Registrar reinspección' : 'Registrar inspección'}
          </button>
        </div>
      </div>

      {notice && (
        <p className="aviso aviso--ok" role="status">
          {notice}
        </p>
      )}
      {error && (
        <p className="aviso aviso--error" role="alert">
          {error.detail}
        </p>
      )}

      <div className="ficha-rejilla">
        <section className="caja" aria-labelledby="t-ident">
          <h2 id="t-ident">Datos de la edificación</h2>
          <dl className="datos">
            <dt>Sector / uso</dt>
            <dd>{labelOf(SECTORS, building.sector)}</dd>
            <dt>Número de pisos</dt>
            <dd>{building.floors}</dd>
            <dt>Comuna</dt>
            <dd>{comuna}</dd>
            <dt>Barrio</dt>
            <dd>{building.neighborhood}</dd>
          </dl>
        </section>

        <section className="caja" aria-labelledby="t-cob">
          <h2 id="t-cob">Cobertura</h2>
          <dl className="datos">
            <dt>Asegurada</dt>
            <dd>{yesNo(building.is_insured)}</dd>
            <dt>Con hipoteca</dt>
            <dd>{yesNo(building.has_mortgage)}</dd>
            <dt>Con leasing</dt>
            <dd>{yesNo(building.has_leasing)}</dd>
          </dl>
        </section>

        {/* T-12: aquí va la sección de personas ocupantes */}

        <section className="caja ancho" aria-labelledby="t-hist">
          <h2 id="t-hist">Historial de inspecciones ({inspections.length})</h2>
          {/* RF-02-05 CA-3: el backend las envía de la más reciente a la más antigua */}
          {reinspection ? (
            <ol className="historial">
              {inspections.map((inspection, index) => (
                <li key={inspection.id}>
                  <b>
                    {formatDateTime(inspection.inspected_at)}{' '}
                    <StickerBadge sticker={inspection.sticker} />
                    {index === 0 && (
                      <>
                        {' '}
                        <span className="etq etq--neutro">Vigente</span>
                      </>
                    )}
                  </b>
                  <small>Inspector: {inspection.inspector.full_name}</small>
                  {inspection.notes && <p className="historial__obs">{inspection.notes}</p>}
                </li>
              ))}
            </ol>
          ) : (
            <p className="caja__nota">Sin registros de inspecciones.</p>
          )}
        </section>
      </div>

      <InspectionDialog
        buildingId={building.id}
        open={inspecting}
        reinspection={reinspection}
        onClose={() => setInspecting(false)}
        onSaved={handleInspectionSaved}
      />
    </section>
  );
}

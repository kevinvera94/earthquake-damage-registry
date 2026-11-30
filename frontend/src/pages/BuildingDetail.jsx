// Ficha de la edificación (RF-04-03, RF-02-05) y registro de inspecciones (RF-02-04). Estructura
// del mockup (`pintarFicha`): datos, cobertura, sticker vigente e historial. Las personas las
// agrega T-12.
import { useCallback, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import ExportBuildingPdf from '../components/ExportBuildingPdf';
import InspectionDialog from '../components/InspectionDialog';
import PeopleSection from '../components/PeopleSection';
import StickerBadge from '../components/StickerBadge';
import { useAsync } from '../hooks/useAsync';
import { getBuilding } from '../lib/api/buildings';
import { COMUNAS, SECTORS, labelOf } from '../lib/catalogs';
import { formatDateTime } from '../lib/format';
import { currentInspectionId } from '../lib/validation';

const NOT_FOUND = 404;
const yesNo = (value) => (value ? 'Sí' : 'No');

const SAVED = 'Inspección registrada.';
const SAVED_CURRENT = 'Inspección registrada. Ahora es el sticker vigente.';
const SAVED_HISTORY =
  'Inspección registrada en el historial. El sticker vigente no cambia porque hay una ' +
  'inspección más reciente.';
const SAVED_NOT_RELOADED =
  'Inspección registrada, pero no fue posible actualizar la ficha. Recargue la página antes de ' +
  'registrar otra.';

export default function BuildingDetail() {
  const { id } = useParams();
  const loadBuilding = useCallback(() => getBuilding(id), [id]);
  const { data, error, loading, run: reload } = useAsync(loadBuilding);
  // Al pasar a otra edificación no se muestran los datos de la anterior mientras carga
  const building = data?.id === id ? data : null;

  const [inspecting, setInspecting] = useState(false);
  const [notice, setNotice] = useState('');
  const [noticeFor, setNoticeFor] = useState(id);
  if (noticeFor !== id) {
    setNoticeFor(id);
    setNotice('');
  }

  function openInspection() {
    setNotice('');
    setInspecting(true);
  }

  async function handleInspectionSaved(saved) {
    setInspecting(false);
    // Primero se confirma el guardado: las inspecciones no se borran, y sin este aviso un fallo
    // de la recarga haría pensar que no quedó y llevaría a registrarla dos veces
    setNotice(SAVED);
    // RF-02-04 CA-3: la ficha se recarga con el sticker vigente y el historial. Una inspección
    // con fecha anterior a la última solo entra al historial (RN-02)
    try {
      const updated = await reload();
      setNotice(currentInspectionId(updated) === saved.id ? SAVED_CURRENT : SAVED_HISTORY);
    } catch {
      setNotice(SAVED_NOT_RELOADED);
    }
  }

  if ((loading || !error) && !building) {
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
  const currentId = currentInspectionId(building);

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
          <button className="btn btn--secundario" type="button" onClick={openInspection}>
            {reinspection ? 'Registrar reinspección' : 'Registrar inspección'}
          </button>
          <ExportBuildingPdf key={building.id} building={building} />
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

        <PeopleSection
          key={building.id}
          buildingId={building.id}
          people={building.people}
          onChange={reload}
        />

        <section className="caja ancho" aria-labelledby="t-hist">
          <h2 id="t-hist">Historial de inspecciones ({inspections.length})</h2>
          {/* RF-02-05 CA-3: el backend las envía de la más reciente a la más antigua */}
          {reinspection ? (
            <ol className="historial">
              {inspections.map((inspection) => (
                <li key={inspection.id}>
                  <b>
                    {formatDateTime(inspection.inspected_at)}{' '}
                    <StickerBadge sticker={inspection.sticker} />
                    {/* RF-02-05 CA-1: la del sticker vigente, también si hay fechas empatadas */}
                    {inspection.id === currentId && (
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

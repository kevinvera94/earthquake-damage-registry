// Consulta de edificaciones con filtros combinables (RF-04-01, RF-04-02). Estructura del mockup
// (`#filtros`, `pintarConsulta`). La URL es la fuente de verdad de los filtros y la página: la
// consulta se puede compartir y recargar (T-15).
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import StickerBadge from '../components/StickerBadge';
import { useAsync } from '../hooks/useAsync';
import { searchBuildings } from '../lib/api/buildings';
import {
  AGE_RANGES,
  COMUNAS,
  NO_STICKER,
  POPULATION_TYPES,
  SECTORS,
  SPECIAL_CONDITIONS,
  STICKERS,
  TENURES,
  labelOf,
} from '../lib/catalogs';
import {
  hasActiveFilters,
  pageNumbers,
  parseSearch,
  toApiQuery,
  toSearch,
  totalPages,
  validateFilters,
} from '../lib/filters';
import { formatDate, formatNumber } from '../lib/format';

// Espera tras la última tecla antes de consultar, para no pedir una página por letra
const DEBOUNCE_MS = 300;

// Sí / No / Indiferente (RF-04-01): vacío = sin filtro
const YES_NO_OPTIONS = [
  { value: '', label: 'Indiferente' },
  { value: 'true', label: 'Sí' },
  { value: 'false', label: 'No' },
];
const COVERAGE_FILTERS = [
  { name: 'is_insured', label: 'Asegurada' },
  { name: 'has_mortgage', label: 'Con hipoteca' },
  { name: 'has_leasing', label: 'Con leasing' },
];
const STICKER_OPTIONS = [...STICKERS, NO_STICKER];
// Filtros que van en "Más filtros"; si alguno está activo, la sección arranca abierta
const MORE_FILTERS = [
  'is_insured',
  'has_mortgage',
  'has_leasing',
  'tenure',
  'age_range',
  'special_condition',
  'population_type',
];

export default function Buildings() {
  const [searchParams, setSearchParams] = useSearchParams();
  const search = searchParams.toString();
  const { filters, page } = useMemo(() => parseSearch(search), [search]);
  const filtersError = validateFilters(filters);
  const filtered = hasActiveFilters(filters);

  const fetchPage = useCallback((query) => searchBuildings(query), []);
  const { data, error, loading, run } = useAsync(fetchPage, { immediate: false });

  // Cada cambio de la URL consulta de nuevo; useAsync descarta las respuestas viejas
  useEffect(() => {
    if (filtersError) return undefined;
    const timer = setTimeout(() => run(toApiQuery(filters, page)).catch(() => {}), DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [filters, page, filtersError, run]);

  const [moreOpen, setMoreOpen] = useState(() => MORE_FILTERS.some((key) => filters[key]));

  // Un filtro nuevo vuelve a la página 1; `replace` evita una entrada de historial por tecla
  const setFilter = (name, value) =>
    setSearchParams(toSearch({ ...filters, [name]: value }, 1), { replace: true });

  const toggleSticker = (value, checked) =>
    setFilter(
      'sticker',
      checked ? [...filters.sticker, value] : filters.sticker.filter((s) => s !== value),
    );

  const goToPage = (n) => setSearchParams(toSearch(filters, n));
  const clearFilters = () => setSearchParams('');

  const textProps = (name) => ({
    id: `f-${name}`,
    value: filters[name],
    onChange: (event) => setFilter(name, event.target.value),
  });

  function select(name, label, options, emptyLabel) {
    return (
      <div className="campo" key={name}>
        <label htmlFor={`f-${name}`}>{label}</label>
        <select {...textProps(name)}>
          {emptyLabel && <option value="">{emptyLabel}</option>}
          {options.map((option) => (
            <option key={option.value} value={String(option.value)}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
    );
  }

  const total = data?.total ?? 0;
  const items = data?.items ?? [];
  const pages = totalPages(total);
  const first = (page - 1) * (data?.page_size ?? 0) + 1;

  let summary = 'Buscando…';
  if (filtersError) summary = '';
  else if (data && total === 0) summary = 'Ninguna edificación cumple todos los filtros.';
  else if (data && items.length === 0)
    summary = `${formatNumber(total)} edificaciones encontradas.`;
  else if (data) {
    summary =
      `${formatNumber(total)} edificaciones encontradas. ` +
      `Mostrando ${formatNumber(first)} a ${formatNumber(first + items.length - 1)}.`;
  }

  return (
    <section className="wrap mt">
      <div className="app-cab">
        <h1>Edificaciones</h1>
        <Link className="btn btn--primario" to="/app/edificaciones/nueva">
          Registrar edificación
        </Link>
      </div>

      <form
        className="filtros"
        aria-label="Filtros"
        onSubmit={(event) => event.preventDefault()}
        noValidate
      >
        <div className="filtros__fila">
          <div className="campo">
            <label htmlFor="f-cadastral_code">Código catastral</label>
            <input
              {...textProps('cadastral_code')}
              type="search"
              inputMode="numeric"
              placeholder="Contiene…"
            />
          </div>
          {select('comuna', 'Comuna', COMUNAS, 'Todas')}
          <div className="campo">
            <label htmlFor="f-neighborhood">Barrio</label>
            <input {...textProps('neighborhood')} type="search" placeholder="Contiene…" />
          </div>
          {select('sector', 'Sector / uso', SECTORS, 'Todos')}
        </div>

        <div className="filtros__fila">
          <fieldset className="grupo grupo--linea">
            <legend>Sticker vigente</legend>
            {STICKER_OPTIONS.map((sticker) => (
              <label className="check" key={sticker.value}>
                <input
                  type="checkbox"
                  value={sticker.value}
                  checked={filters.sticker.includes(sticker.value)}
                  onChange={(event) => toggleSticker(sticker.value, event.target.checked)}
                />{' '}
                {sticker.label}
              </label>
            ))}
          </fieldset>
          <div className="campo">
            <label htmlFor="f-inspected_from">Última inspección desde</label>
            <input {...textProps('inspected_from')} type="date" />
          </div>
          <div className="campo">
            <label htmlFor="f-inspected_to">Última inspección hasta</label>
            <input
              {...textProps('inspected_to')}
              type="date"
              aria-invalid={filtersError ? 'true' : undefined}
              aria-describedby={filtersError ? 'f-fechas-error' : undefined}
            />
            {filtersError && (
              <p className="campo__error" id="f-fechas-error">
                {filtersError}
              </p>
            )}
          </div>
        </div>

        <details
          className="filtros__mas"
          open={moreOpen}
          onToggle={(event) => setMoreOpen(event.currentTarget.open)}
        >
          <summary>Más filtros: cobertura y personas</summary>
          <div className="filtros__fila">
            {COVERAGE_FILTERS.map(({ name, label }) =>
              select(name, label, YES_NO_OPTIONS.slice(1), YES_NO_OPTIONS[0].label),
            )}
          </div>
          <p className="campo__ayuda">
            Filtros de personas: la edificación aparece si una misma persona cumple todos los que
            elija.
          </p>
          <div className="filtros__fila">
            {select('tenure', 'Vínculo', TENURES, 'Todos')}
            {select('age_range', 'Rango etario', AGE_RANGES, 'Todos')}
            {select('special_condition', 'Condición especial', SPECIAL_CONDITIONS, 'Todas')}
            {select('population_type', 'Tipo de población', POPULATION_TYPES, 'Todas')}
          </div>
        </details>

        <div className="filtros__pie">
          <p className="resultado" aria-live="polite">
            {summary}
          </p>
          <button
            className="btn btn--fantasma btn--chico"
            type="button"
            onClick={clearFilters}
            disabled={!filtered && page === 1}
          >
            Limpiar filtros
          </button>
        </div>
      </form>

      {error && (
        <p className="aviso aviso--error" role="alert">
          {error.detail}
        </p>
      )}

      <div className="tabla-envoltura">
        <table className="tabla tabla--datos" aria-busy={loading ? 'true' : undefined}>
          <caption className="sr">
            Resultados de la consulta de edificaciones, ordenados por la última inspección más
            reciente
          </caption>
          <thead>
            <tr>
              <th scope="col">Código catastral</th>
              <th scope="col">Dirección</th>
              <th scope="col">Comuna y barrio</th>
              <th scope="col">Sector</th>
              <th scope="col">Sticker</th>
              <th scope="col">Última inspección</th>
              <th scope="col" className="num">
                Personas
              </th>
              <th scope="col">
                <span className="sr">Acciones</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>
                  <Link to={`/app/edificaciones/${item.id}`}>{item.cadastral_code}</Link>
                </td>
                <td>
                  <strong>{item.address}</strong>
                </td>
                <td>
                  {labelOf(COMUNAS, item.comuna)}
                  <br />
                  <small>{item.neighborhood}</small>
                </td>
                <td>{labelOf(SECTORS, item.sector)}</td>
                <td>
                  <StickerBadge sticker={item.current_sticker} />
                </td>
                <td>{item.last_inspection_at ? formatDate(item.last_inspection_at) : '—'}</td>
                <td className="num">{formatNumber(item.people_count)}</td>
                <td>
                  <Link
                    className="btn btn--fantasma btn--chico"
                    to={`/app/edificaciones/${item.id}`}
                    aria-label={`Ver ficha de ${item.address}`}
                  >
                    Ver ficha
                  </Link>
                </td>
              </tr>
            ))}
            {data && items.length === 0 && (
              <tr className="vacio">
                <td colSpan={8}>
                  {total === 0 && filtered ? (
                    <>
                      Ninguna edificación cumple todos los filtros. Quite alguno o use{' '}
                      <strong>Limpiar filtros</strong>.
                    </>
                  ) : total === 0 ? (
                    'Todavía no hay edificaciones registradas.'
                  ) : (
                    'Esta página no tiene resultados.'
                  )}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {data && pages > 1 && (
        <nav className="paginas" aria-label="Páginas de resultados">
          <button
            type="button"
            onClick={() => goToPage(page - 1)}
            disabled={page <= 1}
            aria-label="Página anterior"
          >
            ‹
          </button>
          {pageNumbers(Math.min(page, pages), pages).map((n, i) =>
            n === null ? (
              <span key={`salto-${i}`} aria-hidden="true">
                …
              </span>
            ) : (
              <button
                key={n}
                type="button"
                onClick={() => goToPage(n)}
                aria-current={n === page ? 'page' : undefined}
                aria-label={`Página ${n}`}
              >
                {n}
              </button>
            ),
          )}
          <button
            type="button"
            onClick={() => goToPage(page + 1)}
            disabled={page >= pages}
            aria-label="Página siguiente"
          >
            ›
          </button>
        </nav>
      )}
    </section>
  );
}

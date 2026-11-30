// Consulta de edificaciones con filtros combinables (RF-04-01, RF-04-02). Estructura del mockup
// (`#filtros`, `pintarConsulta`). La URL es la fuente de verdad de los filtros y la página: la
// consulta se puede compartir y recargar (T-15).
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import StickerBadge from '../components/StickerBadge';
import { useAsync } from '../hooks/useAsync';
import { searchBuildings } from '../lib/api/buildings';
import { buildQuery } from '../lib/api/client';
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
  MAX_TEXT_LENGTH,
  hasActiveFilters,
  pageNumbers,
  parseSearch,
  toApiQuery,
  toSearch,
  totalPages,
} from '../lib/filters';
import { formatDate, formatNumber } from '../lib/format';
import { validateDateRange } from '../lib/validation';

// Los textos esperan a que se deje de escribir antes de ir a la URL (y a la API); los selects,
// las casillas y la paginación consultan de inmediato
const DEBOUNCE_MS = 300;

// Sí / No / Indiferente (RF-04-01): vacío = sin filtro
const YES_NO_OPTIONS = [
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

const textOf = (filters) => ({
  cadastral_code: filters.cadastral_code,
  neighborhood: filters.neighborhood,
});
const sameText = (a, b) =>
  a?.cadastral_code === b?.cadastral_code && a?.neighborhood === b?.neighborhood;

export default function Buildings() {
  const [searchParams, setSearchParams] = useSearchParams();
  const search = searchParams.toString();
  const { filters, page } = useMemo(() => parseSearch(search), [search]);
  const dateError = validateDateRange(filters.inspected_from, filters.inspected_to);
  const filtered = hasActiveFilters(filters);
  const query = useMemo(() => toApiQuery(filters, page), [filters, page]);
  const queryKey = buildQuery(query);

  // Cada respuesta lleva la clave de su consulta: si no coincide con la URL, es de una anterior
  const fetchPage = useCallback(
    async (apiQuery) => ({ ...(await searchBuildings(apiQuery)), key: buildQuery(apiQuery) }),
    [],
  );
  const { data, error, run } = useAsync(fetchPage, { immediate: false });
  const stale = !data || data.key !== queryKey;

  // Cada cambio de la URL consulta de nuevo; useAsync descarta las respuestas fuera de orden
  useEffect(() => {
    if (!dateError) run(query).catch(() => {});
  }, [query, dateError, run]);

  // --- Textos: borrador local inmediato (el cursor no salta) y URL con espera ---------------
  const urlText = textOf(filters);
  const [draft, setDraft] = useState(urlText);
  const [syncedText, setSyncedText] = useState(urlText);
  const [writtenText, setWrittenText] = useState(null);
  if (!sameText(urlText, syncedText)) {
    setSyncedText(urlText);
    // Solo un cambio externo de la URL (atrás/adelante, "Limpiar filtros", un enlace) reemplaza
    // el borrador; el que escribimos nosotros no, para no perder lo tecleado mientras tanto
    if (!sameText(urlText, writtenText)) setDraft(urlText);
  }

  // Un filtro nuevo vuelve a la página 1; `replace` evita una entrada de historial por cambio
  const writeFilters = useCallback(
    (next) => {
      setWrittenText(textOf(next));
      setSearchParams(toSearch(next, 1), { replace: true });
    },
    [setSearchParams],
  );

  useEffect(() => {
    if (sameText(draft, textOf(filters))) return undefined;
    const timer = setTimeout(() => writeFilters({ ...filters, ...draft }), DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [draft, filters, writeFilters]);

  const setFilter = (name, value) => writeFilters({ ...filters, ...draft, [name]: value });

  const toggleSticker = (value, checked) =>
    setFilter(
      'sticker',
      checked ? [...filters.sticker, value] : filters.sticker.filter((s) => s !== value),
    );

  // --- Paginación ----------------------------------------------------------------------------
  const total = data?.total ?? 0;
  const pages = totalPages(total);
  const goToPage = (n) => setSearchParams(toSearch(filters, n));

  // Una página más allá del final (enlace viejo, URL editada) se lleva a la última
  useEffect(() => {
    if (!stale && page > pages) setSearchParams(toSearch(filters, pages), { replace: true });
  }, [stale, page, pages, filters, setSearchParams]);

  const clearFilters = () => setSearchParams('');

  // --- Resultados ----------------------------------------------------------------------------
  // Con un error (fechas al revés o de la API) no se muestran resultados de otra consulta
  const showResults = Boolean(data) && !dateError && !error;
  const items = showResults ? data.items : [];
  const first = data ? (data.page - 1) * data.page_size + 1 : 0;

  let summary = '';
  if (showResults && stale) summary = 'Buscando…';
  else if (!showResults && !dateError && !error) summary = 'Buscando…';
  else if (showResults && total === 0) summary = 'Ninguna edificación cumple todos los filtros.';
  else if (showResults && items.length > 0) {
    summary =
      `${formatNumber(total)} edificaciones encontradas. ` +
      `Mostrando ${formatNumber(first)} a ${formatNumber(first + items.length - 1)}.`;
  }

  const [moreOpen, setMoreOpen] = useState(() => MORE_FILTERS.some((key) => filters[key]));

  const textProps = (name) => ({
    id: `f-${name}`,
    type: 'search',
    maxLength: MAX_TEXT_LENGTH,
    placeholder: 'Contiene…',
    value: draft[name],
    onChange: (event) => {
      const { value } = event.target;
      setDraft((prev) => ({ ...prev, [name]: value }));
    },
  });

  function select(name, label, options, emptyLabel) {
    return (
      <div className="campo" key={name}>
        <label htmlFor={`f-${name}`}>{label}</label>
        <select
          id={`f-${name}`}
          value={filters[name]}
          onChange={(event) => setFilter(name, event.target.value)}
        >
          <option value="">{emptyLabel}</option>
          {options.map((option) => (
            <option key={option.value} value={String(option.value)}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
    );
  }

  function dateInput(name, extra = {}) {
    return (
      <input
        id={`f-${name}`}
        type="date"
        value={filters[name]}
        onChange={(event) => setFilter(name, event.target.value)}
        {...extra}
      />
    );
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
            <input {...textProps('cadastral_code')} inputMode="numeric" />
          </div>
          {select('comuna', 'Comuna', COMUNAS, 'Todas')}
          <div className="campo">
            <label htmlFor="f-neighborhood">Barrio</label>
            <input {...textProps('neighborhood')} />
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
            {dateInput('inspected_from')}
          </div>
          <div className="campo">
            <label htmlFor="f-inspected_to">Última inspección hasta</label>
            {dateInput('inspected_to', {
              'aria-invalid': dateError ? 'true' : undefined,
              'aria-describedby': dateError ? 'f-fechas-error' : undefined,
            })}
            {dateError && (
              <p className="campo__error" id="f-fechas-error">
                {dateError}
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
              select(name, label, YES_NO_OPTIONS, 'Indiferente'),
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
            disabled={!search}
          >
            Limpiar filtros
          </button>
        </div>
      </form>

      {error && !dateError && (
        <p className="aviso aviso--error" role="alert">
          {error.detail}
        </p>
      )}

      {showResults && (
        <div className="tabla-envoltura">
          <table className="tabla tabla--datos" aria-busy={stale ? 'true' : undefined}>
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
              {!stale && total === 0 && (
                <tr className="vacio">
                  <td colSpan={8}>
                    {filtered ? (
                      <>
                        Ninguna edificación cumple todos los filtros. Quite alguno o use{' '}
                        <strong>Limpiar filtros</strong>.
                      </>
                    ) : (
                      'Todavía no hay edificaciones registradas.'
                    )}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {showResults && pages > 1 && (
        <nav className="paginas" aria-label="Páginas de resultados">
          <button
            type="button"
            onClick={() => goToPage(Math.min(page, pages) - 1)}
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

// Área pública: estado general (MOD-05, ruta /). Estructura del mockup (`data-vista="inicio"`).
// Solo muestra cifras agregadas (RN-09): la API no envía datos de personas ni de edificaciones.
import PublicHeader from '../components/PublicHeader';
import ServerWakeNotice from '../components/ServerWakeNotice';
import { useAsync } from '../hooks/useAsync';
import { getPublicStats } from '../lib/api/public';
import { formatDateTime, formatNumber } from '../lib/format';
import { ageRangeBars, comunaRows, formatPercent, stickerCounts } from '../lib/stats';

// Las clases de global.css (portadas del mockup) usan los nombres en español
const CSS_MODIFIER = { red: 'rojo', yellow: 'amarillo', green: 'verde' };

export default function Public() {
  const { data: stats, error, loading, run } = useAsync(getPublicStats);

  return (
    <>
      <PublicHeader />
      <section aria-labelledby="t-inicio">
        <div className="portada">
          <div className="wrap">
            {stats?.last_updated_at && (
              <p className="portada__fecha">
                Última actualización: {formatDateTime(stats.last_updated_at)}
              </p>
            )}
            <h1 id="t-inicio">Estado de las edificaciones inspeccionadas tras el sismo</h1>
            <p className="portada__intro">
              Cifras consolidadas de las inspecciones en Cali. Esta página solo muestra totales: no
              publica direcciones, códigos catastrales ni datos de personas.
            </p>
            {loading && <ServerWakeNotice />}
            {loading && !stats && (
              <p className="aviso aviso--info" role="status">
                Cargando cifras…
              </p>
            )}
            {error && (
              <div className="aviso aviso--error" role="alert">
                <p>No se pudieron cargar las cifras. {error.message}</p>
                <button
                  className="btn btn--secundario btn--chico"
                  type="button"
                  onClick={() => run().catch(() => {})}
                >
                  Reintentar
                </button>
              </div>
            )}
            {stats && <Total stats={stats} />}
          </div>
        </div>
        {stats && <Details stats={stats} />}
      </section>
    </>
  );
}

/** Total de inspeccionadas con la barra proporcional por color (RF-05-01 CA-1). */
function Total({ stats }) {
  const total = stats.total_inspected;
  const colors = stickerCounts(stats);
  return (
    <div className="total" aria-describedby="leyenda-barra">
      <p className="total__num">
        <span>{formatNumber(total)}</span> edificaciones inspeccionadas
      </p>
      {total > 0 && (
        <div
          className="barra"
          role="img"
          aria-label={colors.map((c) => `${c.label}: ${formatNumber(c.count)}`).join(', ')}
        >
          {colors.map((c) => (
            <span
              key={c.value}
              className={`barra__seg barra__seg--${CSS_MODIFIER[c.value]}`}
              style={{ flex: c.count }}
            >
              {formatPercent(c.count, total)}
            </span>
          ))}
        </div>
      )}
      <ul className="leyenda" id="leyenda-barra">
        {colors.map((c) => (
          <li key={c.value}>
            <span className={`punto punto--${CSS_MODIFIER[c.value]}`} />
            {c.label}, {c.title.toLowerCase()}: <strong>{formatNumber(c.count)}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Tarjetas por sticker, tabla por comuna y personas por rango etario (RF-05-01 CA-1 a CA-3). */
function Details({ stats }) {
  const total = stats.total_inspected;
  const rows = comunaRows(stats);
  return (
    <>
      <div className="wrap bloque">
        <h2>Stickers vigentes</h2>
        <div className="stickers">
          {stickerCounts(stats).map((c) => (
            <article key={c.value} className={`sticker sticker--${CSS_MODIFIER[c.value]}`}>
              <div className="sticker__banda">{c.title}</div>
              <div className="sticker__cuerpo">
                <p className="sticker__num">{formatNumber(c.count)}</p>
                <p className="sticker__pct">
                  {formatPercent(c.count, total)} de las edificaciones inspeccionadas
                </p>
                <p className="sticker__texto">{c.description}</p>
              </div>
            </article>
          ))}
        </div>
      </div>

      <div className="wrap bloque bloque--dos">
        <div>
          <h2>Edificaciones por comuna</h2>
          {rows.length === 0 ? (
            <p>Aún no hay edificaciones inspeccionadas.</p>
          ) : (
            <div className="tabla-envoltura">
              <table className="tabla">
                <caption className="sr">
                  Edificaciones inspeccionadas por comuna y color de sticker vigente
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Comuna</th>
                    <th scope="col" className="num">
                      Rojo
                    </th>
                    <th scope="col" className="num">
                      Amarillo
                    </th>
                    <th scope="col" className="num">
                      Verde
                    </th>
                    <th scope="col" className="num">
                      Total
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.comuna}>
                      <th scope="row">{row.label}</th>
                      <td className="num">{formatNumber(row.red)}</td>
                      <td className="num">{formatNumber(row.yellow)}</td>
                      <td className="num">{formatNumber(row.green)}</td>
                      <td className="num">
                        <strong>{formatNumber(row.total)}</strong>
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <th scope="row">Total</th>
                    <td className="num">{formatNumber(stats.by_sticker.red)}</td>
                    <td className="num">{formatNumber(stats.by_sticker.yellow)}</td>
                    <td className="num">{formatNumber(stats.by_sticker.green)}</td>
                    <td className="num">{formatNumber(total)}</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          )}
        </div>
        <div>
          <h2>Personas registradas por rango de edad</h2>
          <div className="barras-h">
            {ageRangeBars(stats).map((bar) => (
              <div key={bar.value} className="barra-h">
                <span>{bar.label}</span>
                <span className="barra-h__pista" aria-hidden="true">
                  <span className="barra-h__relleno" style={{ width: `${bar.width}%` }} />
                </span>
                <span className="barra-h__valor">{formatNumber(bar.count)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

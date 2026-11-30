import { useState } from 'react';
import { getBuildingPdf } from '../lib/api/buildings';
import { toDateTimeInput } from '../lib/format';

export default function ExportBuildingPdf({ building }) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState('');

  async function downloadPdf() {
    setDownloading(true);
    setError('');
    try {
      const pdf = await getBuildingPdf(building.id);
      const date = toDateTimeInput().slice(0, 10).replaceAll('-', '');
      const code = building.cadastral_code.replace(/[^A-Za-z0-9-]/g, '');
      const url = URL.createObjectURL(pdf);
      const link = document.createElement('a');
      link.href = url;
      link.download = `edificacion-${code}-${date}.pdf`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) {
      setError(failure.detail ?? 'No fue posible descargar el PDF. Intenta de nuevo.');
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div>
      <button
        className="btn btn--fantasma"
        type="button"
        onClick={downloadPdf}
        disabled={downloading}
      >
        {downloading ? 'Descargando PDF…' : 'Exportar PDF'}
      </button>
      {error && (
        <p className="aviso aviso--error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

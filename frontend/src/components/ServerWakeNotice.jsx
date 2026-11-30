// Aviso "Despertando el servidor…" mientras Render arranca (INFRA §6).
import { useServerWake } from '../hooks/useServerWake';

export default function ServerWakeNotice() {
  const waking = useServerWake();
  if (!waking) return null;
  return (
    <p className="aviso aviso--info" role="status">
      Despertando el servidor… La primera carga puede tardar hasta un minuto.
    </p>
  );
}

// INFRA §6: Render se duerme tras 15 min sin tráfico y tarda ≈ 1 min en despertar. Si
// `/api/health` no responde en `delay` ms, `waking` pasa a true hasta que responda.
import { useEffect, useState } from 'react';
import { getHealth } from '../lib/api/health';

export function useServerWake(delay = 2500) {
  const [waking, setWaking] = useState(false);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      if (active) setWaking(true);
    }, delay);
    getHealth()
      .catch(() => {})
      .finally(() => {
        clearTimeout(timer);
        if (active) setWaking(false);
      });
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [delay]);

  return waking;
}

import { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';

export function useCorridorStream(enabled) {
  const [liveData, setLiveData] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [delayHistory, setDelayHistory] = useState([]);
  const wsRef = useRef(null);

  useEffect(() => {
    if (!enabled) return;

    let cancelled = false;
    api.getState().then((d) => {
      if (!cancelled) setLiveData(d);
    }).catch(() => {});

    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsBase = import.meta.env.VITE_WS_URL || `${proto}//${window.location.host}`;
    let reconnectTimer = null;

    function connect() {
      if (cancelled) return;
      const ws = new WebSocket(`${wsBase}/ws/live`);
      wsRef.current = ws;

      ws.onopen = () => {
        if (!cancelled) setWsConnected(true);
      };

      ws.onmessage = (ev) => {
        if (cancelled) return;
        try {
          const parsed = JSON.parse(ev.data);
          setLiveData(parsed);
          setDelayHistory((prev) => {
            const point = {
              t: `${Math.round(parsed.sim_time)}s`,
              density: Math.round((parsed.kpis?.avg_traffic_density || 0) * 100),
              wait: parsed.kpis?.avg_wait_time_sec || 0,
              saved: parsed.kpis?.estimated_delay_saved_sec || 0,
            };
            const next = [...prev, point];
            return next.length > 35 ? next.slice(next.length - 35) : next;
          });
        } catch {
          // ignore malformed frame
        }
      };

      ws.onclose = () => {
        if (!cancelled) {
          setWsConnected(false);
          reconnectTimer = setTimeout(connect, 2000);
        }
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (wsRef.current) wsRef.current.close();
    };
  }, [enabled]);

  return { liveData, wsConnected, delayHistory };
}

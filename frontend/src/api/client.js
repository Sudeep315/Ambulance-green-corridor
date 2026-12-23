const API_BASE = import.meta.env.VITE_API_URL || '';

export function getAuthToken() {
  return localStorage.getItem('sc_token') || '';
}

export function setAuthToken(token) {
  if (token) {
    localStorage.setItem('sc_token', token);
  } else {
    localStorage.removeItem('sc_token');
  }
}

export async function apiRequest(path, options = {}) {
  const token = getAuthToken();
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const errText = await res.text();
    let detail = errText;
    try {
      detail = JSON.parse(errText).detail || errText;
    } catch {
      // ignore
    }
    throw new Error(detail || `HTTP ${res.status}`);
  }

  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return res.json();
  }
  return res;
}

export const api = {
  login: (username, password) =>
    apiRequest('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  me: () => apiRequest('/api/auth/me'),
  getState: () => apiRequest('/api/simulation/state'),
  simStart: () => apiRequest('/api/simulation/start', { method: 'POST' }),
  simPause: () => apiRequest('/api/simulation/pause', { method: 'POST' }),
  simStop: () => apiRequest('/api/simulation/stop', { method: 'POST' }),
  simReset: () => apiRequest('/api/simulation/reset', { method: 'POST' }),
  simConfig: (cfg) =>
    apiRequest('/api/simulation/config', { method: 'POST', body: JSON.stringify(cfg) }),
  dispatchAmbulance: (payload) =>
    apiRequest('/api/simulation/dispatch-ambulance', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  dispatchConflict: () =>
    apiRequest('/api/simulation/dispatch-conflict', { method: 'POST' }),
  getReplay: (limit = 120) => apiRequest(`/api/simulation/replay?limit=${limit}`),
  runDemoDetection: (mode, junctionCode = 'J1', triggerCorridor = true, simulateSiren = true) =>
    apiRequest(
      `/api/detection/run-demo?mode=${encodeURIComponent(mode)}&junction_code=${junctionCode}&trigger_corridor=${triggerCorridor}&simulate_siren=${simulateSiren}`,
      { method: 'POST' }
    ),
  analyzeImage: (file, junctionCode = 'J1', triggerCorridor = true, simulateSiren = false) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('junction_code', junctionCode);
    fd.append('trigger_corridor', String(triggerCorridor));
    fd.append('simulate_siren', String(simulateSiren));
    return apiRequest('/api/detection/analyze-image', { method: 'POST', body: fd });
  },
  analyzeVideo: (file, junctionCode = 'J1', triggerCorridor = true) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('junction_code', junctionCode);
    fd.append('trigger_corridor', String(triggerCorridor));
    return apiRequest('/api/detection/analyze-video', { method: 'POST', body: fd });
  },
  updateDetectionConfig: (cfg) =>
    apiRequest('/api/detection/config', { method: 'POST', body: JSON.stringify(cfg) }),
  overrideJunction: (code, phase) =>
    apiRequest(`/api/junctions/${code}/override`, {
      method: 'POST',
      body: JSON.stringify({ phase }),
    }),
  preemptJunction: (code) =>
    apiRequest(`/api/junctions/${code}/preempt`, { method: 'POST' }),
  killBroker: () => apiRequest('/api/network/fault/kill-broker', { method: 'POST' }),
  restoreBroker: () => apiRequest('/api/network/fault/restore-broker', { method: 'POST' }),
  killNode: (junction_code) =>
    apiRequest('/api/network/fault/kill-node', {
      method: 'POST',
      body: JSON.stringify({ junction_code }),
    }),
  restoreNode: (junction_code) =>
    apiRequest('/api/network/fault/restore-node', {
      method: 'POST',
      body: JSON.stringify({ junction_code }),
    }),
  getAnalytics: () => apiRequest('/api/analytics/summary'),
  getHistory: () => apiRequest('/api/history/events'),
  getHealth: () => apiRequest('/api/health'),
};

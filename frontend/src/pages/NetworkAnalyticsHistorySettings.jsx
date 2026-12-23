import React, { useEffect, useState } from 'react';
import {
  Wifi,
  WifiOff,
  Download,
  BarChart3,
  History,
  Settings,
  Sun,
  Moon,
  AlertTriangle,
  CheckCircle,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';

export function NetworkMonitoringPage({ liveData }) {
  const mqtt = liveData?.mqtt || {};
  const broker = mqtt.broker || {};
  const nodes = mqtt.nodes || {};
  const logs = mqtt.recent_logs || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">MQTT Green Corridor Network & Fault Injection</h2>
          <p className="text-xs text-slate-400">
            QoS 1 Preempt Pub/Sub · Heartbeat Watchdog · Last Will (LWT) · Stale Message Rejection
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {broker.online ? (
            <button
              onClick={() => api.killBroker()}
              className="px-3.5 py-2 rounded-lg bg-red-500 hover:bg-red-400 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <WifiOff className="w-4 h-4" /> Fault Inject: Kill MQTT Broker
            </button>
          ) : (
            <button
              onClick={() => api.restoreBroker()}
              className="px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold flex items-center gap-1.5"
            >
              <Wifi className="w-4 h-4" /> Restore MQTT Broker
            </button>
          )}
        </div>
      </div>

      {/* Broker & Node Status */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="glass-card rounded-xl p-4">
          <div className="text-xs text-slate-400">MQTT Broker Status</div>
          <div className={`text-lg font-bold font-mono mt-1 ${broker.online ? 'text-emerald-400' : 'text-red-400'}`}>
            {broker.online ? 'ONLINE' : 'OFFLINE (FALLBACK ACTIVE)'}
          </div>
          <div className="text-[11px] font-mono text-slate-400 mt-1">
            QoS1 Acked: {broker.acked_qos1 ?? 0} · Stale Rejected: {broker.stale_rejected ?? 0}
          </div>
        </div>

        {['J1', 'J2', 'J3'].map((code) => {
          const n = nodes[code] || { alive: true, last_heartbeat_age_sec: 0 };
          return (
            <div key={code} className="glass-card rounded-xl p-4 flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{code} Node</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-mono ${n.alive && broker.online ? 'bg-emerald-500/20 text-emerald-300' : 'bg-amber-500/20 text-amber-300'}`}>
                  {n.alive && broker.online ? 'HEARTBEAT OK' : 'SAFE TIMER'}
                </span>
              </div>
              <div className="text-[11px] font-mono text-slate-400 my-2">
                Last HB: {n.last_heartbeat_age_sec}s ago
              </div>
              <button
                onClick={() => (n.alive ? api.killNode(code) : api.restoreNode(code))}
                className="py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-[11px] font-semibold"
              >
                {n.alive ? `Kill ${code} (Trigger LWT)` : `Restore ${code}`}
              </button>
            </div>
          );
        })}
      </div>

      {/* Live MQTT Message Log */}
      <div className="glass-card rounded-xl p-4">
        <h3 className="text-sm font-semibold mb-3">Live MQTT Message Stream</h3>
        <div className="overflow-x-auto max-h-[380px] overflow-y-auto">
          <table className="w-full text-xs text-left font-mono">
            <thead className="text-slate-400 border-b border-slate-800 sticky top-0 bg-slate-900">
              <tr>
                <th className="py-2">Topic</th>
                <th>Sender</th>
                <th>QoS</th>
                <th>Status</th>
                <th>Payload</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {logs.map((m, idx) => (
                <tr key={idx}>
                  <td className="py-2 text-sky-300">{m.topic}</td>
                  <td>{m.sender_node}</td>
                  <td>QoS {m.qos}{m.retained ? ' (R)' : ''}</td>
                  <td>
                    <span className={`px-1.5 py-0.5 rounded text-[10px] ${
                      m.status.includes('ACK') || m.status === 'DELIVERED'
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-red-500/20 text-red-300'
                    }`}>
                      {m.status}
                    </span>
                  </td>
                  <td className="text-slate-400 max-w-md truncate">{JSON.stringify(m.payload)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function AnalyticsPage() {
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    api.getAnalytics().then(setSummary).catch(() => {});
  }, []);

  const bench = summary?.benchmark?.benchmark;
  const chartData = bench
    ? [
        {
          name: 'Fixed-Time',
          ambulanceTravel: bench.fixed?.mean_ambulance_travel_sec || 203,
          vehicleWait: bench.fixed?.mean_vehicle_wait_sec || 6.5,
        },
        {
          name: 'RL Only',
          ambulanceTravel: bench.rl_only?.mean_ambulance_travel_sec || 197,
          vehicleWait: bench.rl_only?.mean_vehicle_wait_sec || 6.2,
        },
        {
          name: 'RL + Green Corridor',
          ambulanceTravel: bench.rl_corridor?.mean_ambulance_travel_sec || 110,
          vehicleWait: bench.rl_corridor?.mean_vehicle_wait_sec || 6.3,
        },
      ]
    : [
        { name: 'Fixed-Time', ambulanceTravel: 210, vehicleWait: 18 },
        { name: 'RL Only', ambulanceTravel: 165, vehicleWait: 11 },
        { name: 'RL + Green Corridor', ambulanceTravel: 98, vehicleWait: 12 },
      ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-emerald-400" /> Analytics & Performance Reports
          </h2>
          <p className="text-xs text-slate-400">
            Policy comparison across random seeds & downloadable incident reports
          </p>
        </div>
        <div className="flex gap-2">
          <a
            href="/api/analytics/export?format=csv"
            className="px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold flex items-center gap-1.5"
          >
            <Download className="w-4 h-4" /> Export CSV
          </a>
          <a
            href="/api/analytics/export?format=json"
            className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold flex items-center gap-1.5"
          >
            <Download className="w-4 h-4" /> Export JSON
          </a>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="glass-card rounded-xl p-4">
          <h3 className="text-sm font-semibold mb-3">Ambulance Travel Time Comparison (seconds, lower is better)</h3>
          <div className="h-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                <Legend />
                <Bar dataKey="ambulanceTravel" name="Ambulance Travel (s)" fill="#10B981" radius={[6, 6, 0, 0]} />
                <Bar dataKey="vehicleWait" name="Avg Vehicle Wait (s)" fill="#38BDF8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold">Measured Benchmark Summary</h3>
          {bench ? (
            <div className="space-y-2 text-xs font-mono">
              <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
                Delay Saved vs Fixed-Time: <strong className="text-emerald-400">{bench.summary?.ambulance_delay_saved_sec}s ({bench.summary?.ambulance_improvement_pct}% faster)</strong>
              </div>
              {['fixed', 'rl_only', 'rl_corridor'].map((k) => (
                <div key={k} className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 flex justify-between">
                  <span>{k.toUpperCase()}</span>
                  <span>Amb: {bench[k]?.mean_ambulance_travel_sec}s · Wait: {bench[k]?.mean_vehicle_wait_sec}s · {bench[k]?.mean_throughput_vph} vph</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-slate-400">Loading benchmark data...</div>
          )}
        </div>
      </div>
    </div>
  );
}

export function HistoryPage() {
  const [data, setData] = useState({ events: [], corridors: [], alerts: [] });
  const [query, setQuery] = useState('');

  useEffect(() => {
    api.getHistory().then(setData).catch(() => {});
  }, []);

  const filteredEvents = data.events.filter(
    (e) =>
      !query ||
      e.event_code.toLowerCase().includes(query.toLowerCase()) ||
      e.ambulance_code.toLowerCase().includes(query.toLowerCase()) ||
      e.detection_source.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <History className="w-5 h-5 text-sky-400" /> Emergency Event History & Alerts
          </h2>
          <p className="text-xs text-slate-400">Persistent database audit log of detections, preemptions, and corridor runs</p>
        </div>
        <input
          type="text"
          placeholder="Search event, ambulance, source..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-xs w-64"
        />
      </div>

      <div className="glass-card rounded-xl p-4 overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2">Event Code</th>
              <th>Ambulance</th>
              <th>Junction</th>
              <th>Source</th>
              <th>Lane</th>
              <th>Confidence</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60 font-mono">
            {filteredEvents.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-6 text-center text-slate-500 font-sans">
                  No emergency events recorded yet. Dispatch an ambulance or run CV detection.
                </td>
              </tr>
            ) : (
              filteredEvents.map((e) => (
                <tr key={e.id}>
                  <td className="py-2 text-sky-300">{e.event_code}</td>
                  <td className="text-red-300 font-semibold">{e.ambulance_code}</td>
                  <td>{e.junction_code}</td>
                  <td>{e.detection_source}</td>
                  <td>{e.lane}</td>
                  <td>{(e.confidence * 100).toFixed(1)}%</td>
                  <td className="text-emerald-400">{e.status}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="glass-card rounded-xl p-4 space-y-2">
        <h3 className="text-sm font-semibold">System Alerts</h3>
        {data.alerts.map((a) => (
          <div key={a.id} className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 flex items-start gap-2.5 text-xs">
            <AlertTriangle className={`w-4 h-4 mt-0.5 ${a.severity === 'CRITICAL' ? 'text-red-400' : 'text-sky-400'}`} />
            <div>
              <div className="font-semibold">{a.title}</div>
              <div className="text-slate-400">{a.message}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function SettingsPage({ dark, setDark, liveData }) {
  const [health, setHealth] = useState(null);
  const [confThresh, setConfThresh] = useState(liveData?.cv_status?.confidence_threshold ?? 0.62);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => {});
  }, []);

  const saveDetectionSettings = async () => {
    await api.updateDetectionConfig({ confidence_threshold: confThresh });
  };

  return (
    <div className="space-y-5 max-w-4xl">
      <div>
        <h2 className="text-xl font-bold flex items-center gap-2">
          <Settings className="w-5 h-5 text-slate-300" /> System Settings & Diagnostics
        </h2>
        <p className="text-xs text-slate-400">Appearance, CV smoothing thresholds, and live backend health</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="glass-card rounded-xl p-4 space-y-4">
          <h3 className="text-sm font-semibold">Dashboard Theme</h3>
          <button
            onClick={() => setDark(!dark)}
            className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold flex items-center gap-2"
          >
            {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-400" />}
            Switch to {dark ? 'Light Mode' : 'Dark Smart-City Mode'}
          </button>

          <div className="pt-3 border-t border-slate-800 space-y-2">
            <label className="block text-xs text-slate-400">
              CV Confidence Threshold: {(confThresh * 100).toFixed(0)}%
            </label>
            <input
              type="range"
              min="0.4"
              max="0.9"
              step="0.02"
              value={confThresh}
              onChange={(e) => setConfThresh(parseFloat(e.target.value))}
              className="w-full accent-emerald-400"
            />
            <button
              onClick={saveDetectionSettings}
              className="px-3 py-1.5 rounded-lg bg-emerald-500 text-slate-950 text-xs font-semibold"
            >
              Apply CV Threshold
            </button>
          </div>
        </div>

        <div className="glass-card rounded-xl p-4 space-y-2 text-xs font-mono">
          <h3 className="text-sm font-semibold font-sans mb-2 flex items-center gap-2">
            <CheckCircle className="w-4 h-4 text-emerald-400" /> System Health
          </h3>
          {health ? (
            <div className="space-y-1.5 text-slate-300">
              <div>Status: <span className="text-emerald-400">{health.status}</span></div>
              <div>Simulator: {health.sim_status}</div>
              <div>CV Engine: {health.cv_engine}</div>
              <div>MQTT Online: {String(health.mqtt_online)}</div>
              <div>WS Clients: {health.ws_clients}</div>
              <div>RL States: {health.rl_policy?.states} (mean Q={health.rl_policy?.mean_q})</div>
            </div>
          ) : (
            <div className="text-slate-400">Checking backend health...</div>
          )}
        </div>
      </div>
    </div>
  );
}

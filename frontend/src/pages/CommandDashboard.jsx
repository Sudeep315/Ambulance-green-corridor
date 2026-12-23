import React from 'react';
import { motion } from 'framer-motion';
import {
  Activity,
  Ambulance,
  Clock,
  GitBranch,
  Radio,
  ShieldCheck,
  TrendingDown,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import BengaluruMap from '../components/BengaluruMap';
import OsInterruptStrip from '../components/OsInterruptStrip';
import { api } from '../api/client';

export default function CommandDashboard({ liveData, delayHistory = [], dark = true }) {
  if (!liveData) {
    return (
      <div className="p-8 text-center text-slate-400">
        Connecting to Smart Corridor telemetry stream...
      </div>
    );
  }

  const { kpis = {}, junctions = [], corridors = [], ambulances = [], vehicles = [], activity_logs = [] } = liveData;

  const cards = [
    {
      label: 'Total Junctions',
      value: kpis.total_junctions ?? 3,
      sub: 'Silk Board · Agara · HSR',
      icon: GitBranch,
      accent: 'text-sky-400',
    },
    {
      label: 'Active Ambulances',
      value: kpis.active_ambulances ?? 0,
      sub: corridors.length > 0 ? 'Emergency Priority Active' : 'Monitoring approaches',
      icon: Ambulance,
      accent: kpis.active_ambulances > 0 ? 'text-red-400' : 'text-slate-300',
    },
    {
      label: 'Active Green Corridors',
      value: kpis.active_corridors ?? 0,
      sub: corridors.length > 0 ? 'CORRIDOR ACTIVE' : 'Standby',
      icon: Zap,
      accent: kpis.active_corridors > 0 ? 'text-emerald-400' : 'text-slate-400',
    },
    {
      label: 'Avg Traffic Density',
      value: `${Math.round((kpis.avg_traffic_density ?? 0) * 100)}%`,
      sub: 'Peak hour load',
      icon: Activity,
      accent: 'text-amber-400',
    },
    {
      label: 'Avg Vehicle Wait',
      value: `${kpis.avg_wait_time_sec ?? 0}s`,
      sub: `${kpis.total_vehicles_served ?? 0} vehicles cleared`,
      icon: Clock,
      accent: 'text-indigo-400',
    },
    {
      label: 'Estimated Delay Saved',
      value: `${kpis.estimated_delay_saved_sec ?? 0}s`,
      sub: `-${kpis.emergency_response_improvement_pct ?? 0}% response time`,
      icon: TrendingDown,
      accent: 'text-emerald-400',
    },
  ];

  return (
    <div className="space-y-5">
      {/* Quick Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight">Smart City Command Centre</h2>
          <p className="text-xs text-slate-400">
            Real-time Silk Board → Agara → HSR Layout emergency preemption & RL signal coordination
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => api.dispatchAmbulance({ axis: 'NS', priority_level: 1 })}
            className="px-3.5 py-2 rounded-lg bg-red-500 hover:bg-red-400 text-white text-xs font-semibold flex items-center gap-1.5 shadow-lg shadow-red-500/20 transition"
          >
            <Ambulance className="w-4 h-4" /> Dispatch Emergency Ambulance
          </button>
          <button
            onClick={() => api.dispatchConflict()}
            className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-semibold transition"
          >
            Inject Dual-Ambulance Conflict
          </button>
        </div>
      </div>

      {/* 6 Overview KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        {cards.map((c, idx) => {
          const Icon = c.icon;
          return (
            <motion.div
              key={c.label}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.03 }}
              className="glass-card rounded-xl p-4"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-medium text-slate-400">{c.label}</span>
                <Icon className={`w-4 h-4 ${c.accent}`} />
              </div>
              <div className="text-2xl font-bold font-mono">{c.value}</div>
              <div className="text-[11px] text-slate-400 mt-1 truncate">{c.sub}</div>
            </motion.div>
          );
        })}
      </div>

      {/* Map + Emergency & Signal Monitoring */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 glass-card rounded-xl p-4 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Live Bengaluru Corridor Map</h3>
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-mono font-semibold ${
                corridors.length > 0
                  ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                  : 'bg-slate-800 text-slate-300'
              }`}
            >
              {corridors.length > 0 ? `CORRIDOR ACTIVE · ETA ${corridors[0].eta_seconds}s` : 'NORMAL RL FLOW'}
            </span>
          </div>
          <div className="flex-1 min-h-[360px]">
            <BengaluruMap junctions={junctions} vehicles={vehicles} corridors={corridors} dark={dark} />
          </div>
        </div>

        {/* Emergency & Signal Monitoring Column */}
        <div className="space-y-4">
          <div className="glass-card rounded-xl p-4">
            <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
              <Radio className="w-4 h-4 text-red-400" /> Emergency Monitoring
            </h3>
            {ambulances.length === 0 ? (
              <div className="text-xs text-slate-400 py-5 text-center border border-dashed border-slate-800 rounded-lg">
                No active emergency vehicles in corridor. Click &ldquo;Dispatch Emergency Ambulance&rdquo; to simulate.
              </div>
            ) : (
              <div className="space-y-2.5">
                {ambulances.map((amb) => {
                  const corr = corridors.find((c) => c.ambulance_id === amb.vehicle_id);
                  return (
                    <div key={amb.vehicle_id} className="p-3 rounded-lg bg-red-500/10 border border-red-500/30">
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-sm text-red-300">{amb.vehicle_id}</span>
                        <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[10px] font-mono">
                          CONF {(amb.confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="grid grid-cols-2 gap-1 text-[11px] text-slate-300 mt-2 font-mono">
                        <span>Axis: {amb.axis}</span>
                        <span>Speed: {amb.speed_kmh} km/h</span>
                        <span>Pos: {amb.position_m}m</span>
                        <span>ETA: {corr ? `${corr.eta_seconds}s` : 'Active'}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="glass-card rounded-xl p-4">
            <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400" /> Junction Signals
            </h3>
            <div className="space-y-2.5">
              {junctions.map((j) => (
                <div key={j.junction_code} className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                  <div>
                    <div className="text-xs font-semibold">
                      {j.junction_code} · {j.junction_name.split('/')[0]}
                    </div>
                    <div className="text-[11px] font-mono text-slate-400">
                      {j.os_state} · {j.network_online ? 'MQTT OK' : 'SAFE TIMER'}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 font-mono text-[11px]">
                    <span className={`px-2 py-0.5 rounded ${j.ns_light === 'GREEN' ? 'bg-emerald-500/20 text-emerald-300' : j.ns_light === 'YELLOW' ? 'bg-amber-500/20 text-amber-300' : 'bg-red-500/20 text-red-300'}`}>
                      NS:{j.ns_light[0]}
                    </span>
                    <span className={`px-2 py-0.5 rounded ${j.ew_light === 'GREEN' ? 'bg-emerald-500/20 text-emerald-300' : j.ew_light === 'YELLOW' ? 'bg-amber-500/20 text-amber-300' : 'bg-red-500/20 text-red-300'}`}>
                      EW:{j.ew_light[0]}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* OS Interrupt Pipeline + Live Chart + Activity Log */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="glass-card rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold">OS Priority Interrupt Pipeline</h3>
          {junctions.map((j) => (
            <OsInterruptStrip key={j.junction_code} junction={j} />
          ))}
        </div>

        <div className="glass-card rounded-xl p-4">
          <h3 className="text-sm font-semibold mb-3">Live Traffic Density & Wait Trend</h3>
          <div className="h-[240px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={delayHistory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="t" stroke="#64748B" fontSize={10} />
                <YAxis stroke="#64748B" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                <Area type="monotone" dataKey="density" name="Density %" stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.2} />
                <Area type="monotone" dataKey="wait" name="Avg Wait (s)" stroke="#10B981" fill="#10B981" fillOpacity={0.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-xl p-4">
          <h3 className="text-sm font-semibold mb-3">Real-Time Activity Logs</h3>
          <div className="space-y-2 max-h-[240px] overflow-y-auto pr-1">
            {activity_logs.map((log) => (
              <div key={log.id} className="text-xs p-2 rounded-lg bg-slate-950/60 border border-slate-800/70">
                <div className="flex items-center justify-between text-[10px] font-mono text-slate-400 mb-0.5">
                  <span className="text-emerald-400 font-semibold">{log.category}</span>
                  <span>t={log.sim_time}s · {log.wall_time}</span>
                </div>
                <div className="text-slate-200">{log.message}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

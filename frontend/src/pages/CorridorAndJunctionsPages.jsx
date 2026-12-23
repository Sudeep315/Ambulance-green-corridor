import React from 'react';
import { Zap, Shield, ArrowRight, Ambulance } from 'lucide-react';
import OsInterruptStrip from '../components/OsInterruptStrip';
import { api } from '../api/client';

export function GreenCorridorPage({ liveData }) {
  const corridors = liveData?.corridors || [];
  const completed = liveData?.completed_ambulances || [];
  const junctions = liveData?.junctions || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">Green Corridor Management</h2>
          <p className="text-xs text-slate-400">
            Route-wide preemption coordination & multi-ambulance deterministic priority queue
          </p>
        </div>
        <button
          onClick={() => api.dispatchAmbulance({ axis: 'NS', priority_level: 1 })}
          className="px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold flex items-center gap-1.5"
        >
          <Zap className="w-4 h-4" /> Activate New Corridor Run
        </button>
      </div>

      {/* Active Corridors */}
      <div className="glass-card rounded-xl p-4 space-y-3">
        <h3 className="text-sm font-semibold">Active Emergency Corridors</h3>
        {corridors.length === 0 ? (
          <div className="text-xs text-slate-400 py-6 text-center border border-dashed border-slate-800 rounded-lg">
            No active corridor right now. Dispatch an ambulance to watch J1 → J2 → J3 coordinate live.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {corridors.map((c) => (
              <div key={c.corridor_id} className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/40 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-emerald-300">{c.corridor_id}</span>
                  <span className="px-2 py-0.5 rounded bg-emerald-500 text-slate-950 text-[10px] font-bold">
                    {c.status}
                  </span>
                </div>
                <div className="text-xs text-slate-200">{c.route}</div>
                <div className="grid grid-cols-3 gap-2 text-xs font-mono pt-1">
                  <div>ETA: {c.eta_seconds}s</div>
                  <div>Speed: {c.speed_kmh} km/h</div>
                  <div>Priority: P{c.priority_level}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Priority Queue across Junctions */}
      <div className="glass-card rounded-xl p-4">
        <h3 className="text-sm font-semibold mb-3">Junction Emergency Priority Queues</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {junctions.map((j) => (
            <div key={j.junction_code} className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs font-semibold">
                <span>{j.junction_code} · {j.junction_name.split('/')[0]}</span>
                <span className="font-mono text-slate-400">Queue: {j.queue_size}</span>
              </div>
              {(j.priority_queue || []).length === 0 ? (
                <div className="text-[11px] text-slate-500">Queue empty</div>
              ) : (
                j.priority_queue.map((req, idx) => (
                  <div key={req.ambulance_id} className="text-[11px] font-mono p-2 rounded bg-slate-900 border border-slate-700 flex items-center justify-between">
                    <span>#{idx + 1} {req.ambulance_id} (P{req.severity})</span>
                    <span className="text-emerald-400">{req.approach_direction} · ETA {req.eta_seconds}s</span>
                  </div>
                ))
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Recent Completed Runs */}
      <div className="glass-card rounded-xl p-4">
        <h3 className="text-sm font-semibold mb-3">Completed Corridor Sessions</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2">Ambulance</th>
                <th>Axis</th>
                <th>Travel Time</th>
                <th>Baseline</th>
                <th>Delay Saved</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono">
              {completed.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-4 text-center text-slate-500 font-sans">
                    Completed corridor runs will appear here automatically.
                  </td>
                </tr>
              ) : (
                completed.map((c, i) => (
                  <tr key={`${c.ambulance_id}-${i}`}>
                    <td className="py-2 text-red-300 font-semibold">{c.ambulance_id}</td>
                    <td>{c.axis}</td>
                    <td>{c.travel_time_sec}s</td>
                    <td>{c.baseline_sec}s</td>
                    <td className="text-emerald-400 font-semibold">-{c.delay_saved_sec}s</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function JunctionControlPage({ liveData }) {
  const junctions = liveData?.junctions || [];

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-bold">Junction Control Centre (OS Interrupt FSM)</h2>
        <p className="text-xs text-slate-400">
          Inspect finite-state machine phases, saved PCB execution contexts, and trigger safe manual transitions
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {junctions.map((j) => (
          <div key={j.junction_code} className="glass-card rounded-xl p-4 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-bold text-sm">{j.junction_code} · {j.junction_name}</h3>
                <div className="text-[11px] font-mono text-slate-400">
                  Phase Elapsed: {j.phase_elapsed_sec}s · Mode: {j.normal_mode.toUpperCase()}
                </div>
              </div>
              <Shield className={`w-5 h-5 ${j.in_safe_fallback ? 'text-amber-400' : 'text-emerald-400'}`} />
            </div>

            {/* Signal Head Visual */}
            <div className="grid grid-cols-2 gap-3">
              {['NS', 'EW'].map((dir) => {
                const light = dir === 'NS' ? j.ns_light : j.ew_light;
                return (
                  <div key={dir} className="p-3 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between">
                    <span className="text-xs font-semibold">{dir} Axis</span>
                    <div className="flex items-center gap-1.5">
                      {['RED', 'YELLOW', 'GREEN'].map((c) => (
                        <span
                          key={c}
                          className={`w-3.5 h-3.5 rounded-full ${
                            light === c
                              ? c === 'GREEN'
                                ? 'bg-emerald-400 shadow-lg shadow-emerald-400/60'
                                : c === 'YELLOW'
                                ? 'bg-amber-400 shadow-lg shadow-amber-400/60'
                                : 'bg-red-500 shadow-lg shadow-red-500/60'
                              : 'bg-slate-800'
                          }`}
                        />
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>

            <OsInterruptStrip junction={j} />

            <div className="flex flex-wrap gap-2 pt-1">
              <button
                onClick={() => api.overrideJunction(j.junction_code, 'PHASE_A')}
                className="flex-1 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold"
              >
                Switch PHASE A (NS)
              </button>
              <button
                onClick={() => api.overrideJunction(j.junction_code, 'PHASE_B')}
                className="flex-1 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold"
              >
                Switch PHASE B (EW)
              </button>
              <button
                onClick={() => api.preemptJunction(j.junction_code)}
                className="w-full py-2 rounded-lg bg-red-500/20 hover:bg-red-500/30 border border-red-500/40 text-red-300 text-xs font-semibold flex items-center justify-center gap-1.5"
              >
                <Ambulance className="w-3.5 h-3.5" /> Trigger Emergency Preempt @ {j.junction_code}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

import React, { useState } from 'react';
import { Play, Pause, Square, RotateCcw, Ambulance, Film, Gauge } from 'lucide-react';
import SimulationCanvas from '../components/SimulationCanvas';
import { api } from '../api/client';

export default function SimulationPage({ liveData }) {
  const [replayFrames, setReplayFrames] = useState([]);
  const [replayMode, setReplayMode] = useState(false);
  const [replayIndex, setReplayIndex] = useState(0);

  const loadReplay = async () => {
    const res = await api.getReplay(120);
    setReplayFrames(res.frames || []);
    setReplayIndex(0);
    setReplayMode(true);
  };

  const activeSnap = replayMode && replayFrames.length > 0 ? replayFrames[replayIndex] : liveData;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">Live Bengaluru Traffic Simulation</h2>
          <p className="text-xs text-slate-400">
            Multi-junction arterial corridor (Silk Board → Agara → HSR Layout) with dynamic vehicles & RL/Corridor control
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={() => api.simStart()} className="px-3 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold flex items-center gap-1.5">
            <Play className="w-3.5 h-3.5" /> Start
          </button>
          <button onClick={() => api.simPause()} className="px-3 py-2 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-300 text-xs font-semibold flex items-center gap-1.5">
            <Pause className="w-3.5 h-3.5" /> Pause
          </button>
          <button onClick={() => api.simStop()} className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1.5">
            <Square className="w-3.5 h-3.5" /> Stop
          </button>
          <button onClick={() => api.simReset()} className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1.5">
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
        </div>
      </div>

      {/* Controls Bar */}
      <div className="glass-card rounded-xl p-4 grid grid-cols-1 md:grid-cols-4 gap-4 items-center">
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Control Policy</label>
          <select
            value={liveData?.control_policy || 'rl_corridor'}
            onChange={(e) => api.simConfig({ control_policy: e.target.value })}
            className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-xs"
          >
            <option value="rl_corridor">RL + MQTT Green Corridor</option>
            <option value="rl_only">RL Signal Control Only</option>
            <option value="fixed">Fixed-Time Baseline</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] text-slate-400 mb-1 flex items-center gap-1">
            <Gauge className="w-3.5 h-3.5" /> Sim Speed: {liveData?.speed_multiplier ?? 1}x
          </label>
          <input
            type="range"
            min="0.5"
            max="4"
            step="0.5"
            value={liveData?.speed_multiplier ?? 1}
            onChange={(e) => api.simConfig({ speed_multiplier: parseFloat(e.target.value) })}
            className="w-full accent-emerald-400"
          />
        </div>

        <div>
          <label className="block text-[11px] text-slate-400 mb-1">
            Traffic Density: {Math.round((liveData?.traffic_density_level ?? 0.65) * 100)}%
          </label>
          <input
            type="range"
            min="0.2"
            max="1.0"
            step="0.05"
            value={liveData?.traffic_density_level ?? 0.65}
            onChange={(e) => api.simConfig({ traffic_density_level: parseFloat(e.target.value) })}
            className="w-full accent-sky-400"
          />
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => api.dispatchAmbulance({ axis: 'NS', priority_level: 1 })}
            className="flex-1 px-3 py-2 rounded-lg bg-red-500 hover:bg-red-400 text-white text-xs font-semibold flex items-center justify-center gap-1"
          >
            <Ambulance className="w-3.5 h-3.5" /> + Mainline Amb
          </button>
          <button
            onClick={() => api.dispatchAmbulance({ axis: 'EW', junction_code: 'J2', priority_level: 2 })}
            className="flex-1 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-semibold"
          >
            + EW Cross Amb
          </button>
        </div>
      </div>

      {/* Simulation Road Canvas */}
      <div className="glass-card rounded-xl p-4 space-y-3">
        <div className="flex items-center justify-between text-xs">
          <div className="flex items-center gap-3 font-mono">
            <span className="px-2 py-0.5 rounded bg-slate-800">
              STATUS: <strong className="text-emerald-400">{replayMode ? 'REPLAY' : activeSnap?.status}</strong>
            </span>
            <span>SIM TIME: {activeSnap?.sim_time ?? 0}s</span>
            <span>VEHICLES: {activeSnap?.vehicles?.length ?? 0}</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => (replayMode ? setReplayMode(false) : loadReplay())}
              className="px-3 py-1.5 rounded-lg bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-500/40 text-indigo-300 text-xs font-semibold flex items-center gap-1.5"
            >
              <Film className="w-3.5 h-3.5" />
              {replayMode ? 'Exit Replay (Go Live)' : 'Open Simulation Replay'}
            </button>
          </div>
        </div>

        <SimulationCanvas snapshot={activeSnap} />

        {replayMode && replayFrames.length > 0 && (
          <div className="p-3 rounded-lg bg-indigo-950/30 border border-indigo-500/30 flex items-center gap-4">
            <span className="text-xs font-mono text-indigo-300">
              Replay Frame {replayIndex + 1}/{replayFrames.length} (t={replayFrames[replayIndex]?.sim_time}s)
            </span>
            <input
              type="range"
              min={0}
              max={replayFrames.length - 1}
              value={replayIndex}
              onChange={(e) => setReplayIndex(Number(e.target.value))}
              className="flex-1 accent-indigo-400"
            />
          </div>
        )}
      </div>

      {/* Congestion Prediction Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {(activeSnap?.junctions || []).map((j) => (
          <div key={j.junction_code} className="glass-card rounded-xl p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-semibold">{j.junction_code} · {j.junction_name}</span>
              <span className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                j.congestion_prediction?.risk === 'HIGH'
                  ? 'bg-red-500/20 text-red-300'
                  : j.congestion_prediction?.risk === 'MODERATE'
                  ? 'bg-amber-500/20 text-amber-300'
                  : 'bg-emerald-500/20 text-emerald-300'
              }`}>
                {j.congestion_prediction?.risk || 'LOW'} RISK
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs font-mono text-slate-300 mt-2">
              <div>NS Queue: {j.queue_metrics?.ns_queue ?? 0}</div>
              <div>EW Queue: {j.queue_metrics?.ew_queue ?? 0}</div>
              <div>Pred: {Math.round((j.congestion_prediction?.predicted_density || 0) * 100)}% ({j.congestion_prediction?.trend})</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

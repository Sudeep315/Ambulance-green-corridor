import React, { useState } from 'react';
import { Camera, Upload, PlayCircle, Volume2, ShieldAlert, CheckCircle2 } from 'lucide-react';
import { api } from '../api/client';

export default function DetectionPage({ liveData }) {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [junctionCode, setJunctionCode] = useState('J1');
  const [triggerCorridor, setTriggerCorridor] = useState(true);
  const [simulateSiren, setSimulateSiren] = useState(true);
  const [error, setError] = useState('');

  const runDemo = async (mode) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.runDemoDetection(mode, junctionCode, triggerCorridor, simulateSiren);
      setResult(res);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleUploadImage = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.analyzeImage(file, junctionCode, triggerCorridor, simulateSiren);
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleUploadVideo = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.analyzeVideo(file, junctionCode, triggerCorridor);
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const cvStatus = liveData?.cv_status || {};

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">AI Ambulance Detection Centre</h2>
          <p className="text-xs text-slate-400">
            Active Engine: <span className="font-mono text-emerald-400">{cvStatus.engine || 'opencv_emergency_cv'}</span> · Multi-Frame Gate ({cvStatus.confirm_n || 3}/{cvStatus.confirm_m || 5} frames) + Acoustic Siren Fusion
          </p>
        </div>
      </div>

      {/* Controls & Upload */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="glass-card rounded-xl p-4 space-y-4">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <Camera className="w-4 h-4 text-sky-400" /> Camera & Detection Input
          </h3>

          <div className="space-y-2 text-xs">
            <label className="block text-slate-400">Target Camera Junction</label>
            <select
              value={junctionCode}
              onChange={(e) => setJunctionCode(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800"
            >
              <option value="J1">J1 · Silk Board Approach Camera</option>
              <option value="J2">J2 · Agara Intermediate Camera</option>
              <option value="J3">J3 · HSR Layout Approach Camera</option>
            </select>

            <label className="flex items-center gap-2 pt-1">
              <input
                type="checkbox"
                checked={triggerCorridor}
                onChange={(e) => setTriggerCorridor(e.target.checked)}
                className="accent-emerald-500"
              />
              <span>Auto-activate Green Corridor on confirmation</span>
            </label>

            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={simulateSiren}
                onChange={(e) => setSimulateSiren(e.target.checked)}
                className="accent-emerald-500"
              />
              <span className="flex items-center gap-1">
                <Volume2 className="w-3.5 h-3.5 text-amber-400" /> Enable Siren Audio Fusion
              </span>
            </label>
          </div>

          <div className="space-y-2 pt-2 border-t border-slate-800">
            <div className="text-[11px] font-semibold text-slate-400 uppercase">Built-in Demonstration Mode</div>
            <button
              onClick={() => runDemo('ambulance_video')}
              disabled={loading}
              className="w-full py-2 px-3 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold flex items-center justify-center gap-1.5"
            >
              <PlayCircle className="w-4 h-4" /> Run Demo Corridor Video (24 frames)
            </button>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => runDemo('ambulance_image')}
                disabled={loading}
                className="py-2 px-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium"
              >
                Sample Ambulance
              </button>
              <button
                onClick={() => runDemo('truck_false_positive_test')}
                disabled={loading}
                className="py-2 px-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium"
              >
                White Truck Test
              </button>
            </div>
          </div>

          <div className="space-y-2 pt-2 border-t border-slate-800">
            <div className="text-[11px] font-semibold text-slate-400 uppercase">Upload Custom Media</div>
            <label className="block w-full py-2 px-3 rounded-lg border border-dashed border-slate-700 hover:border-sky-500 text-center text-xs cursor-pointer">
              <Upload className="w-3.5 h-3.5 inline mr-1.5" /> Upload Image (.png / .jpg)
              <input type="file" accept="image/*" onChange={handleUploadImage} className="hidden" />
            </label>
            <label className="block w-full py-2 px-3 rounded-lg border border-dashed border-slate-700 hover:border-sky-500 text-center text-xs cursor-pointer">
              <Upload className="w-3.5 h-3.5 inline mr-1.5" /> Upload Video (.mp4 / .avi)
              <input type="file" accept="video/*" onChange={handleUploadVideo} className="hidden" />
            </label>
          </div>
          {error && <div className="text-xs text-red-400">{error}</div>}
        </div>

        {/* Annotated Output Viewer */}
        <div className="lg:col-span-2 glass-card rounded-xl p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Annotated Vision & Sensor Fusion Output</h3>
            {result && (
              <span
                className={`px-2.5 py-1 rounded-full text-xs font-mono font-semibold flex items-center gap-1.5 ${
                  result.emergency_confirmed
                    ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                    : 'bg-slate-800 text-slate-300'
                }`}
              >
                {result.emergency_confirmed ? (
                  <><CheckCircle2 className="w-3.5 h-3.5" /> CONFIRMED ({result.confirm_hits}/{result.confirm_window})</>
                ) : (
                  <><ShieldAlert className="w-3.5 h-3.5" /> NO EMERGENCY ({result.confirm_hits}/{result.confirm_window})</>
                )}
              </span>
            )}
          </div>

          {result?.annotated_image_b64 ? (
            <img
              src={result.annotated_image_b64}
              alt="Annotated detection"
              className="w-full rounded-xl border border-slate-800 bg-black max-h-[380px] object-contain"
            />
          ) : (
            <div className="h-[300px] rounded-xl border border-dashed border-slate-800 flex items-center justify-center text-xs text-slate-500">
              Run a demo scenario or upload an image/video to inspect bounding boxes & confidence scores.
            </div>
          )}

          {result && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
              <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Fused Confidence</div>
                <div className="text-lg font-bold text-emerald-400">{(result.confidence * 100).toFixed(1)}%</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Detected Lane</div>
                <div className="text-sm font-bold text-sky-300 mt-1">{result.lane || 'NONE'}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Siren Acoustic</div>
                <div className="text-sm font-bold text-amber-300 mt-1">
                  {result.siren ? `${(result.siren.siren_confidence * 100).toFixed(1)}% (${result.siren.dominant_freq_hz}Hz)` : 'Disabled'}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800">
                <div className="text-slate-400">Corridor Action</div>
                <div className="text-sm font-bold text-slate-200 mt-1">
                  {result.corridor_action ? `ACTIVE (${result.corridor_action.ambulance_id})` : 'None'}
                </div>
              </div>
            </div>
          )}

          {result?.timeline && (
            <div className="pt-2">
              <div className="text-[11px] font-semibold text-slate-400 mb-2">Multi-Frame Temporal Smoothing Timeline</div>
              <div className="flex flex-wrap gap-1.5">
                {result.timeline.map((f) => (
                  <span
                    key={f.frame_index}
                    title={`Frame ${f.frame_index}: conf ${(f.confidence * 100).toFixed(0)}%`}
                    className={`px-2 py-1 rounded text-[10px] font-mono ${
                      f.emergency_confirmed
                        ? 'bg-emerald-500/25 text-emerald-300 border border-emerald-500/40'
                        : f.ambulance_detected_raw
                        ? 'bg-amber-500/20 text-amber-300'
                        : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    F{f.frame_index}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

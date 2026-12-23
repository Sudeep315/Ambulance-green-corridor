import React from 'react';
import { Cpu, ArrowRight, ShieldAlert } from 'lucide-react';

const STEPS = ['PHASE_A', 'INTERRUPT', 'EMERGENCY_GREEN', 'RESTORE', 'PHASE_B'];

export default function OsInterruptStrip({ junction }) {
  if (!junction) return null;
  const activeStep =
    junction.os_state === 'INTERRUPT_PENDING'
      ? 'INTERRUPT'
      : junction.os_state === 'EMERGENCY_GREEN'
      ? 'EMERGENCY_GREEN'
      : junction.os_state === 'RESTORE'
      ? 'RESTORE'
      : junction.current_phase === 'PHASE_B'
      ? 'PHASE_B'
      : 'PHASE_A';

  return (
    <div className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-3">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-300">
          <Cpu className="w-3.5 h-3.5 text-emerald-400" />
          <span>OS Interrupt Controller · {junction.junction_code}</span>
        </div>
        {junction.in_safe_fallback ? (
          <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[11px] font-mono flex items-center gap-1">
            <ShieldAlert className="w-3 h-3" /> SAFE_FIXED_TIMER
          </span>
        ) : (
          <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[11px] font-mono">
            {junction.os_state}
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {STEPS.map((step, i) => {
          const isCurrent = activeStep === step;
          const isEmerg = step === 'INTERRUPT' || step === 'EMERGENCY_GREEN';
          return (
            <React.Fragment key={step}>
              <span
                className={`px-2 py-1 rounded text-[10px] font-mono font-semibold transition-all ${
                  isCurrent
                    ? isEmerg
                      ? 'bg-emerald-500/25 text-emerald-300 border border-emerald-500/60 shadow-sm shadow-emerald-500/20'
                      : 'bg-sky-500/20 text-sky-300 border border-sky-500/50'
                    : 'bg-slate-900 text-slate-500 border border-slate-800'
                }`}
              >
                {step.replace('_', ' ')}
              </span>
              {i < STEPS.length - 1 && <ArrowRight className="w-3 h-3 text-slate-600" />}
            </React.Fragment>
          );
        })}
      </div>

      {junction.saved_context && (
        <div className="mt-2 text-[11px] font-mono text-amber-300/90 bg-amber-500/10 border border-amber-500/25 rounded px-2.5 py-1">
          PCB Saved Context: {junction.saved_context.interrupted_phase} (elapsed{' '}
          {junction.saved_context.elapsed_in_phase_sec}s) · {junction.saved_context.interrupt_reason}
        </div>
      )}
    </div>
  );
}

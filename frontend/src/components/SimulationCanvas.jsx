import React from 'react';

const LIGHT_HEX = {
  GREEN: '#10B981',
  YELLOW: '#F59E0B',
  RED: '#EF4444',
};

const VEHICLE_STYLE = {
  car: { fill: '#60A5FA', w: 14, h: 8 },
  motorcycle: { fill: '#38BDF8', w: 9, h: 5 },
  bus: { fill: '#FBBF24', w: 22, h: 10 },
  truck: { fill: '#A78BFA', w: 20, h: 10 },
  ambulance: { fill: '#EF4444', w: 20, h: 11 },
};

export default function SimulationCanvas({ snapshot }) {
  if (!snapshot) return null;
  const { junctions = [], vehicles = [], corridor_length_m = 1800, corridors = [] } = snapshot;

  const W = 1080;
  const H = 340;
  const roadY = 170;
  const toX = (posM) => 40 + (posM / corridor_length_m) * (W - 80);

  return (
    <div className="w-full overflow-x-auto rounded-xl border border-slate-800 bg-[#070E1C] p-3">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[780px] h-auto select-none">
        <defs>
          <linearGradient id="corridorGlow" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#10B981" stopOpacity="0.35" />
            <stop offset="50%" stopColor="#34D399" stopOpacity="0.5" />
            <stop offset="100%" stopColor="#10B981" stopOpacity="0.35" />
          </linearGradient>
        </defs>

        {/* Cross streets at each junction */}
        {junctions.map((j) => {
          const jx = toX(j.position_m);
          return (
            <g key={j.junction_code}>
              <rect x={jx - 26} y={24} width={52} height={H - 48} rx={4} fill="#111C33" stroke="#1E293B" />
              <line x1={jx} y1={28} x2={jx} y2={H - 28} stroke="#334155" strokeDasharray="6 6" />
            </g>
          );
        })}

        {/* Main Silk Board -> HSR Arterial Road */}
        <rect x={20} y={roadY - 28} width={W - 40} height={56} rx={8} fill="#15223B" stroke="#243554" />
        {corridors.length > 0 && (
          <rect x={20} y={roadY - 28} width={W - 40} height={56} rx={8} fill="url(#corridorGlow)" />
        )}
        <line x1={26} y1={roadY} x2={W - 26} y2={roadY} stroke="#475569" strokeDasharray="10 8" strokeWidth={1.5} />

        {/* Junction Signals & Labels */}
        {junctions.map((j) => {
          const jx = toX(j.position_m);
          const nsCol = LIGHT_HEX[j.ns_light] || '#EF4444';
          const ewCol = LIGHT_HEX[j.ew_light] || '#EF4444';
          return (
            <g key={`sig-${j.junction_code}`}>
              {/* Signal halo */}
              <circle
                cx={jx}
                cy={roadY}
                r={36}
                fill="none"
                stroke={j.in_safe_fallback ? '#F59E0B' : j.emergency_priority ? '#10B981' : '#334155'}
                strokeWidth={j.emergency_priority ? 2.5 : 1}
                strokeDasharray={j.emergency_priority ? '' : '4 4'}
              />

              {/* NS & EW Signal Pods */}
              <rect x={jx - 46} y={roadY - 62} width={92} height={24} rx={6} fill="#0B1325" stroke="#334155" />
              <circle cx={jx - 28} cy={roadY - 50} r={5} fill={nsCol} />
              <text x={jx - 19} y={roadY - 46} fill="#E2E8F0" fontSize={9.5} fontFamily="JetBrains Mono">
                NS
              </text>
              <circle cx={jx + 12} cy={roadY - 50} r={5} fill={ewCol} />
              <text x={jx + 21} y={roadY - 46} fill="#E2E8F0" fontSize={9.5} fontFamily="JetBrains Mono">
                EW
              </text>

              {/* Junction Header */}
              <text x={jx} y={20} textAnchor="middle" fill="#F8FAFC" fontSize={11} fontWeight="700">
                {j.junction_code}: {j.junction_name.split('/')[0].trim()}
              </text>
              <text x={jx} y={H - 8} textAnchor="middle" fill={j.emergency_priority ? '#34D399' : '#94A3B8'} fontSize={10} fontFamily="JetBrains Mono">
                {j.os_state} ({j.queue_metrics?.ns_queue ?? 0}Q)
              </text>
            </g>
          );
        })}

        {/* Vehicles */}
        {vehicles.map((v) => {
          const st = VEHICLE_STYLE[v.vtype] || VEHICLE_STYLE.car;
          if (v.axis === 'NS') {
            const vx = toX(v.position_m);
            const vy = v.lane === 0 ? roadY - 14 : roadY + 14;
            return (
              <g key={v.vehicle_id} transform={`translate(${vx}, ${vy})`}>
                {v.vtype === 'ambulance' && (
                  <circle cx={0} cy={0} r={16} fill="#EF4444" opacity={0.28} />
                )}
                <rect
                  x={-st.w / 2}
                  y={-st.h / 2}
                  width={st.w}
                  height={st.h}
                  rx={3}
                  fill={v.vtype === 'ambulance' ? '#FFFFFF' : st.fill}
                  stroke={v.vtype === 'ambulance' ? '#EF4444' : '#0F172A'}
                  strokeWidth={v.vtype === 'ambulance' ? 2 : 1}
                />
                {v.vtype === 'ambulance' && (
                  <>
                    <rect x={-3} y={-st.h / 2 + 1} width={6} height={st.h - 2} fill="#EF4444" />
                    <text x={0} y={-14} textAnchor="middle" fill="#FCA5A5" fontSize={9.5} fontWeight="700" fontFamily="JetBrains Mono">
                      {v.vehicle_id}
                    </text>
                  </>
                )}
              </g>
            );
          }

          // Cross-street EW vehicle
          const jSpec = junctions.find((j) => j.junction_code === v.junction_code);
          if (!jSpec) return null;
          const jx = toX(jSpec.position_m);
          const vx = v.lane === 0 ? jx - 11 : jx + 11;
          const vy = roadY + (v.position_m / 200) * 130;
          return (
            <g key={v.vehicle_id} transform={`translate(${vx}, ${vy})`}>
              <rect
                x={-st.h / 2}
                y={-st.w / 2}
                width={st.h}
                height={st.w}
                rx={2.5}
                fill={v.vtype === 'ambulance' ? '#FFFFFF' : st.fill}
                stroke={v.vtype === 'ambulance' ? '#EF4444' : '#0F172A'}
                strokeWidth={v.vtype === 'ambulance' ? 2 : 1}
              />
            </g>
          );
        })}
      </svg>
    </div>
  );
}

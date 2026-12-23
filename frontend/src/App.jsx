import React, { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  Camera,
  Cpu,
  GitBranch,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  Settings,
  Siren,
  Sun,
  X,
  Zap,
} from 'lucide-react';
import { api, getAuthToken, setAuthToken } from './api/client';
import { useCorridorStream } from './hooks/useCorridorStream';
import LoginPage from './pages/LoginPage';
import CommandDashboard from './pages/CommandDashboard';
import SimulationPage from './pages/SimulationPage';
import DetectionPage from './pages/DetectionPage';
import { GreenCorridorPage, JunctionControlPage } from './pages/CorridorAndJunctionsPages';
import {
  AnalyticsPage,
  HistoryPage,
  NetworkMonitoringPage,
  SettingsPage,
} from './pages/NetworkAnalyticsHistorySettings';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Command Dashboard', icon: LayoutDashboard },
  { id: 'simulation', label: 'Traffic Simulation', icon: Activity },
  { id: 'detection', label: 'Ambulance Detection', icon: Camera },
  { id: 'corridor', label: 'Green Corridor', icon: Zap },
  { id: 'junctions', label: 'Junction Control', icon: Cpu },
  { id: 'network', label: 'MQTT Network', icon: Network },
  { id: 'analytics', label: 'Analytics & Reports', icon: BarChart3 },
  { id: 'history', label: 'Emergency History', icon: History },
  { id: 'settings', label: 'System Settings', icon: Settings },
];

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [dark, setDark] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setAuthToken(''))
      .finally(() => setCheckingAuth(false));
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  const { liveData, wsConnected, delayHistory } = useCorridorStream(Boolean(user));

  if (checkingAuth) {
    return (
      <div className="min-h-screen bg-[#060B16] text-slate-300 flex items-center justify-center text-sm">
        Initializing SMART CORRIDOR AI...
      </div>
    );
  }

  if (!user) {
    return <LoginPage onAuthenticated={setUser} />;
  }

  const handleLogout = () => {
    setAuthToken('');
    setUser(null);
  };

  const renderPage = () => {
    switch (activeTab) {
      case 'dashboard':
        return <CommandDashboard liveData={liveData} delayHistory={delayHistory} dark={dark} />;
      case 'simulation':
        return <SimulationPage liveData={liveData} />;
      case 'detection':
        return <DetectionPage liveData={liveData} />;
      case 'corridor':
        return <GreenCorridorPage liveData={liveData} />;
      case 'junctions':
        return <JunctionControlPage liveData={liveData} />;
      case 'network':
        return <NetworkMonitoringPage liveData={liveData} />;
      case 'analytics':
        return <AnalyticsPage />;
      case 'history':
        return <HistoryPage />;
      case 'settings':
        return <SettingsPage dark={dark} setDark={setDark} liveData={liveData} />;
      default:
        return <CommandDashboard liveData={liveData} delayHistory={delayHistory} dark={dark} />;
    }
  };

  return (
    <div className={`min-h-screen flex ${dark ? 'bg-[#060B16] text-slate-100' : 'bg-slate-100 text-slate-900'}`}>
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 transform transition-transform lg:static lg:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        } ${dark ? 'bg-[#091020] border-r border-slate-800/80' : 'bg-white border-r border-slate-200'} flex flex-col`}
      >
        <div className="p-4 border-b border-slate-800/60 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center">
              <Siren className="w-5 h-5 text-emerald-400" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight">SMART CORRIDOR AI</div>
              <div className="text-[10px] text-slate-400 font-mono">BLR · SILK BOARD - HSR</div>
            </div>
          </div>
          <button onClick={() => setMobileMenuOpen(false)} className="lg:hidden p-1">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveTab(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-xs font-medium transition ${
                  active
                    ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800/60 space-y-2 text-xs">
          <div className="flex items-center justify-between px-2 text-[11px] font-mono">
            <span className="text-slate-400">WS Telemetry</span>
            <span className={`flex items-center gap-1.5 ${wsConnected ? 'text-emerald-400' : 'text-amber-400'}`}>
              <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-400' : 'bg-amber-400'}`} />
              {wsConnected ? 'LIVE' : 'POLL'}
            </span>
          </div>
          <div className="flex items-center justify-between px-2 py-1.5 rounded-lg bg-slate-900/60">
            <div className="truncate">
              <div className="font-semibold text-slate-200 truncate">{user.full_name}</div>
              <div className="text-[10px] text-slate-400 uppercase">{user.role}</div>
            </div>
            <button onClick={handleLogout} title="Sign Out" className="p-1.5 text-slate-400 hover:text-red-400">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className={`h-14 px-4 border-b ${dark ? 'border-slate-800/80 bg-[#080F1E]/90' : 'border-slate-200 bg-white/90'} backdrop-blur-md flex items-center justify-between sticky top-0 z-30`}>
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileMenuOpen(true)} className="lg:hidden p-1.5 rounded-lg bg-slate-800/60">
              <Menu className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 text-xs font-mono">
              <GitBranch className="w-3.5 h-3.5 text-emerald-400" />
              <span className="text-slate-400">CORRIDOR:</span>
              <span className={liveData?.corridors?.length ? 'text-emerald-400 font-bold' : 'text-slate-300'}>
                {liveData?.corridors?.length ? 'EMERGENCY GREEN ACTIVE' : 'ADAPTIVE RL NORMAL'}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden sm:inline text-xs font-mono text-slate-400">
              SIM t={liveData?.sim_time ?? 0}s
            </span>
            <button
              onClick={() => setDark(!dark)}
              className="p-2 rounded-lg bg-slate-800/60 hover:bg-slate-700/60 text-slate-300"
              title="Toggle theme"
            >
              {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-400" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6 overflow-y-auto">{renderPage()}</main>
      </div>
    </div>
  );
}

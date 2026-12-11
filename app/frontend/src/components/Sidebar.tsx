import { motion } from "framer-motion";
import {
  BookOpen,
  Cpu,
  FileSearch,
  Globe,
  LayoutDashboard,
  Mic,
  Moon,
  Radio,
  Search,
  Sparkles,
  Sun,
  Zap,
} from "lucide-react";
import { getCopy } from "../lib/i18n";
import type { NavTab, SystemOverview, UILanguage } from "../types";

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  lang: UILanguage;
  onToggleLang: () => void;
  dark: boolean;
  onToggleTheme: () => void;
  overview: SystemOverview | null;
  onSelectFreeLLMModel: (model: string) => void;
  onOpenPalette: () => void;
}

const NAV_ITEMS: Array<{ id: NavTab; icon: typeof LayoutDashboard; accent: string; badge?: string }> = [
  { id: "dashboard", icon: LayoutDashboard, accent: "from-indigo-500 to-violet-500" },
  { id: "ats", icon: FileSearch, accent: "from-indigo-500 to-cyan-500" },
  { id: "mock", icon: Mic, accent: "from-violet-500 to-fuchsia-500" },
  { id: "copilot", icon: Radio, accent: "from-cyan-500 to-emerald-500", badge: "LIVE" },
  { id: "prep", icon: BookOpen, accent: "from-amber-500 to-rose-500" },
  { id: "ai-hub", icon: Cpu, accent: "from-emerald-500 to-teal-500" },
];

export function Sidebar({
  activeTab,
  onSelect,
  lang,
  onToggleLang,
  dark,
  onToggleTheme,
  overview,
  onSelectFreeLLMModel,
  onOpenPalette,
}: SidebarProps) {
  const t = getCopy(lang);
  const aiReady = Boolean(overview?.ai_ready);
  const flm = overview?.freellmapi;
  const activeModel = overview?.routing?.deep?.model || "auto:smart";
  const routingModels = flm?.routing_models || [
    { id: "auto:fast", owned_by: "router", category: "router", description: "" },
    { id: "auto:smart", owned_by: "router", category: "router", description: "" },
    { id: "auto", owned_by: "router", category: "router", description: "" },
    { id: "fusion", owned_by: "router", category: "router", description: "" },
  ];
  const poolModels = flm?.models || [];

  return (
    <aside className="w-64 shrink-0 hidden lg:flex flex-col h-screen sticky top-0 p-4 z-20">
      <div className="glass-card rounded-2xl flex flex-col h-full p-4 justify-between">
        <div className="space-y-5">
          {/* Brand Header */}
          <button
            onClick={() => onSelect("dashboard")}
            className="flex items-center gap-3 text-left w-full group"
          >
            <div className="w-10 h-10 rounded-xl brand-gradient flex items-center justify-center shadow-lg shadow-indigo-500/30 group-hover:scale-105 transition-transform">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="font-bold text-[15px] tracking-tight leading-none">
                AdaptCV <span className="brand-text-gradient">AI</span>
              </div>
              <div className="text-[11px] text-[var(--text-muted)] mt-1">{t.brandSub}</div>
            </div>
          </button>

          {/* Quick Command Palette Trigger */}
          <button
            onClick={onOpenPalette}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl glass-subtle text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:border-indigo-400/40 transition"
          >
            <span className="flex items-center gap-2">
              <Search className="w-3.5 h-3.5 text-indigo-400" />
              {t.common.searchShortcut}...
            </span>
            <kbd className="px-1.5 py-0.5 text-[10px] rounded bg-indigo-500/15 text-indigo-400 font-mono">
              Ctrl K
            </kbd>
          </button>

          {/* Navigation */}
          <nav className="space-y-1">
            {NAV_ITEMS.map(({ id, icon: Icon, accent, badge }) => {
              const isActive = activeTab === id;
              return (
                <button
                  key={id}
                  onClick={() => onSelect(id)}
                  className={`relative w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                    isActive
                      ? "text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-indigo-500/8"
                  }`}
                >
                  {isActive && (
                    <motion.div
                      layoutId="activeNavPill"
                      transition={{ type: "spring", stiffness: 380, damping: 32 }}
                      className={`absolute inset-0 rounded-xl bg-gradient-to-r ${accent} shadow-lg shadow-indigo-500/25`}
                    />
                  )}
                  <span className="relative z-10 flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    {t.nav[id]}
                  </span>
                  {badge && (
                    <span
                      className={`relative z-10 text-[9px] font-bold tracking-wider px-1.5 py-0.5 rounded-full ${
                        isActive
                          ? "bg-white/25 text-white"
                          : "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                      }`}
                    >
                      {badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Bottom Status, Quick FreeLLMAPI Switcher & Controls */}
        <div className="space-y-2.5 pt-4 border-t border-[var(--border-subtle)]">
          <div className="rounded-xl glass-subtle p-2.5 space-y-2">
            <button
              onClick={() => onSelect("ai-hub")}
              className="w-full flex items-center justify-between text-xs hover:text-cyan-400 transition"
            >
              <span className="flex items-center gap-2 truncate">
                <span
                  className={`w-2 h-2 rounded-full shrink-0 ${
                    flm?.online && flm?.authenticated
                      ? "bg-emerald-400 shadow-[0_0_8px_#34d399]"
                      : aiReady
                        ? "bg-cyan-400 shadow-[0_0_8px_#22d3ee]"
                        : "bg-amber-400 shadow-[0_0_8px_#fbbf24]"
                  }`}
                />
                <span className="font-semibold truncate">
                  {flm?.online
                    ? `FreeLLMAPI (${flm.models_count || 0})`
                    : aiReady
                      ? t.common.aiOnline
                      : t.common.aiOffline}
                </span>
              </span>
              <Zap className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
            </button>

            <select
              value={activeModel}
              onChange={(e) => onSelectFreeLLMModel(e.target.value)}
              title="FreeLLMAPI Active LLM"
              className="ui-input w-full px-2 py-1.5 text-[11px] font-mono truncate"
            >
              <optgroup label="FreeLLMAPI Routers">
                {routingModels.map((m) => (
                  <option key={m.id} value={m.id}>
                    ⚡ {m.id}
                  </option>
                ))}
              </optgroup>
              {poolModels.length > 0 && (
                <optgroup label={`Pool LLMs (${poolModels.length})`}>
                  {poolModels.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.id}
                    </option>
                  ))}
                </optgroup>
              )}
              {!routingModels.some((m) => m.id === activeModel) &&
                !poolModels.some((m) => m.id === activeModel) && (
                  <option value={activeModel}>{activeModel}</option>
                )}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              onClick={onToggleLang}
              className="btn-secondary py-2 px-2.5 text-xs flex items-center justify-center gap-1.5"
              title="Switch PT-BR / EN"
            >
              <Globe className="w-3.5 h-3.5 text-cyan-400" />
              {lang === "pt-BR" ? "PT-BR" : "EN-US"}
            </button>
            <button
              onClick={onToggleTheme}
              className="btn-secondary py-2 px-2.5 text-xs flex items-center justify-center gap-1.5"
              title="Toggle Theme"
            >
              {dark ? (
                <>
                  <Sun className="w-3.5 h-3.5 text-amber-400" /> Light
                </>
              ) : (
                <>
                  <Moon className="w-3.5 h-3.5 text-indigo-500" /> Dark
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </aside>
  );
}

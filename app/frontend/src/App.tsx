import { AnimatePresence, motion } from "framer-motion";
import { Globe, Moon, Sparkles, Sun } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { CommandPalette } from "./components/CommandPalette";
import { Sidebar } from "./components/Sidebar";
import { ToastContainer, type ToastItem } from "./components/Toast";
import { api } from "./lib/api";
import { getCopy } from "./lib/i18n";
import { AiHubPage } from "./pages/AiHubPage";
import { AtsOptimizerPage } from "./pages/AtsOptimizerPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LiveCopilotPage } from "./pages/LiveCopilotPage";
import { MockInterviewPage } from "./pages/MockInterviewPage";
import { PrepHubPage } from "./pages/PrepHubPage";
import type { NavTab, SystemOverview, UILanguage } from "./types";

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");
  const [lang, setLang] = useState<UILanguage>("pt-BR");
  const [dark, setDark] = useState<boolean>(true);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [overview, setOverview] = useState<SystemOverview | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((message: string, tone: "success" | "error" | "info" = "info") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev.slice(-3), { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((x) => x.id !== id));
    }, 4200);
  }, []);

  const refreshOverview = useCallback(() => {
    api
      .getOverview()
      .then(setOverview)
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshOverview();
  }, [refreshOverview]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      } else if (e.key === "Escape") {
        setPaletteOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const toggleLang = () => setLang((l) => (l === "pt-BR" ? "en-US" : "pt-BR"));
  const toggleTheme = () => setDark((d) => !d);
  const t = getCopy(lang);

  const handleSelectFreeLLMModel = useCallback(
    async (model: string) => {
      try {
        await api.selectFreeLLMModel(model, "all");
        refreshOverview();
        pushToast(
          lang === "pt-BR"
            ? `LLM ativa alterada para ${model}`
            : `Active LLM switched to ${model}`,
          "success"
        );
      } catch (err) {
        pushToast(String(err), "error");
      }
    },
    [lang, pushToast, refreshOverview]
  );

  const mobileTabs: NavTab[] = ["dashboard", "ats", "mock", "copilot", "prep", "ai-hub"];

  return (
    <div className="min-h-screen relative flex">
      <div className="aurora-bg" />

      {/* Desktop Glass Sidebar */}
      <Sidebar
        activeTab={activeTab}
        onSelect={setActiveTab}
        lang={lang}
        onToggleLang={toggleLang}
        dark={dark}
        onToggleTheme={toggleTheme}
        overview={overview}
        onSelectFreeLLMModel={handleSelectFreeLLMModel}
        onOpenPalette={() => setPaletteOpen(true)}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 relative z-10">
        {/* Mobile Header */}
        <header className="lg:hidden sticky top-0 z-30 p-3 pb-0">
          <div className="glass-card rounded-2xl px-4 py-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-bold text-sm">
              <div className="w-7 h-7 rounded-lg brand-gradient flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              AdaptCV <span className="brand-text-gradient">AI</span>
            </div>
            <div className="flex items-center gap-1.5">
              <button onClick={toggleLang} className="btn-secondary px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1">
                <Globe className="w-3 h-3 text-cyan-400" />
                {lang === "pt-BR" ? "PT" : "EN"}
              </button>
              <button onClick={toggleTheme} className="btn-secondary p-1.5">
                {dark ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5 text-indigo-500" />}
              </button>
            </div>
          </div>
          <div className="flex gap-1.5 overflow-x-auto pt-2 pb-1">
            {mobileTabs.map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`shrink-0 px-3 py-1.5 rounded-xl text-xs font-medium ${
                  activeTab === tab
                    ? "brand-gradient text-white shadow"
                    : "glass-card text-[var(--text-secondary)]"
                }`}
              >
                {t.nav[tab]}
              </button>
            ))}
          </div>
        </header>

        <main className="flex-1 p-4 md:p-7 lg:p-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
            >
              {activeTab === "dashboard" && (
                <DashboardPage overview={overview} lang={lang} onNavigate={setActiveTab} />
              )}
              {activeTab === "ats" && (
                <AtsOptimizerPage lang={lang} onToast={pushToast} onRefreshOverview={refreshOverview} />
              )}
              {activeTab === "mock" && (
                <MockInterviewPage lang={lang} onToast={pushToast} onRefreshOverview={refreshOverview} />
              )}
              {activeTab === "copilot" && (
                <LiveCopilotPage lang={lang} onToast={pushToast} onRefreshOverview={refreshOverview} />
              )}
              {activeTab === "prep" && (
                <PrepHubPage lang={lang} onToast={pushToast} onRefreshOverview={refreshOverview} />
              )}
              {activeTab === "ai-hub" && (
                <AiHubPage lang={lang} onToast={pushToast} onRefreshOverview={refreshOverview} />
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={setActiveTab}
        onToggleLang={toggleLang}
        onToggleTheme={toggleTheme}
        lang={lang}
        dark={dark}
      />

      <ToastContainer toasts={toasts} />
    </div>
  );
}

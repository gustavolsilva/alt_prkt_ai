import { AnimatePresence, motion } from "framer-motion";
import { BookOpen, Cpu, FileSearch, Globe, LayoutDashboard, Mic, Moon, Radio, Search, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { getCopy } from "../lib/i18n";
import type { NavTab, UILanguage } from "../types";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (tab: NavTab) => void;
  onToggleLang: () => void;
  onToggleTheme: () => void;
  lang: UILanguage;
  dark: boolean;
}

export function CommandPalette({
  open,
  onClose,
  onNavigate,
  onToggleLang,
  onToggleTheme,
  lang,
  dark,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const t = getCopy(lang);

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  const actions = [
    { label: t.nav.dashboard, hint: "Home & KPIs", icon: LayoutDashboard, run: () => onNavigate("dashboard") },
    { label: t.nav.ats, hint: "PDF/DOCX, Score, Rewrite", icon: FileSearch, run: () => onNavigate("ats") },
    { label: t.nav.mock, hint: "Voice, Coding & Scorecard", icon: Mic, run: () => onNavigate("mock") },
    { label: t.nav.copilot, hint: "Real-Time Audio & Teleprompter", icon: Radio, run: () => onNavigate("copilot") },
    { label: t.nav.prep, hint: "Questions, STAR & Coach", icon: BookOpen, run: () => onNavigate("prep") },
    { label: t.nav["ai-hub"], hint: "Ollama, Whisper, BYOK", icon: Cpu, run: () => onNavigate("ai-hub") },
    {
      label: lang === "pt-BR" ? "Mudar idioma para English (EN-US)" : "Switch language to Português (PT-BR)",
      hint: "i18n",
      icon: Globe,
      run: onToggleLang,
    },
    {
      label: dark ? "Switch to Light Theme" : "Switch to Dark Theme",
      hint: "Theme",
      icon: dark ? Sun : Moon,
      run: onToggleTheme,
    },
  ];

  const filtered = actions.filter(
    (a) =>
      a.label.toLowerCase().includes(query.toLowerCase()) ||
      a.hint.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-start justify-center pt-24 px-4"
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -8 }}
            transition={{ duration: 0.16 }}
            onClick={(e) => e.stopPropagation()}
            className="glass-card w-full max-w-lg rounded-2xl overflow-hidden border border-indigo-400/30"
          >
            <div className="flex items-center gap-3 px-4 py-3.5 border-b border-[var(--border-subtle)]">
              <Search className="w-4 h-4 text-indigo-400" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={lang === "pt-BR" ? "Ir para módulo ou ação..." : "Jump to module or action..."}
                className="w-full bg-transparent text-sm focus:outline-none"
              />
              <kbd className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-500/20 text-[var(--text-muted)]">
                ESC
              </kbd>
            </div>
            <div className="p-2 max-h-80 overflow-y-auto space-y-1">
              {filtered.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.label}
                    onClick={() => {
                      item.run();
                      onClose();
                    }}
                    className="w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left text-sm hover:bg-indigo-500/15 transition"
                  >
                    <span className="flex items-center gap-2.5 font-medium">
                      <Icon className="w-4 h-4 text-indigo-400" />
                      {item.label}
                    </span>
                    <span className="text-xs text-[var(--text-muted)]">{item.hint}</span>
                  </button>
                );
              })}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

import { motion } from "framer-motion";
import {
  ArrowRight,
  BookOpen,
  Cpu,
  FileSearch,
  Mic,
  Radio,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { ScoreRing } from "../components/ScoreRing";
import { getCopy } from "../lib/i18n";
import type { NavTab, SystemOverview, UILanguage } from "../types";

interface DashboardPageProps {
  overview: SystemOverview | null;
  lang: UILanguage;
  onNavigate: (tab: NavTab) => void;
}

export function DashboardPage({ overview, lang, onNavigate }: DashboardPageProps) {
  const t = getCopy(lang);
  const isPt = lang === "pt-BR";

  const modules: Array<{
    tab: NavTab;
    title: string;
    desc: string;
    icon: typeof FileSearch;
    gradient: string;
    tag: string;
  }> = [
    {
      tab: "ats",
      title: t.nav.ats,
      desc: isPt
        ? "Score ATS 5-eixos, embeddings multilíngues, reescrita sem alucinação, tradução PT↔EN e PDF/DOCX."
        : "5-axis ATS score, multilingual embeddings, truth-preserving rewrite, PT↔EN localization & PDF/DOCX.",
      icon: FileSearch,
      gradient: "from-indigo-500/20 via-indigo-500/5 to-cyan-500/20 border-indigo-500/25",
      tag: "PDF • DOCX • PT/EN",
    },
    {
      tab: "mock",
      title: t.nav.mock,
      desc: isPt
        ? "Simulações por voz, texto, live coding e system design com follow-ups dinâmicos e Scorecard."
        : "Voice, text, live coding & system design simulations with dynamic follow-ups and a Scorecard.",
      icon: Mic,
      gradient: "from-violet-500/20 via-fuchsia-500/5 to-pink-500/20 border-violet-500/25",
      tag: "Voice • Coding • STAR",
    },
    {
      tab: "copilot",
      title: t.nav.copilot,
      desc: isPt
        ? "Captura áudio da chamada/mic, transcreve ao vivo, detecta perguntas e gera respostas em teleprompter."
        : "Captures call/mic audio, transcribes live, detects questions & streams teleprompter cues.",
      icon: Radio,
      gradient: "from-cyan-500/20 via-teal-500/5 to-emerald-500/20 border-cyan-500/25",
      tag: "Real-Time • Vision",
    },
    {
      tab: "prep",
      title: t.nav.prep,
      desc: isPt
        ? "Banco ilimitado de perguntas, Story Bank STAR com busca semântica e Coach bilíngue PT ↔ EN."
        : "Unlimited tailored question banks, semantic STAR Story Bank & PT ↔ EN bilingual coach.",
      icon: BookOpen,
      gradient: "from-amber-500/20 via-orange-500/5 to-rose-500/20 border-amber-500/25",
      tag: "RAG • Story Bank",
    },
  ];

  const stats = [
    {
      label: t.dashboard.statResumes,
      value: overview?.counts.resumes ?? 0,
      color: "text-indigo-400",
    },
    {
      label: t.dashboard.statAvgAts,
      value: overview?.metrics.avg_ats_score ? `${overview.metrics.avg_ats_score}%` : "—",
      color: "text-emerald-400",
    },
    {
      label: t.dashboard.statMocks,
      value: overview?.counts.mock_sessions ?? 0,
      color: "text-violet-400",
    },
    {
      label: t.dashboard.statStories,
      value: overview?.counts.stories ?? 0,
      color: "text-cyan-400",
    },
  ];

  return (
    <div className="space-y-7 max-w-6xl mx-auto">
      {/* Minimalist Colorful Hero */}
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
        className="glass-card rounded-3xl p-7 md:p-9 relative overflow-hidden"
      >
        <div className="absolute -right-24 -top-24 w-72 h-72 rounded-full bg-indigo-500/15 blur-3xl pointer-events-none" />
        <div className="absolute right-20 -bottom-24 w-64 h-64 rounded-full bg-cyan-500/15 blur-3xl pointer-events-none" />

        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl space-y-4">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-semibold tracking-wider bg-indigo-500/12 text-indigo-400 border border-indigo-500/25">
              <Sparkles className="w-3.5 h-3.5" />
              {t.dashboard.eyebrow}
            </div>
            <h1 className="text-3xl md:text-4xl font-extrabold tracking-tight leading-[1.15]">
              {t.dashboard.titleA}{" "}
              <span className="brand-text-gradient">{t.dashboard.titleB}</span>
            </h1>
            <p className="text-sm md:text-[15px] text-[var(--text-secondary)] leading-relaxed">
              {t.dashboard.subtitle}
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <button
                onClick={() => onNavigate("ats")}
                className="btn-primary px-5 py-2.5 text-sm inline-flex items-center gap-2"
              >
                <FileSearch className="w-4 h-4" />
                {t.dashboard.ctaAts}
              </button>
              <button
                onClick={() => onNavigate("copilot")}
                className="btn-secondary px-4 py-2.5 text-sm inline-flex items-center gap-2 border-cyan-500/30 hover:border-cyan-400/60"
              >
                <Radio className="w-4 h-4 text-cyan-400" />
                {t.dashboard.ctaCopilot}
              </button>
              <button
                onClick={() => onNavigate("mock")}
                className="btn-secondary px-4 py-2.5 text-sm inline-flex items-center gap-2"
              >
                <Mic className="w-4 h-4 text-violet-400" />
                {t.dashboard.ctaMock}
              </button>
            </div>
          </div>

          <div className="flex items-center gap-5 shrink-0">
            <ScoreRing
              score={overview?.metrics.best_ats_score || 0}
              size={118}
              label={isPt ? "Melhor ATS" : "Best ATS"}
              sublabel="/ 100"
            />
          </div>
        </div>
      </motion.section>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((st, idx) => (
          <motion.div
            key={st.label}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05 }}
            className="glass-card rounded-2xl p-4 flex flex-col justify-between"
          >
            <span className="text-xs text-[var(--text-muted)] font-medium">{st.label}</span>
            <span className={`text-2xl font-bold mt-2 ${st.color}`}>{st.value}</span>
          </motion.div>
        ))}
      </div>

      {/* Platform Modules Grid */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            {t.dashboard.quickModules}
          </h2>
          <button
            onClick={() => onNavigate("ai-hub")}
            className="text-xs font-medium text-indigo-400 hover:text-indigo-300 inline-flex items-center gap-1.5"
          >
            <Cpu className="w-3.5 h-3.5" />
            {overview?.routing?.fast?.provider || "ollama"} / {overview?.routing?.deep?.model || "qwen2.5:7b"}
          </button>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          {modules.map((mod, idx) => {
            const Icon = mod.icon;
            return (
              <motion.button
                key={mod.tab}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.08 + idx * 0.05 }}
                whileHover={{ y: -3 }}
                onClick={() => onNavigate(mod.tab)}
                className={`glass-card glass-card-hover text-left rounded-2xl p-5 bg-gradient-to-br ${mod.gradient} group`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="p-2.5 rounded-xl bg-white/10 dark:bg-slate-900/60 border border-white/10">
                    <Icon className="w-5 h-5 text-indigo-400" />
                  </div>
                  <span className="text-[10px] font-mono uppercase tracking-wider px-2.5 py-1 rounded-full bg-slate-900/10 dark:bg-white/10 text-[var(--text-secondary)]">
                    {mod.tag}
                  </span>
                </div>
                <h3 className="text-base font-bold mt-4 flex items-center gap-2">
                  {mod.title}
                  <ArrowRight className="w-4 h-4 opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all text-cyan-400" />
                </h3>
                <p className="text-xs text-[var(--text-secondary)] mt-1.5 leading-relaxed">
                  {mod.desc}
                </p>
              </motion.button>
            );
          })}
        </div>
      </section>

      {/* Recent Activity */}
      <section className="glass-card rounded-2xl p-5 space-y-3">
        <div className="flex items-center gap-2">
          <TrendingUp className="w-4 h-4 text-emerald-400" />
          <h2 className="text-sm font-semibold">{t.dashboard.recentActivity}</h2>
        </div>

        {!overview ||
        (overview.recent_reports.length === 0 && overview.recent_mocks.length === 0) ? (
          <p className="text-xs text-[var(--text-muted)] py-3">{t.dashboard.noActivity}</p>
        ) : (
          <div className="grid md:grid-cols-2 gap-3">
            {overview.recent_reports.map((r) => (
              <div
                key={r.id}
                onClick={() => onNavigate("ats")}
                className="cursor-pointer glass-subtle rounded-xl px-4 py-3 flex items-center justify-between hover:border-indigo-400/40 transition"
              >
                <div>
                  <div className="text-xs font-semibold">ATS Report • {r.language}</div>
                  <div className="text-[11px] text-[var(--text-muted)]">{r.tier}</div>
                </div>
                <span className="text-sm font-bold text-emerald-400">{r.overall_score}%</span>
              </div>
            ))}
            {overview.recent_mocks.map((m) => (
              <div
                key={m.id}
                onClick={() => onNavigate("mock")}
                className="cursor-pointer glass-subtle rounded-xl px-4 py-3 flex items-center justify-between hover:border-violet-400/40 transition"
              >
                <div className="truncate pr-2">
                  <div className="text-xs font-semibold truncate">{m.title}</div>
                  <div className="text-[11px] text-[var(--text-muted)]">
                    {m.interview_type} • {m.language}
                  </div>
                </div>
                <span className="text-xs font-bold text-violet-400">
                  {m.score !== undefined && m.score !== null ? `${m.score}/100` : m.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

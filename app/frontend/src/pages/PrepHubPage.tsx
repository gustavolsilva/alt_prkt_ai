import { motion } from "framer-motion";
import {
  BookOpen,
  Globe,
  Loader2,
  Plus,
  Search,
  Sparkles,
  Star,
  Trash2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { getCopy } from "../lib/i18n";
import type { JobItem, PrepQuestion, ResumeItem, StoryItem, UILanguage } from "../types";

interface PrepHubPageProps {
  lang: UILanguage;
  onToast: (msg: string, tone?: "success" | "error" | "info") => void;
  onRefreshOverview: () => void;
}

export function PrepHubPage({ lang, onToast, onRefreshOverview }: PrepHubPageProps) {
  const t = getCopy(lang);
  const isPt = lang === "pt-BR";

  const [subTab, setSubTab] = useState<"questions" | "stories" | "coach">("questions");
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [stories, setStories] = useState<StoryItem[]>([]);

  // Question Bank state
  const [qRole, setQRole] = useState(isPt ? "Tech Lead / Engenheiro Sênior" : "Senior Software Engineer");
  const [qCompany, setQCompany] = useState("");
  const [qSeniority, setQSeniority] = useState("senior");
  const [qLang, setQLang] = useState<string>(lang);
  const [qResumeId, setQResumeId] = useState("");
  const [qJobId, setQJobId] = useState("");
  const [questions, setQuestions] = useState<PrepQuestion[]>([]);

  // Story Bank form + RAG tester
  const [sTitle, setSTitle] = useState("");
  const [sCategory, setSCategory] = useState("leadership");
  const [sTags, setSTags] = useState("");
  const [sSituation, setSSituation] = useState("");
  const [sTask, setSTask] = useState("");
  const [sAction, setSAction] = useState("");
  const [sResult, setSResult] = useState("");
  const [sMetrics, setSMetrics] = useState("");
  const [matchQuery, setMatchQuery] = useState("");
  const [matchedStories, setMatchedStories] = useState<StoryItem[]>([]);

  // Bilingual Coach state
  const [coachText, setCoachText] = useState("");
  const [coachRole, setCoachRole] = useState("");
  const [coachDir, setCoachDir] = useState<"pt_to_en" | "en_to_pt">("pt_to_en");
  const [coachResult, setCoachResult] = useState<{
    polished_answer: string;
    concise_spoken_version: string;
    false_friends_and_fixes: Array<{ original: string; better: string; why: string }>;
    power_vocabulary: string[];
    pronunciation_or_delivery_tips: string[];
  } | null>(null);

  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listResumes(), api.listJobs(), api.listStories(), api.listQuestionBanks()])
      .then(([r, j, s, qb]) => {
        setResumes(r);
        setJobs(j);
        setStories(s);
        if (qb.length > 0 && qb[0].items) {
          setQuestions(qb[0].items);
        }
      })
      .catch(() => {});
  }, []);

  const handleGenerateQuestions = async () => {
    if (!qRole.trim()) return;
    setBusy("gen-q");
    try {
      const res = await api.generateQuestions({
        role_title: qRole,
        company: qCompany,
        seniority: qSeniority,
        language: qLang,
        count: 8,
        resume_id: qResumeId || null,
        job_id: qJobId || null,
      });
      setQuestions(res.items || []);
      onToast(
        isPt
          ? `${res.items.length} perguntas geradas!`
          : `${res.items.length} questions generated!`,
        "success"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleCreateStory = async () => {
    if (!sTitle.trim() || !sAction.trim()) {
      onToast(isPt ? "Preencha título e ação STAR." : "Provide title and STAR action.", "error");
      return;
    }
    setBusy("save-story");
    try {
      const created = await api.createStory({
        title: sTitle,
        category: sCategory,
        tags: sTags
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
        situation: sSituation,
        task: sTask,
        action: sAction,
        result: sResult,
        metrics: sMetrics,
        language: lang,
      });
      setStories((prev) => [created, ...prev]);
      setSTitle("");
      setSTags("");
      setSSituation("");
      setSTask("");
      setSAction("");
      setSResult("");
      setSMetrics("");
      onRefreshOverview();
      onToast(isPt ? "História STAR salva no Story Bank!" : "STAR story saved!", "success");
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleMatchStories = async () => {
    if (!matchQuery.trim()) return;
    const res = await api.matchStories(matchQuery, 3);
    setMatchedStories(res);
  };

  const handleDeleteStory = async (id: string) => {
    await api.deleteStory(id);
    setStories((prev) => prev.filter((s) => s.id !== id));
    onRefreshOverview();
  };

  const handleCoach = async () => {
    if (!coachText.trim()) return;
    setBusy("coach");
    try {
      const res = await api.bilingualCoach({
        text: coachText,
        role_title: coachRole,
        direction: coachDir,
      });
      setCoachResult(res);
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const tabs = [
    { id: "questions" as const, label: t.prep.tabQuestions, icon: BookOpen, color: "from-amber-500 to-rose-500" },
    { id: "stories" as const, label: t.prep.tabStories, icon: Star, color: "from-violet-500 to-indigo-500" },
    { id: "coach" as const, label: t.prep.tabCoach, icon: Globe, color: "from-cyan-500 to-emerald-500" },
  ];

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t.prep.title}</h1>
        <p className="text-sm text-[var(--text-secondary)] mt-1">{t.prep.subtitle}</p>
      </div>

      {/* Sub-navigation pills */}
      <div className="flex flex-wrap gap-2">
        {tabs.map((tb) => {
          const Icon = tb.icon;
          const active = subTab === tb.id;
          return (
            <button
              key={tb.id}
              onClick={() => setSubTab(tb.id)}
              className={`px-4 py-2.5 rounded-xl text-xs font-semibold inline-flex items-center gap-2 transition ${
                active
                  ? `bg-gradient-to-r ${tb.color} text-white shadow-lg`
                  : "glass-card text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {tb.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: QUESTION BANK */}
      {subTab === "questions" && (
        <div className="space-y-5">
          <div className="glass-card rounded-2xl p-5 space-y-4">
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              <input
                value={qRole}
                onChange={(e) => setQRole(e.target.value)}
                placeholder={t.common.role}
                className="ui-input px-3 py-2.5 text-xs"
              />
              <input
                value={qCompany}
                onChange={(e) => setQCompany(e.target.value)}
                placeholder={t.common.company}
                className="ui-input px-3 py-2.5 text-xs"
              />
              <select
                value={qSeniority}
                onChange={(e) => setQSeniority(e.target.value)}
                className="ui-input px-3 py-2.5 text-xs"
              >
                <option value="junior">Junior</option>
                <option value="mid">Pleno / Mid</option>
                <option value="senior">Sênior / Senior</option>
                <option value="staff">Staff / Lead</option>
                <option value="manager">Manager / Director</option>
              </select>
              <select
                value={qLang}
                onChange={(e) => setQLang(e.target.value)}
                className="ui-input px-3 py-2.5 text-xs"
              >
                <option value="pt-BR">Português (PT-BR)</option>
                <option value="en-US">English (EN-US)</option>
              </select>
              <select
                value={qResumeId}
                onChange={(e) => setQResumeId(e.target.value)}
                className="ui-input px-3 py-2.5 text-xs"
              >
                <option value="">{isPt ? "Currículo (opcional)" : "Resume (optional)"}</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title}
                  </option>
                ))}
              </select>
              <select
                value={qJobId}
                onChange={(e) => setQJobId(e.target.value)}
                className="ui-input px-3 py-2.5 text-xs"
              >
                <option value="">{isPt ? "Vaga (opcional)" : "Job (optional)"}</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title}
                  </option>
                ))}
              </select>
            </div>

            <button
              onClick={handleGenerateQuestions}
              disabled={busy === "gen-q"}
              className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-2"
            >
              {busy === "gen-q" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              {isPt ? "Gerar Banco de Perguntas Personalizado" : "Generate Tailored Question Bank"}
            </button>
          </div>

          <div className="space-y-3">
            {questions.map((q, idx) => (
              <motion.div
                key={idx}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.03 }}
                className="glass-card rounded-2xl p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400">
                    {q.category}
                  </span>
                  <span
                    className={`text-[10px] font-bold uppercase px-2.5 py-0.5 rounded-full ${
                      q.difficulty === "hard"
                        ? "bg-rose-500/15 text-rose-400"
                        : q.difficulty === "medium"
                          ? "bg-amber-500/15 text-amber-400"
                          : "bg-emerald-500/15 text-emerald-400"
                    }`}
                  >
                    {q.difficulty}
                  </span>
                </div>
                <h3 className="text-sm font-bold leading-snug">{q.question}</h3>
                <div className="grid md:grid-cols-3 gap-3 text-xs pt-1">
                  <div className="glass-subtle rounded-xl p-3">
                    <div className="text-[10px] font-bold uppercase text-cyan-400 mb-1">
                      {isPt ? "O que avaliam" : "Hidden Rubric"}
                    </div>
                    <p className="text-[var(--text-secondary)]">{q.what_they_evaluate}</p>
                  </div>
                  <div className="glass-subtle rounded-xl p-3">
                    <div className="text-[10px] font-bold uppercase text-rose-400 mb-1">
                      {isPt ? "Armadilhas" : "Pitfalls"}
                    </div>
                    <p className="text-[var(--text-secondary)]">{q.pitfalls}</p>
                  </div>
                  <div className="glass-subtle rounded-xl p-3 border border-emerald-500/20">
                    <div className="text-[10px] font-bold uppercase text-emerald-400 mb-1">
                      {isPt ? "Roteiro de Resposta" : "Answer Framework"}
                    </div>
                    <p className="text-[var(--text-secondary)]">{q.tailored_answer_framework}</p>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 2: STAR STORY BANK */}
      {subTab === "stories" && (
        <div className="grid lg:grid-cols-12 gap-5">
          {/* Add Story Form */}
          <div className="lg:col-span-5 glass-card rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-semibold text-violet-400 flex items-center gap-2">
              <Plus className="w-4 h-4" />
              {isPt ? "Nova História STAR (Usada no Copilot & Mock)" : "New STAR Story (Auto-RAG)"}
            </h3>
            <input
              value={sTitle}
              onChange={(e) => setSTitle(e.target.value)}
              placeholder={isPt ? "Título (ex: Redução de 60% na latência de API)" : "Title (e.g. Cut API latency by 60%)"}
              className="ui-input w-full px-3 py-2 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={sCategory}
                onChange={(e) => setSCategory(e.target.value)}
                className="ui-input px-3 py-2 text-xs"
              >
                <option value="leadership">Leadership / Ownership</option>
                <option value="architecture">Technical / Architecture</option>
                <option value="conflict">Conflict / Stakeholders</option>
                <option value="failure">Failure / Learning</option>
                <option value="impact">Business Impact / Growth</option>
              </select>
              <input
                value={sTags}
                onChange={(e) => setSTags(e.target.value)}
                placeholder="Tags (python, scale, aws)"
                className="ui-input px-3 py-2 text-xs"
              />
            </div>
            <textarea
              value={sSituation}
              onChange={(e) => setSSituation(e.target.value)}
              rows={2}
              placeholder="S — Situation / Contexto"
              className="ui-input w-full p-2.5 text-xs"
            />
            <textarea
              value={sTask}
              onChange={(e) => setSTask(e.target.value)}
              rows={2}
              placeholder="T — Task / Desafio"
              className="ui-input w-full p-2.5 text-xs"
            />
            <textarea
              value={sAction}
              onChange={(e) => setSAction(e.target.value)}
              rows={3}
              placeholder="A — Action / Suas decisões em 1ª pessoa"
              className="ui-input w-full p-2.5 text-xs"
            />
            <textarea
              value={sResult}
              onChange={(e) => setSResult(e.target.value)}
              rows={2}
              placeholder="R — Result / Impacto entregue"
              className="ui-input w-full p-2.5 text-xs"
            />
            <input
              value={sMetrics}
              onChange={(e) => setSMetrics(e.target.value)}
              placeholder={isPt ? "Métricas-chave (ex: -45% custo, 99.99% SLA)" : "Key metrics (e.g. -45% cost, 99.99% SLA)"}
              className="ui-input w-full px-3 py-2 text-xs"
            />
            <button
              onClick={handleCreateStory}
              disabled={busy === "save-story"}
              className="btn-primary w-full py-2.5 text-xs inline-flex items-center justify-center gap-1.5"
            >
              <Plus className="w-4 h-4" />
              {isPt ? "Salvar no Story Bank" : "Save to Story Bank"}
            </button>
          </div>

          {/* Saved Stories & Semantic RAG Match Tester */}
          <div className="lg:col-span-7 space-y-4">
            <div className="glass-card rounded-2xl p-4 space-y-2.5">
              <div className="text-xs font-semibold text-cyan-400 flex items-center gap-1.5">
                <Search className="w-3.5 h-3.5" />
                {isPt ? "Testar Busca Semântica (RAG) para uma Pergunta" : "Test Semantic RAG Story Match"}
              </div>
              <div className="flex gap-2">
                <input
                  value={matchQuery}
                  onChange={(e) => setMatchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleMatchStories()}
                  placeholder={isPt ? "Ex: Conte de um conflito difícil com produto..." : "e.g. Tell me about a tough disagreement..."}
                  className="ui-input flex-1 px-3 py-2 text-xs"
                />
                <button onClick={handleMatchStories} className="btn-secondary px-4 py-2 text-xs">
                  Match
                </button>
              </div>
              {matchedStories.length > 0 && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {matchedStories.map((ms) => (
                    <span
                      key={ms.id}
                      className="text-[11px] px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                    >
                      {ms.title} ({ms.relevance_score}%)
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-3">
              {stories.length === 0 ? (
                <div className="glass-card rounded-2xl p-6 text-xs text-[var(--text-muted)] text-center">
                  {isPt
                    ? "Cadastre seus melhores cases STAR ao lado. O Live Copilot e o Mock Interview puxam essas histórias automaticamente!"
                    : "Add your best STAR stories on the left. Live Copilot & Mock Interview retrieve them automatically!"}
                </div>
              ) : (
                stories.map((st) => (
                  <div key={st.id} className="glass-card rounded-2xl p-4 space-y-2 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="font-bold text-sm">{st.title}</span>
                        <span className="ml-2 text-[10px] px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-400">
                          {st.category}
                        </span>
                      </div>
                      <button
                        onClick={() => handleDeleteStory(st.id)}
                        className="text-[var(--text-muted)] hover:text-rose-400"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                    <div className="grid sm:grid-cols-2 gap-2 text-[11px] text-[var(--text-secondary)]">
                      <div><strong className="text-indigo-400">S:</strong> {st.situation}</div>
                      <div><strong className="text-cyan-400">T:</strong> {st.task}</div>
                      <div><strong className="text-violet-400">A:</strong> {st.action}</div>
                      <div><strong className="text-emerald-400">R:</strong> {st.result} {st.metrics}</div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: BILINGUAL COACH */}
      {subTab === "coach" && (
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="glass-card rounded-2xl p-5 space-y-3.5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-cyan-400">
                {isPt ? "Seu Rascunho de Resposta" : "Your Draft Answer"}
              </h3>
              <select
                value={coachDir}
                onChange={(e) => setCoachDir(e.target.value as "pt_to_en" | "en_to_pt")}
                className="ui-input px-2.5 py-1.5 text-xs"
              >
                <option value="pt_to_en">PT-BR → English (Global Interview)</option>
                <option value="en_to_pt">English → Português (PT-BR)</option>
              </select>
            </div>
            <input
              value={coachRole}
              onChange={(e) => setCoachRole(e.target.value)}
              placeholder={t.common.role}
              className="ui-input w-full px-3 py-2 text-xs"
            />
            <textarea
              value={coachText}
              onChange={(e) => setCoachText(e.target.value)}
              rows={9}
              placeholder={
                coachDir === "pt_to_en"
                  ? "Escreva como você responderia em português (ou em inglês rascunho) para lapidar para nível executivo internacional..."
                  : "Paste your English answer to polish into natural executive Brazilian Portuguese..."
              }
              className="ui-input w-full p-3 text-xs leading-relaxed"
            />
            <button
              onClick={handleCoach}
              disabled={busy === "coach" || !coachText.trim()}
              className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-2"
            >
              {busy === "coach" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Globe className="w-4 h-4" />}
              {isPt ? "Lapidar & Traduzir com Coach" : "Polish with Bilingual Coach"}
            </button>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-4">
            {!coachResult ? (
              <div className="h-full flex items-center justify-center text-xs text-[var(--text-muted)] text-center p-6">
                {isPt
                  ? "Receba versão polida, script falado de 60 segundos, correção de falsos cognatos e vocabulário executivo."
                  : "Get a polished executive version, 60-second spoken script, false-friend fixes, and power vocabulary."}
              </div>
            ) : (
              <>
                <div className="space-y-1.5">
                  <div className="text-[11px] font-bold uppercase text-emerald-400">
                    {isPt ? "Versão Polida" : "Polished Executive Answer"}
                  </div>
                  <p className="text-xs leading-relaxed p-3 rounded-xl bg-emerald-500/8 border border-emerald-500/20">
                    {coachResult.polished_answer}
                  </p>
                </div>
                <div className="space-y-1.5">
                  <div className="text-[11px] font-bold uppercase text-cyan-400">
                    {isPt ? "Versão Falada (60s)" : "60s Natural Spoken Script"}
                  </div>
                  <p className="text-xs leading-relaxed glass-subtle p-3 rounded-xl">
                    {coachResult.concise_spoken_version}
                  </p>
                </div>
                {coachResult.power_vocabulary?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {coachResult.power_vocabulary.map((v, i) => (
                      <span
                        key={i}
                        className="text-[11px] px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/25"
                      >
                        {v}
                      </span>
                    ))}
                  </div>
                )}
                {coachResult.false_friends_and_fixes?.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-bold uppercase text-amber-400">
                      {isPt ? "Ajustes Idiomáticos" : "Idiomatic Fixes"}
                    </div>
                    {coachResult.false_friends_and_fixes.map((ff, i) => (
                      <div key={i} className="glass-subtle rounded-lg p-2.5 text-[11px]">
                        <span className="line-through text-rose-400">{ff.original}</span>{" "}
                        → <span className="text-emerald-400 font-semibold">{ff.better}</span>
                        <span className="text-[var(--text-muted)]"> — {ff.why}</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

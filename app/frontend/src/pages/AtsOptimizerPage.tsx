import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  Globe,
  Loader2,
  Mail,
  Save,
  Sparkles,
  Upload,
  Wand2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ScoreRing } from "../components/ScoreRing";
import { api } from "../lib/api";
import { getCopy } from "../lib/i18n";
import type { ATSAnalysis, ATSOptimizeResult, JobItem, ResumeItem, UILanguage } from "../types";

interface AtsOptimizerPageProps {
  lang: UILanguage;
  onToast: (msg: string, tone?: "success" | "error" | "info") => void;
  onRefreshOverview: () => void;
}

const SAMPLE_RESUME_PT = `Lucas Mendes
São Paulo, SP | lucas.mendes@email.com | linkedin.com/in/lucasmendes | github.com/lucasmendes

Resumo Profissional
Engenheiro de Software Pleno com 4 anos de experiência desenvolvendo APIs e aplicações web em Python e React.

Experiência Profissional
Desenvolvedor Full Stack — FinTech Nova (2022 - Atual)
- Responsável por desenvolver APIs REST em Python com FastAPI e PostgreSQL para o módulo de pagamentos.
- Ajudei a migrar serviços para Docker e Kubernetes na AWS, reduzindo o tempo de deploy em 45%.
- Trabalhei com React e TypeScript no dashboard administrativo utilizado por 18.000 usuários mensais.

Desenvolvedor Backend — Studio Digital (2020 - 2022)
- Criei integrações de dados em Python e SQL com filas assíncronas e Redis.
- Implementei testes automatizados com pytest aumentando a cobertura de 30% para 82%.

Habilidades Técnicas
Python, FastAPI, PostgreSQL, Redis, Docker, React, TypeScript, Git, AWS, SQL

Formação Acadêmica
Bacharelado em Ciência da Computação — USP (2016 - 2020)`;

const SAMPLE_JOB_PT = `Engenheiro(a) de Software Sênior — Plataforma de IA & Pagamentos
Requisitos Obrigatórios:
- Sólida experiência em Python (FastAPI ou Django), arquitetura de microsserviços e APIs REST escaláveis.
- Domínio de PostgreSQL, Redis, Docker, Kubernetes (K8s) e AWS.
- Experiência prática com CI/CD (GitHub Actions), observabilidade (Prometheus/Grafana) e testes automatizados.
- Vivência com React/TypeScript ou colaboração próxima com times de frontend.
- Diferenciais: experiência com LLMs, RAG, Terraform e inglês avançado para atuar com times globais.`;

export function AtsOptimizerPage({ lang, onToast, onRefreshOverview }: AtsOptimizerPageProps) {
  const t = getCopy(lang);
  const isPt = lang === "pt-BR";
  const fileRef = useRef<HTMLInputElement | null>(null);
  const optimizedSectionRef = useRef<HTMLDivElement | null>(null);

  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState<string>("");
  const [selectedJobId, setSelectedJobId] = useState<string>("");

  const [resumeTitle, setResumeTitle] = useState("");
  const [resumeText, setResumeText] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [company, setCompany] = useState("");
  const [jobText, setJobText] = useState("");
  const [targetLang, setTargetLang] = useState<string>("auto");

  const [analysis, setAnalysis] = useState<ATSAnalysis | null>(null);
  const [optResult, setOptResult] = useState<ATSOptimizeResult | null>(null);
  const [editableOptimized, setEditableOptimized] = useState("");
  const [exportTemplate, setExportTemplate] = useState<"modern_indigo" | "executive">("modern_indigo");

  const [coverLetterData, setCoverLetterData] = useState<{
    cover_letter: string;
    recruiter_message: string;
    talking_points: string[];
  } | null>(null);

  const [busy, setBusy] = useState<string | null>(null);
  const [applyingSkill, setApplyingSkill] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [dupResumePrompt, setDupResumePrompt] = useState<{ title: string; nextTitle: string } | null>(null);
  const [dupJobPrompt, setDupJobPrompt] = useState<{ title: string; nextTitle: string } | null>(null);

  // Interactive User-Confirmed Suggestions state
  const [confirmedSkills, setConfirmedSkills] = useState<string[]>([]);
  const [selectedRecs, setSelectedRecs] = useState<number[]>([]);
  const [userNotes, setUserNotes] = useState("");
  const [targetPages, setTargetPages] = useState<number | null>(null);

  const loadLibrary = async () => {
    try {
      const [r, j] = await Promise.all([api.listResumes(), api.listJobs()]);
      setResumes(r);
      setJobs(j);
    } catch {
      // ignore initial empty state
    }
  };

  useEffect(() => {
    loadLibrary();
  }, []);

  const handleFileUpload = async (file: File) => {
    setBusy("upload");
    try {
      const created = await api.uploadResume(file, "", resumes.length === 0);
      setResumes((prev) => [created, ...prev]);
      setSelectedResumeId(created.id);
      setResumeTitle(created.title);
      setResumeText(created.raw_text);
      onToast(
        isPt
          ? `Currículo "${created.title}" importado com sucesso!`
          : `Resume "${created.title}" parsed successfully!`,
        "success"
      );
      onRefreshOverview();
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const getNextSequentialTitle = (base: string, existingTitles: string[]): string => {
    const cleaned = base.trim() || "Untitled";
    const lowSet = new Set(existingTitles.map((t) => t.trim().toLowerCase()));
    if (!lowSet.has(cleaned.toLowerCase())) return cleaned;
    const root = cleaned.replace(/\s*\(\d+\)\s*$/, "").trim();
    let n = 2;
    while (lowSet.has(`${root} (${n})`.toLowerCase())) n += 1;
    return `${root} (${n})`;
  };

  const executeSaveResume = async (replaceExisting: boolean) => {
    const baseTitle = resumeTitle.trim() || (isPt ? "Currículo Mestre" : "Master Resume");
    setBusy("save-resume");
    try {
      const saved = await api.createResume({
        title: baseTitle,
        raw_text: resumeText,
        language: targetLang === "auto" ? undefined : targetLang,
        is_master: resumes.length === 0,
        replace_existing: replaceExisting,
      });
      await loadLibrary();
      setSelectedResumeId(saved.id);
      setResumeTitle(saved.title);
      setDupResumePrompt(null);
      onToast(
        replaceExisting
          ? isPt
            ? `Currículo "${saved.title}" substituído!`
            : `Resume "${saved.title}" replaced!`
          : isPt
            ? `Currículo salvo como "${saved.title}"!`
            : `Resume saved as "${saved.title}"!`,
        "success"
      );
      onRefreshOverview();
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleSaveResume = async () => {
    if (!resumeText.trim()) return;
    const baseTitle = resumeTitle.trim() || (isPt ? "Currículo Mestre" : "Master Resume");
    const exists = resumes.some((r) => r.title.trim().toLowerCase() === baseTitle.toLowerCase());
    if (exists) {
      setDupResumePrompt({
        title: baseTitle,
        nextTitle: getNextSequentialTitle(baseTitle, resumes.map((r) => r.title)),
      });
      return;
    }
    await executeSaveResume(false);
  };

  const executeSaveJob = async (replaceExisting: boolean) => {
    const baseTitle = jobTitle.trim() || (isPt ? "Vaga Alvo" : "Target Role");
    setBusy("save-job");
    try {
      const saved = await api.createJob({
        title: baseTitle,
        company: company.trim(),
        description: jobText,
        language: targetLang === "auto" ? undefined : targetLang,
        replace_existing: replaceExisting,
      });
      await loadLibrary();
      setSelectedJobId(saved.id);
      setJobTitle(saved.title);
      setDupJobPrompt(null);
      onToast(
        replaceExisting
          ? isPt
            ? `Vaga "${saved.title}" substituída!`
            : `Job "${saved.title}" replaced!`
          : isPt
            ? `Vaga salva como "${saved.title}"!`
            : `Job saved as "${saved.title}"!`,
        "success"
      );
      onRefreshOverview();
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleSaveJob = async () => {
    if (!jobText.trim()) return;
    const baseTitle = jobTitle.trim() || (isPt ? "Vaga Alvo" : "Target Role");
    const exists = jobs.some(
      (j) =>
        j.title.trim().toLowerCase() === baseTitle.toLowerCase() &&
        j.company.trim().toLowerCase() === company.trim().toLowerCase()
    );
    if (exists) {
      setDupJobPrompt({
        title: baseTitle,
        nextTitle: getNextSequentialTitle(baseTitle, jobs.map((j) => j.title)),
      });
      return;
    }
    await executeSaveJob(false);
  };

  const handleAnalyze = async () => {
    if (!resumeText.trim()) {
      onToast(isPt ? "Cole ou faça upload de um currículo primeiro." : "Upload or paste a resume first.", "error");
      return;
    }
    setBusy("analyze");
    try {
      const res = await api.analyzeATS({
        resume_text: resumeText,
        job_description: jobText,
        target_role: jobTitle,
        resume_id: selectedResumeId || null,
        job_id: selectedJobId || null,
        language: targetLang === "auto" ? undefined : targetLang,
      });
      setAnalysis(res.analysis);
      setConfirmedSkills([]);
      setSelectedRecs([]);
      onRefreshOverview();
      onToast(
        isPt
          ? `Análise ATS concluída: ${res.analysis.overall_score}/100`
          : `ATS Analysis complete: ${res.analysis.overall_score}/100`,
        "success"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleOptimize = async () => {
    if (!resumeText.trim() || !jobText.trim()) {
      onToast(
        isPt ? "Preencha currículo e descrição da vaga para otimizar." : "Provide both resume and job description.",
        "error"
      );
      return;
    }
    setBusy("optimize");
    try {
      const res = await api.optimizeATS({
        resume_text: resumeText,
        job_description: jobText,
        target_role: jobTitle,
        resume_id: selectedResumeId || null,
        job_id: selectedJobId || null,
        language: targetLang === "auto" ? undefined : targetLang,
      });
      setOptResult(res);
      setAnalysis(res.after_analysis);
      setEditableOptimized(res.optimization.optimized_resume_markdown || resumeText);
      onRefreshOverview();
      onToast(
        res.used_ai
          ? isPt
            ? `Currículo otimizado com IA (${res.before_score} → ${res.after_score})!`
            : `AI Optimization complete (${res.before_score} → ${res.after_score})!`
          : isPt
            ? "Blueprint ATS offline gerado. Conecte Ollama/BYOK na Central de IA para reescrita completa."
            : "Offline ATS blueprint ready. Connect Ollama/BYOK in AI Hub for full rewrite.",
        res.used_ai ? "success" : "info"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const toggleSkillConfirm = (skill: string) => {
    setConfirmedSkills((prev) =>
      prev.includes(skill) ? prev.filter((s) => s !== skill) : [...prev, skill]
    );
  };

  const toggleRecSelect = (idx: number) => {
    setSelectedRecs((prev) =>
      prev.includes(idx) ? prev.filter((i) => i !== idx) : [...prev, idx]
    );
  };

  const handleApplySuggestions = async (
    overrideSkills?: string[],
    overrideRecs?: Array<{ category: string; title: string; detail: string }>
  ) => {
    const looksLikeMock =
      editableOptimized.includes("email@example.com") ||
      editableOptimized.includes("(555) 123-4567") ||
      editableOptimized.includes("LinkedIn.com/in/yourname");
    const sourceText = !looksLikeMock && editableOptimized ? editableOptimized : resumeText;
    if (!sourceText.trim() || !analysis) return;

    const skillsToApply = overrideSkills ?? confirmedSkills;
    const recsToApply =
      overrideRecs ?? selectedRecs.map((i) => analysis.recommendations[i]).filter(Boolean);

    if (skillsToApply.length === 0 && recsToApply.length === 0) {
      onToast(
        isPt
          ? "Selecione pelo menos uma skill confirmada ou recomendação para aplicar."
          : "Select at least one confirmed skill or recommendation to apply.",
        "info"
      );
      return;
    }

    setBusy("apply-suggestions");
    if (overrideSkills && overrideSkills.length === 1 && (!overrideRecs || overrideRecs.length === 0)) {
      setApplyingSkill(overrideSkills[0]);
      onToast(
        isPt
          ? `Incluindo "${overrideSkills[0]}" no currículo com IA...`
          : `Adding "${overrideSkills[0]}" to resume with AI...`,
        "info"
      );
    } else {
      onToast(
        isPt ? "Aplicando alterações confirmadas com IA..." : "Applying confirmed changes with AI...",
        "info"
      );
    }
    try {
      const res = await api.applyATSSuggestions({
        resume_text: sourceText,
        job_description: jobText,
        target_role: jobTitle,
        confirmed_skills: skillsToApply,
        applied_recommendations: recsToApply,
        target_pages: targetPages,
        user_notes: userNotes,
        resume_id: selectedResumeId || null,
        job_id: selectedJobId || null,
        language: targetLang === "auto" ? undefined : targetLang,
      });
      // Keep remaining unconfirmed skills visible if the user confirmed only one
      const prevRemaining = (optResult?.optimization.confirmation_needed || []).filter(
        (item) => !skillsToApply.includes(item.skill)
      );
      if (
        (!res.optimization.confirmation_needed || res.optimization.confirmation_needed.length === 0) &&
        prevRemaining.length > 0
      ) {
        res.optimization.confirmation_needed = prevRemaining;
      }
      setOptResult(res);
      setAnalysis(res.after_analysis);
      setEditableOptimized(res.optimization.optimized_resume_markdown || sourceText);
      setConfirmedSkills([]);
      setSelectedRecs([]);
      onRefreshOverview();
      setTimeout(() => {
        optimizedSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 150);
      onToast(
        res.used_ai
          ? isPt
            ? `Sugestões aplicadas com IA (${res.before_score} → ${res.after_score})!`
            : `Suggestions applied with AI (${res.before_score} → ${res.after_score})!`
          : isPt
            ? "Skills confirmadas adicionadas ao currículo!"
            : "Confirmed skills added to resume!",
        "success"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
      setApplyingSkill(null);
    }
  };

  const handleTranslate = async (toLang: "en-US" | "pt-BR") => {
    const source = editableOptimized || resumeText;
    if (!source.trim()) return;
    setBusy("translate");
    try {
      const res = await api.translateResume({
        resume_text: source,
        target_language: toLang,
        target_role: jobTitle,
      });
      if (res.ok) {
        setEditableOptimized(res.translated_markdown);
        onToast(
          toLang === "en-US"
            ? "Currículo localizado para Inglês!"
            : "Currículo localizado para Português!",
          "success"
        );
      } else {
        onToast(
          isPt
            ? "Conecte um motor LLM (Ollama ou BYOK) na Central de IA para tradução."
            : "Connect an LLM engine (Ollama or BYOK) in AI Hub to translate.",
          "info"
        );
      }
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleCoverLetter = async () => {
    if (!resumeText.trim() || !jobText.trim()) return;
    setBusy("cover");
    try {
      const res = await api.generateCoverLetter({
        resume_text: editableOptimized || resumeText,
        job_description: jobText,
        company,
        role_title: jobTitle || "Target Role",
        language:
          targetLang === "auto"
            ? analysis?.resume_language || lang
            : targetLang,
      });
      setCoverLetterData(res);
      onToast(isPt ? "Cover Letter & Pitch gerados!" : "Cover Letter & Pitch generated!", "success");
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleExport = async (fmt: "pdf" | "docx") => {
    const md = editableOptimized || resumeText;
    if (!md.trim()) return;
    setBusy(`export-${fmt}`);
    try {
      const fname = (jobTitle || resumeTitle || "resume_ats").toLowerCase().replace(/\s+/g, "_");
      await api.exportResumeFile(fmt, md, fname, exportTemplate);
      onToast(`${fmt.toUpperCase()} ATS exportado!`, "success");
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const loadSample = () => {
    setResumeTitle("Lucas Mendes - Full Stack");
    setResumeText(SAMPLE_RESUME_PT);
    setJobTitle("Engenheiro de Software Sênior");
    setCompany("NovaPay AI");
    setJobText(SAMPLE_JOB_PT);
    onToast(isPt ? "Exemplo carregado! Clique em Analisar ou Otimizar." : "Sample loaded!", "info");
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t.ats.title}</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">{t.ats.subtitle}</p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={loadSample} className="btn-secondary px-3 py-2 text-xs">
            {isPt ? "Carregar Exemplo" : "Load Sample"}
          </button>
          <select
            value={targetLang}
            onChange={(e) => setTargetLang(e.target.value)}
            className="ui-input px-3 py-2 text-xs font-medium"
          >
            <option value="auto">
              {isPt ? "Auto (Idioma do CV)" : "Auto (CV Language)"}
            </option>
            <option value="pt-BR">Português (PT-BR)</option>
            <option value="en-US">English (EN-US)</option>
          </select>
        </div>
      </div>

      {/* Dual Input Workspace */}
      <div className="grid lg:grid-cols-2 gap-5">
        {/* Left: Resume Panel */}
        <div className="glass-card rounded-2xl p-5 space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold flex items-center gap-2">
              <FileText className="w-4 h-4 text-indigo-400" />
              {t.common.resume}
            </span>
            <div className="flex items-center gap-2">
              {resumes.length > 0 && (
                <select
                  value={selectedResumeId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setSelectedResumeId(id);
                    const found = resumes.find((r) => r.id === id);
                    if (found) {
                      setResumeTitle(found.title);
                      setResumeText(found.raw_text);
                    }
                  }}
                  className="ui-input px-2.5 py-1.5 text-xs max-w-[165px]"
                >
                  <option value="">{isPt ? "Salvos..." : "Saved..."}</option>
                  {resumes.map((r) => {
                    const dupCount = resumes.filter(
                      (x) => x.title.trim().toLowerCase() === r.title.trim().toLowerCase()
                    ).length;
                    const stamp = r.updated_at ? r.updated_at.slice(5, 16).replace("T", " ") : "";
                    return (
                      <option key={r.id} value={r.id}>
                        {dupCount > 1 && stamp ? `${r.title} (${stamp})` : r.title}
                      </option>
                    );
                  })}
                </select>
              )}
              <button
                onClick={handleSaveResume}
                disabled={!resumeText.trim() || busy === "save-resume"}
                className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
              >
                <Save className="w-3.5 h-3.5 text-emerald-400" />
                {t.common.save}
              </button>
            </div>
          </div>

          {/* Drag & Drop File Upload */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              const f = e.dataTransfer.files?.[0];
              if (f) handleFileUpload(f);
            }}
            onClick={() => fileRef.current?.click()}
            className={`cursor-pointer rounded-xl border border-dashed px-4 py-3 text-center transition ${
              dragActive
                ? "border-cyan-400 bg-cyan-500/10"
                : "border-indigo-400/30 hover:border-indigo-400/60 bg-indigo-500/5"
            }`}
          >
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx,.txt,.md"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleFileUpload(f);
              }}
            />
            <div className="flex items-center justify-center gap-2 text-xs font-medium text-indigo-300">
              {busy === "upload" ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Upload className="w-4 h-4 text-cyan-400" />
              )}
              {t.ats.uploadDrop}
            </div>
          </div>

          <input
            value={resumeTitle}
            onChange={(e) => {
              setResumeTitle(e.target.value);
              setDupResumePrompt(null);
            }}
            placeholder={isPt ? "Título do currículo (ex: CV Engenheiro Sênior)" : "Resume title"}
            className="ui-input w-full px-3 py-2 text-xs"
          />

          {dupResumePrompt && (
            <div className="rounded-xl p-3 bg-amber-500/10 border border-amber-500/35 text-xs space-y-2">
              <div className="text-amber-300 font-medium">
                {isPt
                  ? `Já existe "${dupResumePrompt.title}". Substituir ou salvar como "${dupResumePrompt.nextTitle}"?`
                  : `"${dupResumePrompt.title}" already exists. Replace or save as "${dupResumePrompt.nextTitle}"?`}
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => executeSaveResume(true)}
                  className="px-2.5 py-1 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/40 hover:bg-amber-500/35 font-semibold"
                >
                  {isPt ? "Substituir existente" : "Replace existing"}
                </button>
                <button
                  type="button"
                  onClick={() => executeSaveResume(false)}
                  className="px-2.5 py-1 rounded-lg bg-indigo-500/20 text-indigo-300 border border-indigo-400/40 hover:bg-indigo-500/35 font-semibold"
                >
                  {isPt ? `Salvar como "${dupResumePrompt.nextTitle}"` : `Save as "${dupResumePrompt.nextTitle}"`}
                </button>
                <button
                  type="button"
                  onClick={() => setDupResumePrompt(null)}
                  className="px-2 py-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  {t.common.cancel}
                </button>
              </div>
            </div>
          )}

          <textarea
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            rows={10}
            placeholder={t.ats.pasteResume}
            className="ui-input w-full p-3 text-xs font-mono leading-relaxed resize-y"
          />
        </div>

        {/* Right: Target Job Panel */}
        <div className="glass-card rounded-2xl p-5 space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyan-400" />
              {t.common.job}
            </span>
            <div className="flex items-center gap-2">
              {jobs.length > 0 && (
                <select
                  value={selectedJobId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setSelectedJobId(id);
                    const found = jobs.find((j) => j.id === id);
                    if (found) {
                      setJobTitle(found.title);
                      setCompany(found.company);
                      setJobText(found.description);
                    }
                  }}
                  className="ui-input px-2.5 py-1.5 text-xs max-w-[165px]"
                >
                  <option value="">{isPt ? "Vagas salvas..." : "Saved jobs..."}</option>
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.title} {j.company ? `@ ${j.company}` : ""}
                    </option>
                  ))}
                </select>
              )}
              <button
                onClick={handleSaveJob}
                disabled={!jobText.trim() || busy === "save-job"}
                className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
              >
                <Save className="w-3.5 h-3.5 text-cyan-400" />
                {t.common.save}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <input
              value={jobTitle}
              onChange={(e) => {
                setJobTitle(e.target.value);
                setDupJobPrompt(null);
              }}
              placeholder={t.common.role}
              className="ui-input px-3 py-2 text-xs"
            />
            <input
              value={company}
              onChange={(e) => {
                setCompany(e.target.value);
                setDupJobPrompt(null);
              }}
              placeholder={t.common.company}
              className="ui-input px-3 py-2 text-xs"
            />
          </div>

          {dupJobPrompt && (
            <div className="rounded-xl p-3 bg-amber-500/10 border border-amber-500/35 text-xs space-y-2">
              <div className="text-amber-300 font-medium">
                {isPt
                  ? `Já existe "${dupJobPrompt.title}". Substituir ou salvar como "${dupJobPrompt.nextTitle}"?`
                  : `"${dupJobPrompt.title}" already exists. Replace or save as "${dupJobPrompt.nextTitle}"?`}
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => executeSaveJob(true)}
                  className="px-2.5 py-1 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/40 hover:bg-amber-500/35 font-semibold"
                >
                  {isPt ? "Substituir existente" : "Replace existing"}
                </button>
                <button
                  type="button"
                  onClick={() => executeSaveJob(false)}
                  className="px-2.5 py-1 rounded-lg bg-indigo-500/20 text-indigo-300 border border-indigo-400/40 hover:bg-indigo-500/35 font-semibold"
                >
                  {isPt ? `Salvar como "${dupJobPrompt.nextTitle}"` : `Save as "${dupJobPrompt.nextTitle}"`}
                </button>
                <button
                  type="button"
                  onClick={() => setDupJobPrompt(null)}
                  className="px-2 py-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  {t.common.cancel}
                </button>
              </div>
            </div>
          )}

          <textarea
            value={jobText}
            onChange={(e) => setJobText(e.target.value)}
            rows={12}
            placeholder={t.ats.pasteJob}
            className="ui-input w-full p-3 text-xs leading-relaxed resize-y"
          />
        </div>
      </div>

      {/* Action Bar */}
      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleAnalyze}
            disabled={!!busy}
            className="btn-secondary px-4 py-2.5 text-xs font-semibold inline-flex items-center gap-2 border-cyan-500/35 hover:border-cyan-400"
          >
            {busy === "analyze" ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4 text-cyan-400" />}
            {t.ats.analyzeBtn}
          </button>

          <button
            onClick={handleOptimize}
            disabled={!!busy}
            className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-2"
          >
            {busy === "optimize" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
            {t.ats.optimizeBtn}
          </button>

          <button
            onClick={() => handleTranslate("en-US")}
            disabled={!!busy || !resumeText.trim()}
            className="btn-secondary px-3.5 py-2.5 text-xs inline-flex items-center gap-1.5"
          >
            <Globe className="w-3.5 h-3.5 text-indigo-400" />
            {t.ats.translateEn}
          </button>

          <button
            onClick={() => handleTranslate("pt-BR")}
            disabled={!!busy || !resumeText.trim()}
            className="btn-secondary px-3.5 py-2.5 text-xs inline-flex items-center gap-1.5"
          >
            <Globe className="w-3.5 h-3.5 text-emerald-400" />
            {t.ats.translatePt}
          </button>

          <button
            onClick={handleCoverLetter}
            disabled={!!busy || !resumeText.trim() || !jobText.trim()}
            className="btn-secondary px-3.5 py-2.5 text-xs inline-flex items-center gap-1.5"
          >
            {busy === "cover" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Mail className="w-3.5 h-3.5 text-violet-400" />}
            {t.ats.coverLetterBtn}
          </button>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={exportTemplate}
            onChange={(e) => setExportTemplate(e.target.value as "modern_indigo" | "executive")}
            className="ui-input px-2.5 py-2 text-xs"
          >
            <option value="modern_indigo">Modern Indigo ATS</option>
            <option value="executive">Executive Classic ATS</option>
          </select>
          <button
            onClick={() => handleExport("pdf")}
            disabled={!resumeText.trim() && !editableOptimized.trim()}
            className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5 text-rose-400" /> PDF
          </button>
          <button
            onClick={() => handleExport("docx")}
            disabled={!resumeText.trim() && !editableOptimized.trim()}
            className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5 text-indigo-400" /> DOCX
          </button>
        </div>
      </div>

      {/* ATS Score & 5-Axis Analysis Dashboard */}
      {analysis && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-5"
        >
          <div className="glass-card rounded-3xl p-6">
            <div className="flex flex-col lg:flex-row items-center gap-7">
              <div className="flex flex-col items-center gap-2 shrink-0">
                <ScoreRing score={analysis.overall_score} size={136} strokeWidth={11} sublabel="ATS SCORE" />
                <span className="text-xs font-semibold text-center text-cyan-400">{analysis.tier}</span>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-400/25">
                  CV: {analysis.resume_language} • JD: {analysis.job_language}
                </span>
                {optResult && optResult.score_delta !== 0 && (
                  <span
                    className={`text-[11px] font-mono px-2.5 py-0.5 rounded-full ${
                      optResult.score_delta > 0
                        ? "bg-emerald-500/15 text-emerald-400"
                        : "bg-amber-500/15 text-amber-400"
                    }`}
                  >
                    {optResult.before_score} → {optResult.after_score} ({optResult.score_delta > 0 ? "+" : ""}
                    {optResult.score_delta})
                  </span>
                )}
                {optResult?.ai_meta && (
                  <span className="text-[10px] font-mono text-[var(--text-muted)]">
                    {optResult.used_ai
                      ? `⚡ ${optResult.ai_meta.provider}/${optResult.ai_meta.model}`
                      : `⚠ offline fallback`}
                  </span>
                )}
              </div>

              <div className="flex-1 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4 w-full">
                {analysis.dimensions.map((d) => (
                  <div key={d.key} className="glass-subtle rounded-2xl p-3 flex flex-col items-center">
                    <ScoreRing score={d.score} size={74} strokeWidth={7} label={d.label} />
                    <span className="text-[10px] text-[var(--text-muted)] mt-1">{d.weight}%</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Keyword Pills */}
            <div className="grid md:grid-cols-2 gap-4 mt-6 pt-5 border-t border-[var(--border-subtle)]">
              <div className="space-y-2">
                <div className="text-xs font-semibold text-emerald-400 flex items-center justify-between">
                  <span>{t.ats.matchedSkills}</span>
                  <span className="font-mono">{analysis.keywords.matched_skills.length}</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {analysis.keywords.matched_skills.map((s) => (
                    <span
                      key={s}
                      className="text-[11px] px-2.5 py-1 rounded-full bg-emerald-500/12 text-emerald-400 border border-emerald-500/25"
                    >
                      ✓ {s}
                    </span>
                  ))}
                  {analysis.keywords.matched_domain_terms.slice(0, 8).map((s) => (
                    <span
                      key={s}
                      className="text-[11px] px-2.5 py-1 rounded-full bg-cyan-500/12 text-cyan-300 border border-cyan-500/25"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold text-rose-400 flex items-center justify-between">
                  <span>
                    {t.ats.missingSkills}{" "}
                    <span className="font-normal text-[10px] text-[var(--text-muted)]">
                      ({isPt ? "clique p/ confirmar que domina" : "click to confirm you have it"})
                    </span>
                  </span>
                  <span className="font-mono">{analysis.keywords.missing_skills.length}</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {analysis.keywords.missing_skills.map((s) => {
                    const picked = confirmedSkills.includes(s);
                    return (
                      <button
                        key={s}
                        type="button"
                        onClick={() => toggleSkillConfirm(s)}
                        className={`text-[11px] px-2.5 py-1 rounded-full border transition ${
                          picked
                            ? "bg-emerald-500/20 text-emerald-300 border-emerald-400/60 font-semibold shadow-sm"
                            : "bg-rose-500/12 text-rose-400 border-rose-500/25 hover:border-rose-400/60"
                        }`}
                      >
                        {picked ? `✓ ${s}` : `+ ${s}`}
                      </button>
                    );
                  })}
                  {analysis.keywords.missing_domain_terms.slice(0, 8).map((s) => {
                    const picked = confirmedSkills.includes(s);
                    return (
                      <button
                        key={s}
                        type="button"
                        onClick={() => toggleSkillConfirm(s)}
                        className={`text-[11px] px-2.5 py-1 rounded-full border transition ${
                          picked
                            ? "bg-emerald-500/20 text-emerald-300 border-emerald-400/60 font-semibold"
                            : "bg-amber-500/12 text-amber-400 border-amber-500/25 hover:border-amber-400/60"
                        }`}
                      >
                        {picked ? `✓ ${s}` : `+ ${s}`}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Prioritized Recommendations (Interactive Auto-Apply) */}
            {analysis.recommendations.length > 0 && (
              <div className="mt-5 space-y-3">
                <div className="grid md:grid-cols-2 gap-3">
                  {analysis.recommendations.map((rec, i) => {
                    const checked = selectedRecs.includes(i);
                    return (
                      <div
                        key={i}
                        className={`rounded-xl p-3.5 border text-xs transition flex flex-col justify-between gap-2.5 ${
                          checked
                            ? "bg-indigo-500/15 border-indigo-400/60 shadow-sm"
                            : rec.priority === "high"
                              ? "bg-rose-500/8 border-rose-500/25"
                              : "bg-indigo-500/8 border-indigo-500/25"
                        }`}
                      >
                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <label className="font-semibold flex items-center gap-2 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() => toggleRecSelect(i)}
                                className="accent-indigo-500 w-3.5 h-3.5 rounded"
                              />
                              <AlertTriangle
                                className={`w-3.5 h-3.5 shrink-0 ${
                                  rec.priority === "high" ? "text-rose-400" : "text-amber-400"
                                }`}
                              />
                              <span>{rec.title}</span>
                            </label>
                            <button
                              type="button"
                              disabled={!!busy}
                              onClick={() =>
                                handleApplySuggestions(
                                  rec.category === "keywords" && confirmedSkills.length > 0
                                    ? confirmedSkills
                                    : [],
                                  [rec]
                                )
                              }
                              className="shrink-0 px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-indigo-500/20 text-indigo-300 border border-indigo-400/35 hover:bg-indigo-500/35 transition inline-flex items-center gap-1"
                            >
                              <Wand2 className="w-3 h-3" />
                              {isPt ? "Auto-aplicar" : "Auto-apply"}
                            </button>
                          </div>
                          <p className="text-[var(--text-secondary)] mt-1.5 leading-relaxed pl-5">
                            {rec.detail}
                          </p>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Confirmation Execution Bar */}
                {(confirmedSkills.length > 0 || selectedRecs.length > 0) && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="glass-subtle rounded-2xl p-4 border border-emerald-500/35 space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-emerald-400">
                        {isPt
                          ? `Pronto para aplicar: ${confirmedSkills.length} skill(s) confirmada(s) e ${selectedRecs.length} recomendação(ões)`
                          : `Ready to apply: ${confirmedSkills.length} confirmed skill(s) and ${selectedRecs.length} recommendation(s)`}
                      </span>
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] text-[var(--text-muted)]">
                          {isPt ? "Tamanho alvo:" : "Target length:"}
                        </span>
                        <select
                          value={targetPages ?? ""}
                          onChange={(e) =>
                            setTargetPages(e.target.value ? Number(e.target.value) : null)
                          }
                          className="ui-input px-2.5 py-1 text-[11px]"
                        >
                          <option value="">{isPt ? "Automático" : "Auto"}</option>
                          <option value="1">{isPt ? "Condensar p/ 1 página" : "Condense to 1 page"}</option>
                          <option value="2">{isPt ? "Condensar p/ 1–2 páginas" : "Condense to 1–2 pages"}</option>
                        </select>
                      </div>
                    </div>

                    <div className="flex flex-col sm:flex-row gap-2.5">
                      <input
                        value={userNotes}
                        onChange={(e) => setUserNotes(e.target.value)}
                        placeholder={
                          isPt
                            ? "Contexto opcional (ex: usei GCP e TypeScript nos projetos da empresa X)..."
                            : "Optional context (e.g. used GCP & TypeScript on project X)..."
                        }
                        className="ui-input flex-1 px-3 py-2 text-xs"
                      />
                      <button
                        type="button"
                        disabled={!!busy}
                        onClick={() => handleApplySuggestions()}
                        className="btn-primary px-5 py-2 text-xs inline-flex items-center justify-center gap-2 shrink-0"
                      >
                        {busy === "apply-suggestions" ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <Sparkles className="w-4 h-4" />
                        )}
                        {busy === "apply-suggestions"
                          ? isPt
                            ? "Aplicando com IA (~15–40s)..."
                            : "Applying with AI (~15–40s)..."
                          : isPt
                            ? "Aplicar Selecionados com IA"
                            : "Apply Selected with AI"}
                      </button>
                    </div>
                  </motion.div>
                )}
              </div>
            )}
          </div>

          {/* Requirement-by-Requirement Semantic Coverage */}
          {analysis.requirement_matches.length > 0 && (
            <div className="glass-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">{t.ats.requirementsTitle}</h3>
                <span className="text-[11px] font-mono text-[var(--text-muted)]">
                  Engine: {analysis.embedding_backend}
                </span>
              </div>
              <div className="space-y-2">
                {analysis.requirement_matches.map((rm, idx) => (
                  <div key={idx} className="glass-subtle rounded-xl p-3 flex items-start justify-between gap-4">
                    <div className="space-y-1">
                      <div className="text-xs font-medium">{rm.requirement}</div>
                      {rm.best_evidence && (
                        <div className="text-[11px] text-[var(--text-muted)]">
                          ↳ {rm.best_evidence}
                        </div>
                      )}
                    </div>
                    <span
                      className={`shrink-0 text-[11px] font-mono font-semibold px-2.5 py-1 rounded-full ${
                        rm.status === "matched"
                          ? "bg-emerald-500/15 text-emerald-400"
                          : rm.status === "partial"
                            ? "bg-amber-500/15 text-amber-400"
                            : "bg-rose-500/15 text-rose-400"
                      }`}
                    >
                      {rm.score}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </motion.div>
      )}

      {/* AI Optimization Diff & Exportable Canvas */}
      {(optResult || editableOptimized) && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-5"
        >
          {/* Bullet Improvements Side-by-Side Diff */}
          {optResult?.optimization.bullet_improvements &&
            optResult.optimization.bullet_improvements.length > 0 && (
              <div className="glass-card rounded-2xl p-5 space-y-3">
                <h3 className="text-sm font-semibold text-indigo-400">{t.ats.diffTitle}</h3>
                <div className="space-y-3">
                  {optResult.optimization.bullet_improvements.map((b, i) => (
                    <div key={i} className="glass-subtle rounded-xl p-4 space-y-2">
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-400">
                        {b.section}
                      </div>
                      <div className="grid md:grid-cols-2 gap-3 text-xs">
                        <div className="rounded-lg p-3 bg-rose-500/8 border border-rose-500/20 text-[var(--text-secondary)]">
                          <div className="text-[10px] font-bold uppercase text-rose-400 mb-1">Before</div>
                          {b.before}
                        </div>
                        <div className="rounded-lg p-3 bg-emerald-500/8 border border-emerald-500/25">
                          <div className="text-[10px] font-bold uppercase text-emerald-400 mb-1 flex items-center gap-1">
                            <ArrowRight className="w-3 h-3" /> After (ATS)
                          </div>
                          {b.after}
                        </div>
                      </div>
                      <div className="text-[11px] text-[var(--text-muted)]">💡 {b.reason}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

          {/* Truth-Preserving Confirmation Cards (1-click confirm & apply) */}
          {optResult?.optimization.confirmation_needed &&
            optResult.optimization.confirmation_needed.length > 0 && (
              <div className="glass-card rounded-2xl p-5 border border-amber-500/25 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-amber-400">{t.ats.confirmTitle}</h3>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {isPt ? "Clique para confirmar e incluir no currículo" : "Click to confirm & add to resume"}
                  </span>
                </div>
                <div className="grid md:grid-cols-2 gap-2.5">
                  {optResult.optimization.confirmation_needed.map((c, idx) => (
                    <div
                      key={idx}
                      className="glass-subtle rounded-xl p-3 text-xs flex items-start justify-between gap-3"
                    >
                      <div>
                        <span className="font-semibold text-amber-300">{c.skill}:</span>{" "}
                        <span className="text-[var(--text-secondary)]">{c.suggestion}</span>
                      </div>
                      <button
                        type="button"
                        disabled={!!busy}
                        onClick={() => handleApplySuggestions([c.skill], [])}
                        className="shrink-0 px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/35 hover:bg-emerald-500/35 transition inline-flex items-center gap-1 disabled:opacity-60"
                      >
                        {applyingSkill === c.skill ? (
                          <>
                            <Loader2 className="w-3 h-3 animate-spin" />
                            {isPt ? "Incluindo..." : "Adding..."}
                          </>
                        ) : isPt ? (
                          "Confirmar & Incluir"
                        ) : (
                          "Confirm & Add"
                        )}
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

          {/* Final Editable ATS Markdown Canvas */}
          <div ref={optimizedSectionRef} className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-emerald-400" />
                {t.ats.optimizedMd}
              </h3>
              <div className="flex flex-wrap items-center gap-2">
                {resumeText && editableOptimized !== resumeText && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditableOptimized(resumeText);
                      onToast(
                        isPt ? "Texto restaurado para o CV original!" : "Restored to original CV!",
                        "info"
                      );
                    }}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    {isPt ? "Restaurar Original" : "Restore Original"}
                  </button>
                )}
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(editableOptimized);
                    onToast(t.common.copied, "success");
                  }}
                  className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
                >
                  <Copy className="w-3.5 h-3.5" /> {t.common.copy}
                </button>
                <button
                  onClick={() => handleExport("pdf")}
                  className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5" /> {t.ats.exportPdf}
                </button>
                <button
                  onClick={() => handleExport("docx")}
                  className="btn-secondary px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5 text-indigo-400" /> {t.ats.exportDocx}
                </button>
              </div>
            </div>
            <textarea
              value={editableOptimized}
              onChange={(e) => setEditableOptimized(e.target.value)}
              rows={16}
              className="ui-input w-full p-4 text-xs font-mono leading-relaxed"
            />
          </div>
        </motion.div>
      )}

      {/* Cover Letter & Recruiter Outreach */}
      {coverLetterData && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="grid lg:grid-cols-3 gap-4"
        >
          <div className="lg:col-span-2 glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-violet-400">Cover Letter</h3>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(coverLetterData.cover_letter);
                  onToast(t.common.copied, "success");
                }}
                className="btn-secondary px-2.5 py-1 text-xs inline-flex items-center gap-1"
              >
                <Copy className="w-3 h-3" /> {t.common.copy}
              </button>
            </div>
            <p className="text-xs whitespace-pre-wrap leading-relaxed text-[var(--text-secondary)]">
              {coverLetterData.cover_letter}
            </p>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-cyan-400">LinkedIn / Recruiter Pitch</h3>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(coverLetterData.recruiter_message);
                  onToast(t.common.copied, "success");
                }}
                className="btn-secondary px-2.5 py-1 text-xs inline-flex items-center gap-1"
              >
                <Copy className="w-3 h-3" /> {t.common.copy}
              </button>
            </div>
            <p className="text-xs whitespace-pre-wrap leading-relaxed text-[var(--text-secondary)]">
              {coverLetterData.recruiter_message || "—"}
            </p>
            {coverLetterData.talking_points?.length > 0 && (
              <ul className="space-y-1 pt-2 border-t border-[var(--border-subtle)] text-[11px] text-[var(--text-muted)] list-disc pl-4">
                {coverLetterData.talking_points.map((pt, i) => (
                  <li key={i}>{pt}</li>
                ))}
              </ul>
            )}
          </div>
        </motion.div>
      )}
    </div>
  );
}

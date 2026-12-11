import { motion } from "framer-motion";
import {
  Award,
  Code2,
  Loader2,
  Mic,
  MicOff,
  Play,
  Send,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AudioWaveform } from "../components/AudioWaveform";
import { ScoreRing } from "../components/ScoreRing";
import { api, streamPostSSE } from "../lib/api";
import { getCopy } from "../lib/i18n";
import type { JobItem, MockSession, ResumeItem, UILanguage } from "../types";

interface MockInterviewPageProps {
  lang: UILanguage;
  onToast: (msg: string, tone?: "success" | "error" | "info") => void;
  onRefreshOverview: () => void;
}

export function MockInterviewPage({ lang, onToast, onRefreshOverview }: MockInterviewPageProps) {
  const t = getCopy(lang);
  const isPt = lang === "pt-BR";

  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [sessions, setSessions] = useState<MockSession[]>([]);
  const [active, setActive] = useState<MockSession | null>(null);

  // Setup fields
  const [roleTitle, setRoleTitle] = useState(isPt ? "Engenheiro de Software Sênior" : "Senior Software Engineer");
  const [company, setCompany] = useState("");
  const [interviewType, setInterviewType] = useState("behavioral");
  const [seniority, setSeniority] = useState("senior");
  const [style, setStyle] = useState("balanced");
  const [interviewLang, setInterviewLang] = useState<string>(lang);
  const [resumeId, setResumeId] = useState("");
  const [jobId, setJobId] = useState("");

  // Live turn state
  const [answer, setAnswer] = useState("");
  const [showCode, setShowCode] = useState(false);
  const [code, setCode] = useState("");
  const [codeLang, setCodeLang] = useState("python");
  const [streamingReply, setStreamingReply] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  // Audio / Voice state
  const [autoVoice, setAutoVoice] = useState(true);
  const [recording, setRecording] = useState(false);
  const [micStream, setMicStream] = useState<MediaStream | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const speechRecRef = useRef<unknown>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const loadData = async () => {
    try {
      const [r, j, s] = await Promise.all([
        api.listResumes(),
        api.listJobs(),
        api.listMockSessions(),
      ]);
      setResumes(r);
      setJobs(j);
      setSessions(s);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [active?.messages.length, streamingReply]);

  const speakText = async (text: string, sessionLang: string, sessionStyle: string) => {
    if (!autoVoice || !text.trim()) return;
    try {
      const blob = await api.synthesizeTTS(text, sessionLang, sessionStyle);
      if (blob) {
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audio.onended = () => URL.revokeObjectURL(url);
        await audio.play();
        return;
      }
    } catch {
      // fallback to Web Speech API
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text.replace(/[#*`]/g, ""));
      u.lang = sessionLang.startsWith("pt") ? "pt-BR" : "en-US";
      u.rate = 1.03;
      window.speechSynthesis.speak(u);
    }
  };

  const handleStart = async () => {
    if (!roleTitle.trim()) return;
    setBusy("start");
    try {
      const created = await api.createMockSession({
        role_title: roleTitle,
        company,
        interview_type: interviewType,
        seniority,
        interviewer_style: style,
        language: interviewLang,
        resume_id: resumeId || null,
        job_id: jobId || null,
      });
      setActive(created);
      setSessions((prev) => [created, ...prev]);
      setShowCode(interviewType === "coding" || interviewType === "system_design");
      onRefreshOverview();
      if (created.messages[0]) {
        speakText(created.messages[0].content, created.language, created.interviewer_style);
      }
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      setMicStream(stream);
      audioChunksRef.current = [];
      const mr = new MediaRecorder(stream);
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) audioChunksRef.current.push(ev.data);
      };
      mr.onstop = async () => {
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        stream.getTracks().forEach((tr) => tr.stop());
        setMicStream(null);
        if (blob.size > 1000 && active) {
          setBusy("stt");
          try {
            const stt = await api.transcribeAudio(blob, active.language);
            if (stt.text) {
              setAnswer((prev) => (prev ? `${prev} ${stt.text}` : stt.text));
            }
          } catch {
            // Browser speech recognition fallback may already have populated answer
          } finally {
            setBusy(null);
          }
        }
      };
      mr.start();
      mediaRecorderRef.current = mr;

      // Also attach instant Web Speech Recognition if supported in Chrome/Edge
      const SR =
        (window as unknown as Record<string, unknown>).SpeechRecognition ||
        (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
      if (SR && active) {
        const rec = new (SR as new () => {
          lang: string;
          continuous: boolean;
          interimResults: boolean;
          onresult: (e: { results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void;
          start: () => void;
          stop: () => void;
        })();
        rec.lang = active.language.startsWith("pt") ? "pt-BR" : "en-US";
        rec.continuous = true;
        rec.interimResults = false;
        rec.onresult = (event) => {
          let finalStr = "";
          for (let i = 0; i < event.results.length; i++) {
            if (event.results[i].isFinal) {
              finalStr += event.results[i][0].transcript + " ";
            }
          }
          if (finalStr.trim()) {
            setAnswer(finalStr.trim());
          }
        };
        try {
          rec.start();
          speechRecRef.current = rec;
        } catch {
          // ignore
        }
      }
      setRecording(true);
    } catch {
      onToast(
        isPt ? "Permissão de microfone negada ou indisponível." : "Microphone permission denied or unavailable.",
        "error"
      );
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    const rec = speechRecRef.current as { stop?: () => void } | null;
    rec?.stop?.();
    speechRecRef.current = null;
    setRecording(false);
  };

  const handleSend = async () => {
    if (!active || (!answer.trim() && !code.trim()) || busy) return;
    const textToSend = answer.trim() || (isPt ? "Enviei minha solução no editor de código." : "I submitted my solution in the code editor.");
    const codeToSend = showCode ? code : "";

    // Optimistic candidate message
    const optimistic: MockSession = {
      ...active,
      messages: [
        ...active.messages,
        {
          role: "candidate",
          content: textToSend,
          code: codeToSend || undefined,
          code_language: codeToSend ? codeLang : undefined,
          timestamp: new Date().toISOString(),
        },
      ],
    };
    setActive(optimistic);
    setAnswer("");
    setStreamingReply("");
    setBusy("reply");

    let finalReply = "";
    try {
      await streamPostSSE(
        `/api/mock/sessions/${active.id}/reply`,
        { answer: textToSend, code: codeToSend, code_language: codeLang },
        (ev) => {
          if (ev.type === "token" && typeof ev.text === "string") {
            finalReply += ev.text;
            setStreamingReply(finalReply);
          } else if (ev.type === "done" && typeof ev.full_text === "string") {
            finalReply = ev.full_text;
          }
        }
      );
      const refreshed = await api.getMockSession(active.id);
      setActive(refreshed);
      setSessions((prev) => prev.map((s) => (s.id === refreshed.id ? refreshed : s)));
      setStreamingReply("");
      if (finalReply) {
        speakText(finalReply, refreshed.language, refreshed.interviewer_style);
      }
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleFinish = async () => {
    if (!active) return;
    setBusy("finish");
    try {
      const scored = await api.finishMockSession(active.id);
      setActive(scored);
      setSessions((prev) => prev.map((s) => (s.id === scored.id ? scored : s)));
      onRefreshOverview();
      onToast(
        isPt
          ? `Scorecard gerado: ${scored.scorecard?.overall_score ?? "—"}/100`
          : `Scorecard generated: ${scored.scorecard?.overall_score ?? "—"}/100`,
        "success"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleDelete = async (id: string) => {
    await api.deleteMockSession(id);
    setSessions((prev) => prev.filter((s) => s.id !== id));
    if (active?.id === id) setActive(null);
    onRefreshOverview();
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t.mock.title}</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">{t.mock.subtitle}</p>
        </div>
        {active && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => setAutoVoice((v) => !v)}
              className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5"
            >
              {autoVoice ? (
                <Volume2 className="w-3.5 h-3.5 text-emerald-400" />
              ) : (
                <VolumeX className="w-3.5 h-3.5 text-[var(--text-muted)]" />
              )}
              {t.mock.autoVoice}
            </button>
            <button
              onClick={() => setActive(null)}
              className="btn-secondary px-3 py-2 text-xs"
            >
              + {isPt ? "Nova Simulação" : "New Session"}
            </button>
          </div>
        )}
      </div>

      {/* Setup Studio + Session History */}
      {!active ? (
        <div className="grid lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 glass-card rounded-2xl p-6 space-y-4">
            <h2 className="text-sm font-semibold flex items-center gap-2 text-violet-400">
              <Sparkles className="w-4 h-4" />
              {isPt ? "Configurar Rodada de Entrevista" : "Configure Interview Round"}
            </h2>

            <div className="grid sm:grid-cols-2 gap-3.5">
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">{t.common.role}</label>
                <input
                  value={roleTitle}
                  onChange={(e) => setRoleTitle(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">{t.common.company}</label>
                <input
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  placeholder={isPt ? "Ex: Nubank, Google, Stripe..." : "e.g. Stripe, Google, Nubank..."}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">
                  {isPt ? "Tipo de Rodada" : "Round Type"}
                </label>
                <select
                  value={interviewType}
                  onChange={(e) => setInterviewType(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                >
                  <option value="hr">{isPt ? "Triagem RH / Recruiter" : "HR / Recruiter Screening"}</option>
                  <option value="behavioral">{isPt ? "Comportamental (STAR)" : "Behavioral (STAR)"}</option>
                  <option value="technical">{isPt ? "Técnica Profunda" : "Deep Technical"}</option>
                  <option value="coding">{isPt ? "Live Coding / Algoritmos" : "Live Coding / Algorithms"}</option>
                  <option value="system_design">System Design</option>
                  <option value="case">{isPt ? "Case de Negócio / Produto" : "Product / Business Case"}</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">{t.common.seniority}</label>
                <select
                  value={seniority}
                  onChange={(e) => setSeniority(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                >
                  <option value="junior">Junior / Entry</option>
                  <option value="mid">Pleno / Mid-Level</option>
                  <option value="senior">Sênior / Senior</option>
                  <option value="staff">Staff / Principal / Tech Lead</option>
                  <option value="manager">Manager / Head / Executive</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">
                  {isPt ? "Estilo do Entrevistador" : "Interviewer Style"}
                </label>
                <select
                  value={style}
                  onChange={(e) => setStyle(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                >
                  <option value="friendly">{isPt ? "Acolhedor / Guiado" : "Friendly / Supportive"}</option>
                  <option value="balanced">{isPt ? "Realista / Equilibrado" : "Realistic / Balanced"}</option>
                  <option value="rigorous">{isPt ? "Rigoroso (Bar-Raiser / FAANG)" : "Rigorous (Bar-Raiser / FAANG)"}</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">{t.common.language}</label>
                <select
                  value={interviewLang}
                  onChange={(e) => setInterviewLang(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                >
                  <option value="pt-BR">Português (PT-BR)</option>
                  <option value="en-US">English (EN-US)</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">
                  {isPt ? "Vincular Currículo (Opcional)" : "Attach Resume (Optional)"}
                </label>
                <select
                  value={resumeId}
                  onChange={(e) => setResumeId(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                >
                  <option value="">—</option>
                  {resumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-xs text-[var(--text-muted)]">
                  {isPt ? "Vincular Vaga (Opcional)" : "Attach Job (Optional)"}
                </label>
                <select
                  value={jobId}
                  onChange={(e) => setJobId(e.target.value)}
                  className="ui-input w-full px-3 py-2.5 text-xs"
                >
                  <option value="">—</option>
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.title} {j.company ? `@ ${j.company}` : ""}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <button
              onClick={handleStart}
              disabled={busy === "start" || !roleTitle.trim()}
              className="btn-primary px-6 py-3 text-sm inline-flex items-center gap-2"
            >
              {busy === "start" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              {t.mock.startBtn}
            </button>
          </div>

          {/* Past Simulations */}
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-semibold">{t.mock.history}</h3>
            {sessions.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                {isPt ? "Nenhuma simulação ainda." : "No sessions yet."}
              </p>
            ) : (
              <div className="space-y-2 max-h-[400px] overflow-y-auto pr-1">
                {sessions.map((s) => (
                  <div
                    key={s.id}
                    className="glass-subtle rounded-xl p-3 flex items-center justify-between gap-2 hover:border-violet-400/40 transition"
                  >
                    <button onClick={() => setActive(s)} className="text-left flex-1 min-w-0">
                      <div className="text-xs font-semibold truncate">{s.title}</div>
                      <div className="text-[11px] text-[var(--text-muted)] mt-0.5">
                        {s.language} • {s.messages.length} turns
                        {s.scorecard?.overall_score !== undefined && (
                          <span className="ml-2 text-emerald-400 font-bold">
                            {s.scorecard.overall_score}/100
                          </span>
                        )}
                      </div>
                    </button>
                    <button
                      onClick={() => handleDelete(s.id)}
                      className="p-1.5 text-[var(--text-muted)] hover:text-rose-400"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Active Mock Interview Stage */
        <div className="space-y-5">
          {/* Top Session Banner */}
          <div className="glass-card rounded-2xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="w-2.5 h-2.5 rounded-full bg-violet-400 shadow-[0_0_10px_#a78bfa]" />
              <div>
                <div className="text-sm font-bold">{active.title}</div>
                <div className="text-[11px] text-[var(--text-muted)]">
                  {active.seniority} • {active.interviewer_style} • {active.language}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setShowCode((v) => !v)}
                className={`btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5 ${
                  showCode ? "border-cyan-400 text-cyan-400" : ""
                }`}
              >
                <Code2 className="w-3.5 h-3.5" />
                {t.mock.codeToggle}
              </button>
              <button
                onClick={handleFinish}
                disabled={busy === "finish" || active.messages.length < 2}
                className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
              >
                {busy === "finish" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Award className="w-3.5 h-3.5" />}
                {t.mock.finishBtn}
              </button>
            </div>
          </div>

          {/* Conversation + Optional Code Split */}
          <div className={`grid gap-5 ${showCode ? "lg:grid-cols-2" : "grid-cols-1"}`}>
            <div className="glass-card rounded-2xl p-5 flex flex-col h-[520px]">
              <div className="flex-1 overflow-y-auto space-y-4 pr-1">
                {active.messages.map((msg, idx) => (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`flex ${msg.role === "candidate" ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[86%] rounded-2xl px-4 py-3 text-sm ${
                        msg.role === "candidate"
                          ? "bg-gradient-to-br from-indigo-600/90 to-violet-600/90 text-white shadow-lg shadow-indigo-500/20"
                          : "glass-subtle border-indigo-400/20"
                      }`}
                    >
                      <div className="text-[10px] uppercase tracking-wider opacity-70 mb-1 font-semibold">
                        {msg.role === "candidate"
                          ? isPt
                            ? "Você"
                            : "You"
                          : isPt
                            ? "Entrevistador IA"
                            : "AI Interviewer"}
                      </div>
                      <div className="md-prose">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                      </div>
                      {msg.code && (
                        <pre className="mt-2 p-2.5 rounded-lg bg-slate-950/80 text-cyan-200 text-xs overflow-x-auto">
                          <code>{msg.code}</code>
                        </pre>
                      )}
                    </div>
                  </motion.div>
                ))}

                {streamingReply && (
                  <div className="flex justify-start">
                    <div className="max-w-[86%] rounded-2xl px-4 py-3 glass-subtle border border-cyan-400/30">
                      <div className="text-[10px] uppercase tracking-wider text-cyan-400 mb-1 font-semibold">
                        {isPt ? "Entrevistador IA..." : "AI Interviewer..."}
                      </div>
                      <div className="md-prose">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{streamingReply}</ReactMarkdown>
                      </div>
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>

              {/* Waveform & Input Bar */}
              <div className="pt-3 mt-3 border-t border-[var(--border-subtle)] space-y-2.5">
                {recording && (
                  <div className="rounded-xl bg-indigo-500/10 border border-indigo-400/30 px-3 py-1.5">
                    <AudioWaveform stream={micStream} active={recording} height={38} />
                  </div>
                )}
                <div className="flex items-end gap-2">
                  <button
                    onClick={recording ? stopRecording : startRecording}
                    className={`p-3 rounded-xl border transition shrink-0 ${
                      recording
                        ? "bg-rose-500/20 border-rose-500 text-rose-400 animate-pulse"
                        : "btn-secondary text-cyan-400"
                    }`}
                    title={recording ? t.mock.stopSpeak : t.mock.speakBtn}
                  >
                    {recording ? <Square className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                  </button>
                  <textarea
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
                        e.preventDefault();
                        handleSend();
                      }
                    }}
                    rows={2}
                    placeholder={t.mock.placeholder}
                    className="ui-input flex-1 px-3 py-2 text-xs resize-none"
                  />
                  <button
                    onClick={handleSend}
                    disabled={!!busy || (!answer.trim() && !code.trim())}
                    className="btn-primary p-3 shrink-0"
                    title="Ctrl+Enter"
                  >
                    {busy === "reply" || busy === "stt" ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Send className="w-4 h-4" />
                    )}
                  </button>
                </div>
              </div>
            </div>

            {showCode && (
              <div className="glass-card rounded-2xl p-5 flex flex-col h-[520px] space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold flex items-center gap-2 text-cyan-400">
                    <Code2 className="w-4 h-4" />
                    {isPt ? "Editor Técnico / Whiteboard" : "Technical / Whiteboard Editor"}
                  </span>
                  <select
                    value={codeLang}
                    onChange={(e) => setCodeLang(e.target.value)}
                    className="ui-input px-2.5 py-1 text-xs font-mono"
                  >
                    <option value="python">Python</option>
                    <option value="typescript">TypeScript</option>
                    <option value="javascript">JavaScript</option>
                    <option value="sql">SQL</option>
                    <option value="go">Go</option>
                    <option value="java">Java</option>
                    <option value="architecture">System Design Notes</option>
                  </select>
                </div>
                <textarea
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder={
                    isPt
                      ? "# Escreva seu algoritmo, SQL ou esboço arquitetural aqui...\n# Será enviado junto com sua explicação ao entrevistador."
                      : "# Write your algorithm, SQL, or system design notes here...\n# Submitted alongside your verbal/text explanation."
                  }
                  className="ui-input flex-1 w-full p-4 text-xs font-mono leading-relaxed resize-none bg-slate-950/60"
                />
              </div>
            )}
          </div>

          {/* Post-Interview Scorecard */}
          {active.scorecard && active.scorecard.overall_score !== undefined && (
            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              className="glass-card rounded-3xl p-6 space-y-6 border border-emerald-500/25"
            >
              <div className="flex flex-col md:flex-row items-center gap-6">
                <ScoreRing
                  score={active.scorecard.overall_score}
                  size={130}
                  strokeWidth={10}
                  sublabel="SCORECARD"
                />
                <div className="space-y-2 flex-1">
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                    <Award className="w-3.5 h-3.5" />
                    {active.scorecard.hiring_signal}
                  </div>
                  <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                    {active.scorecard.summary}
                  </p>
                </div>
              </div>

              {active.scorecard.dimensions && (
                <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
                  {active.scorecard.dimensions.map((d, i) => (
                    <div key={i} className="glass-subtle rounded-2xl p-3.5 flex flex-col items-center text-center gap-2">
                      <ScoreRing score={d.score} size={68} strokeWidth={6} label={d.name} />
                      <p className="text-[11px] text-[var(--text-muted)] leading-snug">{d.feedback}</p>
                    </div>
                  ))}
                </div>
              )}

              <div className="grid md:grid-cols-2 gap-4 text-xs">
                <div className="rounded-2xl p-4 bg-emerald-500/8 border border-emerald-500/20 space-y-2">
                  <div className="font-semibold text-emerald-400">
                    {isPt ? "Pontos Fortes" : "Strengths"}
                  </div>
                  <ul className="space-y-1.5 list-disc pl-4 text-[var(--text-secondary)]">
                    {(active.scorecard.strengths || []).map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-2xl p-4 bg-amber-500/8 border border-amber-500/20 space-y-2">
                  <div className="font-semibold text-amber-400">
                    {isPt ? "Gaps & Próximos Passos" : "Gaps & Study Plan"}
                  </div>
                  <ul className="space-y-1.5 list-disc pl-4 text-[var(--text-secondary)]">
                    {(active.scorecard.gaps || []).map((g, i) => (
                      <li key={i}>{g}</li>
                    ))}
                    {(active.scorecard.next_study_plan || []).map((p, i) => (
                      <li key={`p-${i}`} className="text-cyan-400">
                        {p}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {active.scorecard.answer_upgrades && active.scorecard.answer_upgrades.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-sm font-semibold text-indigo-400">
                    {isPt ? "Versão Turbinada das Suas Respostas" : "Upgraded Versions of Your Answers"}
                  </h3>
                  {active.scorecard.answer_upgrades.map((u, i) => (
                    <div key={i} className="glass-subtle rounded-xl p-4 space-y-2 text-xs">
                      <div className="font-semibold text-cyan-400">Q: {u.question}</div>
                      <div className="text-[var(--text-muted)]">{u.candidate_summary}</div>
                      <div className="p-3 rounded-lg bg-emerald-500/8 border border-emerald-500/20 text-[var(--text-primary)] leading-relaxed">
                        {u.upgraded_answer}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </motion.div>
          )}
        </div>
      )}
    </div>
  );
}

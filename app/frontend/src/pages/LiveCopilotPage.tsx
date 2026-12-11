import { motion } from "framer-motion";
import {
  Camera,
  Code2,
  Copy,
  Expand,
  FileCheck2,
  Loader2,
  Mic,
  Minimize2,
  MonitorSpeaker,
  Radio,
  Send,
  Sparkles,
  Square,
  Zap,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AudioWaveform } from "../components/AudioWaveform";
import { api, streamPostSSE } from "../lib/api";
import { getCopy } from "../lib/i18n";
import type { CopilotSession, JobItem, ResumeItem, TranscriptEntry, UILanguage } from "../types";

interface LiveCopilotPageProps {
  lang: UILanguage;
  onToast: (msg: string, tone?: "success" | "error" | "info") => void;
  onRefreshOverview: () => void;
}

type CopilotMode = "bullets" | "star" | "technical" | "followup";

export function LiveCopilotPage({ lang, onToast, onRefreshOverview }: LiveCopilotPageProps) {
  const t = getCopy(lang);
  const isPt = lang === "pt-BR";

  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [session, setSession] = useState<CopilotSession | null>(null);

  // Setup state
  const [roleTitle, setRoleTitle] = useState(isPt ? "Engenheiro de Software Sênior" : "Senior Software Engineer");
  const [company, setCompany] = useState("");
  const [sessionLang, setSessionLang] = useState<string>(lang);
  const [resumeId, setResumeId] = useState("");
  const [jobId, setJobId] = useState("");

  // Live Copilot state
  const [mode, setMode] = useState<CopilotMode>("bullets");
  const [autoDetect, setAutoDetect] = useState(true);
  const [focusMode, setFocusMode] = useState(false);
  const [fontSize, setFontSize] = useState(15);
  const [manualQ, setManualQ] = useState("");
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [activeQuestion, setActiveQuestion] = useState("");
  const [streamingAnswer, setStreamingAnswer] = useState("");
  const [matchedStories, setMatchedStories] = useState<Array<{ id: string; title: string; relevance_score: number }>>([]);
  const [aiLatency, setAiLatency] = useState<string>("");
  const [busy, setBusy] = useState<string | null>(null);

  // Coding / Vision modal drawer
  const [showVision, setShowVision] = useState(false);
  const [codeSnippet, setCodeSnippet] = useState("");
  const [pastedImage, setPastedImage] = useState("");

  // Audio + WebSocket refs
  const [capturing, setCapturing] = useState<"none" | "mic" | "tab">("none");
  const [audioStream, setAudioStream] = useState<MediaStream | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const speechRecRef = useRef<unknown>(null);

  useEffect(() => {
    Promise.all([api.listResumes(), api.listJobs()])
      .then(([r, j]) => {
        setResumes(r);
        setJobs(j);
      })
      .catch(() => {});
    return () => {
      stopAudioCapture();
      wsRef.current?.close();
    };
  }, []);

  // Push config changes over WS
  useEffect(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: "config", mode, auto_trigger: autoDetect }));
    }
  }, [mode, autoDetect]);

  const connectWebSocket = (sid: string) => {
    wsRef.current?.close();
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/api/copilot/ws/${sid}`);
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === "transcript" && msg.entry) {
          setTranscript((prev) => [...prev, msg.entry]);
        } else if (msg.type === "answer_start") {
          setActiveQuestion(msg.question || "");
          setStreamingAnswer("");
          setMatchedStories([]);
          setBusy("streaming");
        } else if (msg.type === "answer_stories" && Array.isArray(msg.stories)) {
          setMatchedStories(msg.stories);
        } else if (msg.type === "answer_token" && typeof msg.text === "string") {
          setStreamingAnswer((prev) => prev + msg.text);
        } else if (msg.type === "answer_done") {
          setBusy(null);
          if (msg.latency_ms) {
            setAiLatency(`${msg.provider} (${msg.model}) • ${msg.latency_ms}ms`);
          }
        }
      } catch {
        // ignore
      }
    };
    wsRef.current = ws;
  };

  const handleCreateSession = async () => {
    setBusy("create");
    try {
      const created = await api.createCopilotSession({
        role_title: roleTitle,
        company,
        language: sessionLang,
        resume_id: resumeId || null,
        job_id: jobId || null,
      });
      setSession(created);
      setTranscript(created.transcript || []);
      connectWebSocket(created.id);
      onRefreshOverview();
      onToast(isPt ? "Copilot ao vivo pronto! Capture áudio ou pergunte." : "Live Copilot ready!", "success");
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const stopAudioCapture = () => {
    try {
      recorderRef.current?.stop();
    } catch {
      // ignore
    }
    recorderRef.current = null;
    const rec = speechRecRef.current as { stop?: () => void } | null;
    rec?.stop?.();
    speechRecRef.current = null;
    audioStream?.getTracks().forEach((tr) => tr.stop());
    setAudioStream(null);
    setCapturing("none");
  };

  const startAudioCapture = async (source: "mic" | "tab") => {
    if (!session) return;
    stopAudioCapture();

    try {
      let stream: MediaStream;
      if (source === "tab") {
        // Captures Google Meet / Zoom Web / Teams Web tab audio directly in Chrome/Edge
        stream = await navigator.mediaDevices.getDisplayMedia({
          audio: true,
          video: true,
        });
        // We only need audio tracks for transcription
        stream.getVideoTracks().forEach((vt) => vt.stop());
        if (stream.getAudioTracks().length === 0) {
          onToast(
            isPt
              ? "Marque a opção 'Compartilhar áudio da guia' ao escolher a aba da chamada."
              : "Check 'Share tab audio' when selecting your call tab.",
            "info"
          );
          return;
        }
      } else {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      }

      setAudioStream(stream);
      setCapturing(source);

      // Chunked audio -> WebSocket -> Faster-Whisper / Groq Whisper STT
      const mr = new MediaRecorder(stream, { mimeType: "audio/webm" });
      mr.ondataavailable = async (ev) => {
        if (ev.data.size > 1500 && wsRef.current?.readyState === WebSocket.OPEN) {
          const buf = await ev.data.arrayBuffer();
          wsRef.current.send(buf);
        }
      };
      mr.start(3800);
      recorderRef.current = mr;

      // For Mic capture, also enable zero-latency Web Speech API recognition in Chrome/Edge
      if (source === "mic") {
        const SR =
          (window as unknown as Record<string, unknown>).SpeechRecognition ||
          (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
        if (SR) {
          const rec = new (SR as new () => {
            lang: string;
            continuous: boolean;
            interimResults: boolean;
            onresult: (e: {
              resultIndex: number;
              results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }>;
            }) => void;
            start: () => void;
            stop: () => void;
          })();
          rec.lang = session.language.startsWith("pt") ? "pt-BR" : "en-US";
          rec.continuous = true;
          rec.interimResults = false;
          rec.onresult = (event) => {
            for (let i = event.resultIndex; i < event.results.length; i++) {
              if (event.results[i].isFinal) {
                const spoken = event.results[i][0].transcript.trim();
                if (spoken && wsRef.current?.readyState === WebSocket.OPEN) {
                  wsRef.current.send(
                    JSON.stringify({ action: "transcript", text: spoken, speaker: "interviewer" })
                  );
                }
              }
            }
          };
          try {
            rec.start();
            speechRecRef.current = rec;
          } catch {
            // ignore
          }
        }
      }
    } catch {
      onToast(
        isPt
          ? "Captura cancelada ou sem permissão de áudio."
          : "Audio capture cancelled or permission denied.",
        "error"
      );
    }
  };

  const askCopilot = async (questionText: string, overrideMode?: CopilotMode) => {
    if (!session || !questionText.trim()) return;
    const useMode = overrideMode || mode;
    setActiveQuestion(questionText.trim());
    setStreamingAnswer("");
    setMatchedStories([]);
    setBusy("streaming");

    try {
      await streamPostSSE(
        `/api/copilot/sessions/${session.id}/ask`,
        { question: questionText.trim(), mode: useMode, code_context: codeSnippet },
        (ev) => {
          if (ev.type === "stories" && Array.isArray(ev.stories)) {
            setMatchedStories(ev.stories as Array<{ id: string; title: string; relevance_score: number }>);
          } else if (ev.type === "token" && typeof ev.text === "string") {
            setStreamingAnswer((prev) => prev + ev.text);
          } else if (ev.type === "done") {
            setAiLatency(`${ev.provider || ""} (${ev.model || ""}) • ${ev.latency_ms || 0}ms`);
          }
        }
      );
      const updated = await api.getCopilotSession(session.id);
      setSession(updated);
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleVisionPaste = (e: React.ClipboardEvent) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (let i = 0; i < items.length; i++) {
      if (items[i].type.startsWith("image/")) {
        const file = items[i].getAsFile();
        if (file) {
          const reader = new FileReader();
          reader.onload = () => {
            setPastedImage(String(reader.result || ""));
            setShowVision(true);
            onToast(isPt ? "Screenshot colado! Clique em Analisar." : "Screenshot pasted!", "info");
          };
          reader.readAsDataURL(file);
        }
      }
    }
  };

  const handleAnalyzeVision = async () => {
    if (!session || (!codeSnippet.trim() && !pastedImage)) return;
    setBusy("vision");
    try {
      const res = await api.analyzeVisionOrCode(session.id, {
        prompt_text: manualQ.trim(),
        code_text: codeSnippet,
        image_base64: pastedImage,
        language: session.language,
      });
      setActiveQuestion(manualQ.trim() || (isPt ? "Análise Técnica / Screenshot" : "Technical / Screenshot Analysis"));
      setStreamingAnswer(res.answer);
      setAiLatency(`${res.provider} (${res.model}) • ${res.latency_ms}ms`);
      setShowVision(false);
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleEndSession = async () => {
    if (!session) return;
    stopAudioCapture();
    setBusy("end");
    try {
      const ended = await api.endCopilotSession(session.id);
      setSession(ended);
      onRefreshOverview();
      onToast(isPt ? "Resumo & e-mail de follow-up gerados!" : "Debrief & follow-up email ready!", "success");
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const modes: Array<{ id: CopilotMode; label: string; color: string }> = [
    { id: "bullets", label: isPt ? "Tópicos Rápidos" : "Quick Bullets", color: "from-cyan-500 to-indigo-500" },
    { id: "star", label: "STAR", color: "from-violet-500 to-fuchsia-500" },
    { id: "technical", label: isPt ? "Técnico / Código" : "Technical / Code", color: "from-emerald-500 to-teal-500" },
    { id: "followup", label: isPt ? "Perguntar ao Entrevistador" : "Ask Interviewer", color: "from-amber-500 to-orange-500" },
  ];

  return (
    <div className="space-y-5 max-w-6xl mx-auto" onPaste={handleVisionPaste}>
      {/* Header */}
      {!focusMode && (
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2.5">
              {t.copilot.title}
              <span className="text-[10px] font-bold uppercase tracking-widest px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                REAL-TIME
              </span>
            </h1>
            <p className="text-sm text-[var(--text-secondary)] mt-1">{t.copilot.subtitle}</p>
          </div>
        </div>
      )}

      {!session ? (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card rounded-3xl p-6 md:p-8 max-w-3xl space-y-5"
        >
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-cyan-500 to-emerald-500 flex items-center justify-center shadow-lg shadow-cyan-500/25">
              <Radio className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold">
                {isPt ? "Preparar Sessão do Copilot" : "Configure Live Copilot Session"}
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                {isPt
                  ? "Anexe seu currículo e a vaga para respostas ancoradas nos seus resultados reais."
                  : "Attach your resume and job description for answers anchored in your real experience."}
              </p>
            </div>
          </div>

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
                placeholder="Ex: Mercado Livre, AWS, Datadog..."
                className="ui-input w-full px-3 py-2.5 text-xs"
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-[var(--text-muted)]">{t.common.language}</label>
              <select
                value={sessionLang}
                onChange={(e) => setSessionLang(e.target.value)}
                className="ui-input w-full px-3 py-2.5 text-xs"
              >
                <option value="pt-BR">Português (PT-BR)</option>
                <option value="en-US">English (EN-US)</option>
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-xs text-[var(--text-muted)]">{t.common.resume}</label>
              <select
                value={resumeId}
                onChange={(e) => setResumeId(e.target.value)}
                className="ui-input w-full px-3 py-2.5 text-xs"
              >
                <option value="">{isPt ? "Nenhum selecionado" : "None selected"}</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="text-xs text-[var(--text-muted)]">{t.common.job}</label>
              <select
                value={jobId}
                onChange={(e) => setJobId(e.target.value)}
                className="ui-input w-full px-3 py-2.5 text-xs"
              >
                <option value="">{isPt ? "Nenhuma vaga vinculada" : "No job linked"}</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title} {j.company ? `@ ${j.company}` : ""}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            onClick={handleCreateSession}
            disabled={busy === "create"}
            className="btn-primary px-6 py-3 text-sm inline-flex items-center gap-2"
          >
            {busy === "create" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
            {t.copilot.startSession}
          </button>
        </motion.div>
      ) : (
        <div className="space-y-4">
          {/* Live Control Strip */}
          <div className="glass-card rounded-2xl p-3.5 flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-wrap items-center gap-2">
              {capturing === "none" ? (
                <>
                  <button
                    onClick={() => startAudioCapture("tab")}
                    className="btn-primary px-3.5 py-2 text-xs inline-flex items-center gap-1.5"
                  >
                    <MonitorSpeaker className="w-3.5 h-3.5" />
                    {t.copilot.captureTab}
                  </button>
                  <button
                    onClick={() => startAudioCapture("mic")}
                    className="btn-secondary px-3.5 py-2 text-xs inline-flex items-center gap-1.5 border-cyan-500/35"
                  >
                    <Mic className="w-3.5 h-3.5 text-cyan-400" />
                    {t.copilot.captureMic}
                  </button>
                </>
              ) : (
                <button
                  onClick={stopAudioCapture}
                  className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-rose-500/20 text-rose-400 border border-rose-500/40 inline-flex items-center gap-1.5"
                >
                  <Square className="w-3.5 h-3.5" />
                  {t.copilot.stopCapture} ({capturing === "tab" ? "Call" : "Mic"})
                </button>
              )}

              <button
                onClick={() => setAutoDetect((v) => !v)}
                className={`btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5 ${
                  autoDetect ? "border-emerald-500/40 text-emerald-400" : ""
                }`}
              >
                <Zap className="w-3.5 h-3.5" />
                {t.copilot.autoDetect}
              </button>

              <button
                onClick={() => setShowVision((v) => !v)}
                className={`btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5 ${
                  showVision ? "border-violet-400 text-violet-400" : ""
                }`}
              >
                <Camera className="w-3.5 h-3.5" />
                {t.copilot.visionTab}
              </button>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setFocusMode((v) => !v)}
                className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5"
              >
                {focusMode ? <Minimize2 className="w-3.5 h-3.5" /> : <Expand className="w-3.5 h-3.5 text-indigo-400" />}
                {t.copilot.focusMode}
              </button>
              <button
                onClick={handleEndSession}
                disabled={busy === "end"}
                className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5 border-amber-500/35 text-amber-400"
              >
                {busy === "end" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <FileCheck2 className="w-3.5 h-3.5" />}
                {t.copilot.endDebrief}
              </button>
            </div>
          </div>

          {/* Live Audio Waveform Bar */}
          {capturing !== "none" && (
            <div className="glass-card rounded-2xl px-4 py-2 border border-cyan-500/30">
              <AudioWaveform stream={audioStream} active={true} height={42} />
            </div>
          )}

          {/* Code / Screenshot Vision Drawer */}
          {showVision && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              className="glass-card rounded-2xl p-4 border border-violet-500/30 space-y-3"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-violet-400 flex items-center gap-2">
                  <Code2 className="w-4 h-4" />
                  {isPt
                    ? "Cole código ou dê Ctrl+V em um screenshot de problema/arquitetura"
                    : "Paste code or press Ctrl+V with a coding/diagram screenshot"}
                </span>
                {pastedImage && (
                  <button
                    onClick={() => setPastedImage("")}
                    className="text-[11px] text-rose-400 hover:underline"
                  >
                    {isPt ? "Remover imagem" : "Remove image"}
                  </button>
                )}
              </div>
              {pastedImage && (
                <img
                  src={pastedImage}
                  alt="Pasted screenshot"
                  className="max-h-48 rounded-xl border border-violet-500/30 object-contain"
                />
              )}
              <textarea
                value={codeSnippet}
                onChange={(e) => setCodeSnippet(e.target.value)}
                rows={5}
                placeholder={isPt ? "Cole aqui o enunciado ou código..." : "Paste coding prompt or snippet here..."}
                className="ui-input w-full p-3 text-xs font-mono"
              />
              <button
                onClick={handleAnalyzeVision}
                disabled={busy === "vision" || (!codeSnippet.trim() && !pastedImage)}
                className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
              >
                {busy === "vision" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                {isPt ? "Resolver com Copilot Técnico" : "Solve with Technical Copilot"}
              </button>
            </motion.div>
          )}

          {/* Main Split: Live Transcript + Teleprompter Suggestions */}
          <div className={`grid gap-5 ${focusMode ? "grid-cols-1" : "lg:grid-cols-12"}`}>
            {!focusMode && (
              <div className="lg:col-span-5 glass-card rounded-2xl p-4 flex flex-col h-[540px]">
                <div className="flex items-center justify-between pb-2.5 border-b border-[var(--border-subtle)]">
                  <span className="text-xs font-semibold flex items-center gap-2">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        capturing !== "none" ? "bg-emerald-400 animate-pulse" : "bg-slate-500"
                      }`}
                    />
                    {t.copilot.transcriptTitle}
                  </span>
                  <span className="text-[10px] font-mono text-[var(--text-muted)]">
                    {transcript.length} lines
                  </span>
                </div>

                <div className="flex-1 overflow-y-auto py-3 space-y-2.5 pr-1">
                  {transcript.length === 0 ? (
                    <div className="text-xs text-[var(--text-muted)] text-center py-12 px-4 leading-relaxed">
                      {isPt
                        ? "Inicie a captura de áudio da aba (Google Meet / Zoom / Teams) ou do microfone, ou digite qualquer pergunta no campo ao lado."
                        : "Start call tab audio or microphone capture, or type any live question on the right."}
                    </div>
                  ) : (
                    transcript.map((item, idx) => (
                      <button
                        key={idx}
                        onClick={() => askCopilot(item.text)}
                        className={`w-full text-left rounded-xl p-3 text-xs border transition ${
                          item.is_question
                            ? "bg-cyan-500/10 border-cyan-400/35 hover:border-cyan-300"
                            : "glass-subtle hover:border-indigo-400/30"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-400">
                            {item.speaker}
                          </span>
                          {item.is_question && (
                            <span className="text-[9px] font-bold px-2 py-0.5 rounded-full bg-cyan-500/20 text-cyan-300">
                              {isPt ? "PERGUNTA" : "QUESTION"}
                            </span>
                          )}
                        </div>
                        <p className="leading-relaxed">{item.text}</p>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}

            {/* Right: Real-Time Teleprompter Suggestion Stream */}
            <div
              className={`${
                focusMode ? "col-span-1" : "lg:col-span-7"
              } glass-card rounded-2xl p-5 flex flex-col h-[540px] border border-indigo-500/25`}
            >
              {/* Mode Selector + Font Size */}
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-subtle)]">
                <div className="flex flex-wrap gap-1.5">
                  {modes.map((m) => (
                    <button
                      key={m.id}
                      onClick={() => {
                        setMode(m.id);
                        if (activeQuestion) askCopilot(activeQuestion, m.id);
                      }}
                      className={`px-3 py-1.5 rounded-lg text-[11px] font-semibold transition ${
                        mode === m.id
                          ? `bg-gradient-to-r ${m.color} text-white shadow-md`
                          : "glass-subtle text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
                <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                  <span>Aa</span>
                  <input
                    type="range"
                    min={13}
                    max={22}
                    value={fontSize}
                    onChange={(e) => setFontSize(Number(e.target.value))}
                    className="w-16 accent-indigo-500"
                  />
                </div>
              </div>

              {/* Active Question & Matched Story Bank RAG Chips */}
              <div className="flex-1 overflow-y-auto py-4 space-y-3 pr-1">
                {activeQuestion && (
                  <div className="rounded-xl px-3.5 py-2.5 bg-indigo-500/10 border border-indigo-500/25 text-xs">
                    <span className="font-bold text-indigo-400">Q: </span>
                    <span className="font-medium">{activeQuestion}</span>
                  </div>
                )}

                {matchedStories.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[10px] uppercase tracking-wider text-[var(--text-muted)] font-semibold">
                      Story Bank RAG:
                    </span>
                    {matchedStories.map((st) => (
                      <span
                        key={st.id}
                        className="text-[11px] px-2.5 py-0.5 rounded-full bg-violet-500/15 text-violet-300 border border-violet-500/30"
                      >
                        ★ {st.title} ({st.relevance_score}%)
                      </span>
                    ))}
                  </div>
                )}

                {streamingAnswer ? (
                  <div className="md-prose" style={{ fontSize }}>
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{streamingAnswer}</ReactMarkdown>
                  </div>
                ) : (
                  <div className="h-full flex flex-col items-center justify-center text-center text-[var(--text-muted)] px-6 gap-2">
                    <Sparkles className="w-7 h-7 text-cyan-400/70" />
                    <p className="text-xs max-w-sm leading-relaxed">
                      {isPt
                        ? "As respostas sugeridas em streaming aparecerão aqui em formato escaneável para leitura rápida durante a entrevista."
                        : "Real-time streaming teleprompter cues will appear here in crisp, glanceable structure."}
                    </p>
                  </div>
                )}
              </div>

              {/* Footer Latency & Manual Instant Prompt */}
              <div className="pt-3 border-t border-[var(--border-subtle)] space-y-2">
                {aiLatency && (
                  <div className="text-[10px] font-mono text-emerald-400 flex items-center justify-between">
                    <span>⚡ {aiLatency}</span>
                    {streamingAnswer && (
                      <button
                        onClick={() => {
                          navigator.clipboard.writeText(streamingAnswer);
                          onToast(t.common.copied, "success");
                        }}
                        className="hover:underline inline-flex items-center gap-1 text-[var(--text-muted)]"
                      >
                        <Copy className="w-3 h-3" /> {t.common.copy}
                      </button>
                    )}
                  </div>
                )}
                <div className="flex gap-2">
                  <input
                    value={manualQ}
                    onChange={(e) => setManualQ(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && (e.ctrlKey || e.metaKey || !e.shiftKey)) {
                        e.preventDefault();
                        const q = manualQ;
                        setManualQ("");
                        askCopilot(q);
                      }
                    }}
                    placeholder={t.copilot.askPlaceholder}
                    className="ui-input flex-1 px-3.5 py-2.5 text-xs"
                  />
                  <button
                    onClick={() => {
                      const q = manualQ;
                      setManualQ("");
                      askCopilot(q);
                    }}
                    disabled={busy === "streaming" || !manualQ.trim()}
                    className="btn-primary px-4 py-2.5 text-xs inline-flex items-center gap-1.5"
                  >
                    {busy === "streaming" ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Send className="w-4 h-4" />
                    )}
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Post-Interview Debrief & Thank-You Email */}
          {session.summary?.thank_you_email && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="glass-card rounded-2xl p-5 border border-emerald-500/30 space-y-3"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-emerald-400">
                  {isPt ? "Debrief & E-mail de Follow-Up" : "Post-Interview Debrief & Thank-You Email"}
                </h3>
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(session.summary.thank_you_email || "");
                    onToast(t.common.copied, "success");
                  }}
                  className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                >
                  <Copy className="w-3.5 h-3.5" /> {t.common.copy}
                </button>
              </div>
              <p className="text-xs whitespace-pre-wrap leading-relaxed text-[var(--text-secondary)]">
                {session.summary.thank_you_email}
              </p>
            </motion.div>
          )}
        </div>
      )}
    </div>
  );
}

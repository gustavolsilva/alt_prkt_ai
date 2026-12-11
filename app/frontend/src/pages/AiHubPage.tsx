import { motion } from "framer-motion";
import {
  CheckCircle2,
  Cpu,
  ExternalLink,
  Gauge,
  KeyRound,
  Loader2,
  Play,
  RefreshCw,
  Save,
  Sparkles,
  XCircle,
  Zap,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { getCopy } from "../lib/i18n";
import type { FreeLLMAPICatalog, FreeLLMModelInfo, UILanguage } from "../types";

interface AiHubPageProps {
  lang: UILanguage;
  onToast: (msg: string, tone?: "success" | "error" | "info") => void;
  onRefreshOverview: () => void;
}

export function AiHubPage({ lang, onToast, onRefreshOverview }: AiHubPageProps) {
  const t = getCopy(lang);
  const isPt = lang === "pt-BR";

  const [form, setForm] = useState<Record<string, string>>({});
  const [autoStart, setAutoStart] = useState<boolean>(true);
  const [diag, setDiag] = useState<Record<string, unknown> | null>(null);
  const [catalog, setCatalog] = useState<FreeLLMAPICatalog | null>(null);
  const [modelFilter, setModelFilter] = useState("");
  const [bench, setBench] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = async (refreshModels = false) => {
    try {
      const [s, d, flm] = await Promise.all([
        api.getSettings(),
        api.getDiagnostics(),
        api.getFreeLLMModels(refreshModels),
      ]);
      const stringified: Record<string, string> = {};
      Object.entries(s).forEach(([k, v]) => {
        if (typeof v === "string" || typeof v === "number") {
          stringified[k] = String(v);
        }
      });
      setForm(stringified);
      setAutoStart(Boolean(s.freellmapi_auto_start ?? true));
      setDiag(d);
      setCatalog(flm);
    } catch (err) {
      onToast(String(err), "error");
    }
  };

  useEffect(() => {
    load(false);
  }, []);

  const handleSave = async () => {
    setBusy("save");
    try {
      const res = await api.updateSettings({
        ...form,
        freellmapi_auto_start: autoStart,
      });
      setDiag(res.diagnostics);
      const flm = await api.getFreeLLMModels(true);
      setCatalog(flm);
      onRefreshOverview();
      onToast(
        flm.authenticated
          ? isPt
            ? `Salvo! ${flm.models.length} LLMs sincronizadas do FreeLLMAPI.`
            : `Saved! ${flm.models.length} LLMs synced from FreeLLMAPI.`
          : isPt
            ? "Configurações de IA salvas localmente!"
            : "AI configuration saved locally!",
        "success"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleStartFreeLLMAPI = async () => {
    setBusy("start-freellmapi");
    try {
      const res = await api.startFreeLLMAPI();
      setCatalog(res);
      if (res.diagnostics) setDiag(res.diagnostics);
      onRefreshOverview();
      if (res.online) {
        onToast(
          isPt
            ? `FreeLLMAPI ativo (${res.method || "local"}) — ${res.models?.length || 0} LLMs descobertas!`
            : `FreeLLMAPI running (${res.method || "local"}) — ${res.models?.length || 0} LLMs discovered!`,
          "success"
        );
      } else {
        onToast(res.error || res.detail || "Could not start FreeLLMAPI locally.", "error");
      }
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleSyncFreeLLMModels = async () => {
    setBusy("sync-freellmapi");
    try {
      const res = await api.getFreeLLMModels(true);
      setCatalog(res);
      onRefreshOverview();
      onToast(
        res.authenticated
          ? isPt
            ? `${res.models.length} LLMs sincronizadas via /v1/models!`
            : `${res.models.length} LLMs synced from /v1/models!`
          : res.error || "FreeLLMAPI offline or key required.",
        res.authenticated ? "success" : "info"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleAssignModel = async (modelId: string, target: "fast" | "deep" | "all") => {
    try {
      await api.selectFreeLLMModel(modelId, target);
      if (target === "fast" || target === "all") setVal("freellmapi_fast_model", modelId);
      if (target === "deep" || target === "all") setVal("freellmapi_deep_model", modelId);
      if (target === "all") setVal("freellmapi_vision_model", modelId);
      onRefreshOverview();
      onToast(
        isPt
          ? `Modelo "${modelId}" definido para ${target.toUpperCase()}!`
          : `Model "${modelId}" set for ${target.toUpperCase()}!`,
        "success"
      );
    } catch (err) {
      onToast(String(err), "error");
    }
  };

  const handleBenchmark = async (profile: "fast" | "deep", modelOverride?: string) => {
    setBusy(`bench-${profile}`);
    try {
      const res = await api.runBenchmark(profile, undefined, modelOverride);
      setBench(res);
      onToast(
        res.ok
          ? `Benchmark: ${res.ttft_ms}ms TTFT (${res.approx_tokens_per_sec} tok/s)`
          : String(res.error || "Benchmark failed"),
        res.ok ? "success" : "error"
      );
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const handleWarmupEmbeddings = async () => {
    setBusy("embed");
    try {
      const res = await api.warmupEmbeddings();
      onToast(
        res.ok
          ? isPt
            ? `Embeddings multilíngues ONNX ativados (${res.dimensions}d)!`
            : `Multilingual ONNX Embeddings enabled (${res.dimensions}d)!`
          : String(res.error || "Failed"),
        res.ok ? "success" : "error"
      );
      load(false);
    } catch (err) {
      onToast(String(err), "error");
    } finally {
      setBusy(null);
    }
  };

  const localEngines = (diag?.local_engines || {}) as Record<string, Record<string, unknown>>;
  const ollama = localEngines.ollama || {};
  const ollamaOnline = Boolean(ollama.online);
  const ollamaModels = (ollama.models as string[]) || [];

  const setVal = (key: string, val: string) => setForm((prev) => ({ ...prev, [key]: val }));

  const routingModels: FreeLLMModelInfo[] = catalog?.routing_models || [
    { id: "auto:fast", owned_by: "freellmapi-router", category: "router", description: "Fastest healthy LLM" },
    { id: "auto:smart", owned_by: "freellmapi-router", category: "router", description: "Best reasoning LLM" },
    { id: "auto", owned_by: "freellmapi-router", category: "router", description: "Balanced auto router" },
    { id: "fusion", owned_by: "freellmapi-router", category: "router", description: "Multi-model fusion" },
  ];
  const discoveredModels: FreeLLMModelInfo[] = catalog?.models || [];
  const filteredPool = discoveredModels.filter(
    (m) =>
      m.id.toLowerCase().includes(modelFilter.toLowerCase()) ||
      m.owned_by.toLowerCase().includes(modelFilter.toLowerCase())
  );

  const providerOptions = [
    { value: "freellmapi", label: "FreeLLMAPI Local Gateway (Primary Pool)" },
    { value: "ollama", label: "Ollama (100% Local Offline)" },
    { value: "llama_cpp", label: "llama.cpp Embedded GGUF (100% Local)" },
    { value: "groq", label: "Groq Cloud (Direct BYOK)" },
    { value: "gemini", label: "Google Gemini (Direct BYOK)" },
    { value: "openrouter", label: "OpenRouter (Direct BYOK)" },
    { value: "openai", label: "OpenAI (Direct BYOK)" },
    { value: "custom", label: "Custom OpenAI-Compatible (LM Studio / vLLM)" },
  ];

  const renderModelSelect = (fieldKey: string, label: string) => {
    const currentVal = form[fieldKey] || "auto";
    const allIds = new Set([
      ...routingModels.map((m) => m.id),
      ...discoveredModels.map((m) => m.id),
    ]);
    return (
      <div className="space-y-1">
        <label className="text-[11px] text-[var(--text-muted)]">{label}</label>
        <select
          value={currentVal}
          onChange={(e) => setVal(fieldKey, e.target.value)}
          className="ui-input w-full px-3 py-2 text-xs font-mono"
        >
          <optgroup label="FreeLLMAPI Smart Routers">
            {routingModels.map((m) => (
              <option key={m.id} value={m.id}>
                ⚡ {m.id}
              </option>
            ))}
          </optgroup>
          {discoveredModels.length > 0 && (
            <optgroup label={`Discovered Pool LLMs (${discoveredModels.length})`}>
              {discoveredModels.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.id} ({m.owned_by})
                </option>
              ))}
            </optgroup>
          )}
          {!allIds.has(currentVal) && <option value={currentVal}>{currentVal}</option>}
        </select>
      </div>
    );
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t.aiHub.title}</h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">{t.aiHub.subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => load(true)}
            className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            {isPt ? "Atualizar Status" : "Refresh"}
          </button>
          <button
            onClick={() => handleBenchmark("fast")}
            disabled={!!busy}
            className="btn-secondary px-3.5 py-2 text-xs inline-flex items-center gap-1.5 border-cyan-500/35"
          >
            {busy === "bench-fast" ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Gauge className="w-3.5 h-3.5 text-cyan-400" />
            )}
            {t.aiHub.testLatency}
          </button>
          <button
            onClick={handleSave}
            disabled={busy === "save"}
            className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
          >
            {busy === "save" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
            {t.aiHub.saveConfig}
          </button>
        </div>
      </div>

      {/* FEATURED PRIMARY ENGINE: FreeLLMAPI Local Gateway */}
      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass-card rounded-3xl p-6 border border-cyan-500/35 bg-gradient-to-br from-indigo-500/12 via-transparent to-cyan-500/10 space-y-5"
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-cyan-500 via-indigo-500 to-violet-500 flex items-center justify-center shadow-lg shadow-cyan-500/25 shrink-0">
              <Zap className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-bold">FreeLLMAPI Local Gateway</h2>
                <span
                  className={`text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${
                    catalog?.online && catalog?.authenticated
                      ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
                      : catalog?.online
                        ? "bg-amber-500/15 text-amber-400 border-amber-500/30"
                        : "bg-rose-500/15 text-rose-400 border-rose-500/30"
                  }`}
                >
                  {catalog?.online && catalog?.authenticated
                    ? `ONLINE • ${discoveredModels.length} LLMs`
                    : catalog?.online
                      ? isPt
                        ? "ONLINE • INSIRA SUA CHAVE"
                        : "ONLINE • KEY REQUIRED"
                      : "OFFLINE"}
                </span>
              </div>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                {isPt
                  ? "Inicializado automaticamente com o projeto, consome sua chave unificada (freellmapi-...) e disponibiliza todas as LLMs do seu pool + roteamento inteligente com failover."
                  : "Auto-started with the project, authenticates with your unified key (freellmapi-...), and exposes every LLM in your pool plus smart routing & failover."}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={handleStartFreeLLMAPI}
              disabled={busy === "start-freellmapi"}
              className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
            >
              {busy === "start-freellmapi" ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Play className="w-3.5 h-3.5" />
              )}
              {isPt ? "Iniciar FreeLLMAPI" : "Start FreeLLMAPI"}
            </button>
            <button
              onClick={handleSyncFreeLLMModels}
              disabled={busy === "sync-freellmapi"}
              className="btn-secondary px-3.5 py-2 text-xs inline-flex items-center gap-1.5 border-cyan-500/35"
            >
              {busy === "sync-freellmapi" ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <RefreshCw className="w-3.5 h-3.5 text-cyan-400" />
              )}
              {isPt ? "Sincronizar LLMs" : "Sync /v1/models"}
            </button>
            <a
              href={catalog?.dashboard_url || "http://127.0.0.1:3001"}
              target="_blank"
              rel="noreferrer"
              className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5"
            >
              Dashboard :3001
              <ExternalLink className="w-3 h-3 text-indigo-400" />
            </a>
          </div>
        </div>

        {/* FreeLLMAPI Connection & Key Settings */}
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="sm:col-span-2 space-y-1">
            <label className="text-[11px] font-medium text-cyan-400">
              {isPt
                ? "Chave Unificada FreeLLMAPI (salva apenas localmente fora do Git)"
                : "FreeLLMAPI Unified Key (stored locally outside Git)"}
            </label>
            <input
              type="password"
              value={form.freellmapi_api_key || ""}
              onChange={(e) => setVal("freellmapi_api_key", e.target.value)}
              placeholder="freellmapi-..."
              className="ui-input w-full px-3 py-2 text-xs font-mono border-cyan-500/35"
            />
          </div>

          <div className="space-y-1">
            <label className="text-[11px] text-[var(--text-muted)]">FreeLLMAPI Base URL</label>
            <input
              value={form.freellmapi_base_url || "http://127.0.0.1:3001/v1"}
              onChange={(e) => setVal("freellmapi_base_url", e.target.value)}
              className="ui-input w-full px-3 py-2 text-xs font-mono"
            />
          </div>

          <div className="space-y-1">
            <label className="text-[11px] text-[var(--text-muted)]">
              {isPt ? "Pasta Local (auto-detecção)" : "Local Install Dir"}
            </label>
            <input
              value={form.freellmapi_dir || "~/freellmapi"}
              onChange={(e) => setVal("freellmapi_dir", e.target.value)}
              className="ui-input w-full px-3 py-2 text-xs font-mono"
            />
          </div>
        </div>

        {/* Fast / Deep / Vision Model Selectors populated from /v1/models */}
        <div className="grid sm:grid-cols-3 gap-3 pt-1">
          {renderModelSelect(
            "freellmapi_fast_model",
            isPt ? "LLM Rápido (Live Copilot & Mock)" : "Fast LLM (Live Copilot & Mock)"
          )}
          {renderModelSelect(
            "freellmapi_deep_model",
            isPt ? "LLM Profundo (ATS & Scorecard)" : "Deep LLM (ATS & Scorecard)"
          )}
          {renderModelSelect(
            "freellmapi_vision_model",
            isPt ? "LLM Visão (Screenshots / Código)" : "Vision LLM (Screenshots / Code)"
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--border-subtle)]">
          <label className="inline-flex items-center gap-2 text-xs cursor-pointer">
            <input
              type="checkbox"
              checked={autoStart}
              onChange={(e) => setAutoStart(e.target.checked)}
              className="accent-indigo-500 w-3.5 h-3.5"
            />
            <span>
              {isPt
                ? "Iniciar FreeLLMAPI automaticamente ao inicializar este projeto"
                : "Auto-start local FreeLLMAPI on project boot"}
            </span>
          </label>
          <input
            value={form.freellmapi_start_cmd || ""}
            onChange={(e) => setVal("freellmapi_start_cmd", e.target.value)}
            placeholder={
              isPt
                ? "Comando custom de start (opcional, ex: docker compose -f ~/freellmapi/docker-compose.yml up -d)"
                : "Optional custom start command"
            }
            className="ui-input px-3 py-1.5 text-[11px] font-mono w-full sm:w-96"
          />
        </div>

        {/* Live Discovered Pool Catalog */}
        <div className="space-y-2.5 pt-2 border-t border-[var(--border-subtle)]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-indigo-400">
              {isPt
                ? `Catálogo de LLMs Disponíveis no FreeLLMAPI (${discoveredModels.length + routingModels.length})`
                : `Available FreeLLMAPI LLMs (${discoveredModels.length + routingModels.length})`}
            </span>
            {discoveredModels.length > 0 && (
              <input
                value={modelFilter}
                onChange={(e) => setModelFilter(e.target.value)}
                placeholder={isPt ? "Filtrar modelos (ex: gemini, llama, qwen)..." : "Filter models..."}
                className="ui-input px-3 py-1 text-xs w-60"
              />
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            {routingModels.map((rm) => (
              <button
                key={rm.id}
                onClick={() => handleAssignModel(rm.id, "all")}
                title={rm.description}
                className="px-3 py-1.5 rounded-xl text-[11px] font-mono font-semibold bg-gradient-to-r from-indigo-500/20 to-cyan-500/20 border border-cyan-400/35 text-cyan-300 hover:border-cyan-300 transition"
              >
                ⚡ {rm.id}
              </button>
            ))}

            {filteredPool.map((m) => (
              <div
                key={m.id}
                className="glass-subtle rounded-xl px-3 py-1.5 flex items-center gap-2 text-[11px] border border-indigo-400/20 hover:border-indigo-400/50 transition"
              >
                <span className="font-mono font-medium">{m.id}</span>
                <span className="text-[10px] text-[var(--text-muted)]">({m.owned_by})</span>
                <button
                  onClick={() => handleAssignModel(m.id, "fast")}
                  className="px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-400 hover:bg-cyan-500/30 text-[10px]"
                  title="Use for Fast (Live Copilot & Mock)"
                >
                  Fast
                </button>
                <button
                  onClick={() => handleAssignModel(m.id, "deep")}
                  className="px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-400 hover:bg-violet-500/30 text-[10px]"
                  title="Use for Deep (ATS & Scorecard)"
                >
                  Deep
                </button>
              </div>
            ))}
          </div>

          {discoveredModels.length === 0 && (
            <p className="text-[11px] text-[var(--text-muted)]">
              {catalog?.error ||
                (isPt
                  ? "Cole sua chave freellmapi-..., clique em Salvar Configurações e depois em Sincronizar LLMs para carregar todos os modelos do seu FreeLLMAPI local."
                  : "Paste your freellmapi-... key, save settings, and click Sync /v1/models to list every LLM in your FreeLLMAPI pool.")}
            </p>
          )}
        </div>
      </motion.section>

      {/* Secondary Local Engines Status Grid */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="glass-card rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold">Ollama Fallback LLM</span>
            {ollamaOnline ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            ) : (
              <XCircle className="w-4 h-4 text-amber-400" />
            )}
          </div>
          <div className="text-[11px] text-[var(--text-muted)]">
            {ollamaOnline
              ? `${ollamaModels.length} model(s): ${ollamaModels.slice(0, 3).join(", ") || "ready"}`
              : isPt
                ? "Fallback offline opcional (qwen2.5:3b / 7b)."
                : "Optional offline fallback (qwen2.5:3b / 7b)."}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold">Embeddings (ONNX)</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-[11px] text-[var(--text-muted)]">
            {localEngines.embeddings?.fastembed_installed
              ? "FastEmbed Multilingual + TF-IDF Ready"
              : "TF-IDF Ready"}
          </div>
          <button
            onClick={handleWarmupEmbeddings}
            disabled={busy === "embed"}
            className="btn-secondary w-full py-1.5 text-[11px] inline-flex items-center justify-center gap-1"
          >
            {busy === "embed" ? <Loader2 className="w-3 h-3 animate-spin" /> : <Sparkles className="w-3 h-3 text-cyan-400" />}
            {t.aiHub.warmupEmbed}
          </button>
        </div>

        <div className="glass-card rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold">Speech STT (Whisper)</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-[11px] text-[var(--text-muted)]">
            {localEngines.stt?.faster_whisper_installed
              ? `faster-whisper (${form.whisper_model || "small"} int8) + Web Speech`
              : "Browser Web Speech API"}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold">Neural TTS Voice</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-[11px] text-[var(--text-muted)]">
            edge-tts (PT-BR / EN-US) + Browser Speech Synthesis
          </div>
        </div>
      </div>

      {/* Benchmark Output */}
      {bench && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className={`glass-card rounded-2xl p-4 border text-xs ${
            bench.ok ? "border-emerald-500/35" : "border-rose-500/35"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
            <span className={bench.ok ? "text-emerald-400 font-bold" : "text-rose-400 font-bold"}>
              {bench.ok ? "✓ BENCHMARK OK" : "✕ BENCHMARK FAILED"} — {String(bench.provider)} / {String(bench.model)}
            </span>
            {Boolean(bench.ok) && (
              <span className="text-cyan-400">
                TTFT: {String(bench.ttft_ms)}ms • Total: {String(bench.total_ms)}ms • ~{String(bench.approx_tokens_per_sec)} tok/s
              </span>
            )}
          </div>
          <p className="mt-2 text-[var(--text-secondary)]">
            {String(bench.sample || bench.error || "")}
          </p>
        </motion.div>
      )}

      {/* Task Routing & Secondary Providers */}
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="glass-card rounded-2xl p-5 space-y-4">
          <h2 className="text-sm font-semibold flex items-center gap-2 text-indigo-400">
            <Cpu className="w-4 h-4" />
            {isPt ? "Roteamento Inteligente por Tarefa" : "Smart Task Routing"}
          </h2>

          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs text-[var(--text-muted)]">
                {isPt ? "Motor Rápido (Live Copilot & Mock Turns)" : "Fast Engine (Live Copilot & Mock Turns)"}
              </label>
              <select
                value={form.llm_fast_provider || "freellmapi"}
                onChange={(e) => setVal("llm_fast_provider", e.target.value)}
                className="ui-input w-full px-3 py-2 text-xs"
              >
                {providerOptions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs text-[var(--text-muted)]">
                {isPt ? "Motor Profundo (Reescrita ATS, Tradução & Scorecard)" : "Deep Engine (ATS Rewrite, Translation & Scorecard)"}
              </label>
              <select
                value={form.llm_deep_provider || "freellmapi"}
                onChange={(e) => setVal("llm_deep_provider", e.target.value)}
                className="ui-input w-full px-3 py-2 text-xs"
              >
                {providerOptions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs text-[var(--text-muted)]">
                {isPt ? "Motor de Visão (Screenshots de Código / Diagramas)" : "Vision Engine (Code & Diagram Screenshots)"}
              </label>
              <select
                value={form.llm_vision_provider || "freellmapi"}
                onChange={(e) => setVal("llm_vision_provider", e.target.value)}
                className="ui-input w-full px-3 py-2 text-xs"
              >
                {providerOptions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="pt-2 border-t border-[var(--border-subtle)] grid sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-[11px] text-[var(--text-muted)]">Ollama URL (Fallback)</label>
                <input
                  value={form.ollama_base_url || ""}
                  onChange={(e) => setVal("ollama_base_url", e.target.value)}
                  className="ui-input w-full px-3 py-2 text-xs font-mono"
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-[var(--text-muted)]">Ollama Fast / Deep</label>
                <input
                  value={form.ollama_deep_model || ""}
                  onChange={(e) => setVal("ollama_deep_model", e.target.value)}
                  className="ui-input w-full px-3 py-2 text-xs font-mono"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Optional Direct BYOK Providers */}
        <div className="glass-card rounded-2xl p-5 space-y-4">
          <h2 className="text-sm font-semibold flex items-center gap-2 text-emerald-400">
            <KeyRound className="w-4 h-4" />
            {isPt ? "Chaves Diretas BYOK (Fallbacks Opcionais)" : "Optional Direct BYOK Fallbacks"}
          </h2>
          <p className="text-[11px] text-[var(--text-muted)]">
            {isPt
              ? "Opcional se você já gerencia tudo no FreeLLMAPI — todas as chaves ficam apenas no seu ambiente local."
              : "Optional when using FreeLLMAPI — all keys stay strictly on your local machine."}
          </p>

          <div className="space-y-3">
            {[
              { key: "groq_api_key", modelKey: "groq_deep_model", label: "Groq API Key (LLM + Whisper STT)" },
              { key: "gemini_api_key", modelKey: "gemini_fast_model", label: "Google Gemini API Key" },
              { key: "openrouter_api_key", modelKey: "openrouter_deep_model", label: "OpenRouter API Key" },
              { key: "openai_api_key", modelKey: "openai_fast_model", label: "OpenAI API Key" },
            ].map((item) => (
              <div key={item.key} className="grid sm:grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <label className="text-[11px] text-[var(--text-muted)]">{item.label}</label>
                  <input
                    type="password"
                    value={form[item.key] || ""}
                    onChange={(e) => setVal(item.key, e.target.value)}
                    placeholder="sk-... / gsk_... / AIza..."
                    className="ui-input w-full px-3 py-2 text-xs font-mono"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-[11px] text-[var(--text-muted)]">Model</label>
                  <input
                    value={form[item.modelKey] || ""}
                    onChange={(e) => setVal(item.modelKey, e.target.value)}
                    className="ui-input w-full px-3 py-2 text-xs font-mono"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

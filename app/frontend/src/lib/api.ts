import type {
  ATSAnalysis,
  ATSOptimizeResult,
  CopilotSession,
  FreeLLMAPICatalog,
  JobItem,
  MockSession,
  PrepQuestion,
  ResumeItem,
  StoryItem,
  SystemOverview,
} from "../types";

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const errText = await res.text().catch(() => res.statusText);
    throw new Error(errText || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/** Stream SSE responses from POST endpoints (EventSource only supports GET). */
export async function streamPostSSE(
  url: string,
  body: Record<string, unknown>,
  onEvent: (event: Record<string, unknown>) => void
): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Stream error HTTP ${res.status}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const part of parts) {
      const dataLine = part
        .split("\n")
        .filter((ln) => ln.startsWith("data:"))
        .map((ln) => ln.slice(5).trim())
        .join("\n");
      if (!dataLine) continue;
      try {
        onEvent(JSON.parse(dataLine));
      } catch {
        // Ignore malformed SSE chunk
      }
    }
  }
}

export const api = {
  // System & AI Hub
  getOverview: () => req<SystemOverview>("/api/system/overview"),
  getDiagnostics: () => req<Record<string, unknown>>("/api/system/diagnostics"),
  getSettings: () => req<Record<string, unknown>>("/api/system/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    req<{ settings: Record<string, unknown>; diagnostics: Record<string, unknown> }>(
      "/api/system/settings",
      { method: "PATCH", body: JSON.stringify(payload) }
    ),
  runBenchmark: (profile: "fast" | "deep" | "vision" = "fast", provider?: string, model?: string) =>
    req<Record<string, unknown>>("/api/system/benchmark", {
      method: "POST",
      body: JSON.stringify({ profile, provider: provider || null, model: model || null }),
    }),
  warmupEmbeddings: () =>
    req<Record<string, unknown>>("/api/system/warmup-embeddings", { method: "POST" }),
  getFreeLLMModels: (refresh = false) =>
    req<FreeLLMAPICatalog>(`/api/system/freellmapi/models?refresh=${refresh}`),
  startFreeLLMAPI: () =>
    req<FreeLLMAPICatalog & { diagnostics?: Record<string, unknown> }>(
      "/api/system/freellmapi/start",
      { method: "POST" }
    ),
  selectFreeLLMModel: (model: string, target: "fast" | "deep" | "vision" | "all" = "all") =>
    req<{ ok: boolean; selected_model: string; target: string }>(
      "/api/system/freellmapi/select-model",
      { method: "POST", body: JSON.stringify({ model, target }) }
    ),

  // Resumes & Jobs
  listResumes: () => req<ResumeItem[]>("/api/resumes"),
  createResume: (payload: {
    title: string;
    raw_text: string;
    language?: string;
    is_master?: boolean;
    replace_existing?: boolean;
  }) => req<ResumeItem>("/api/resumes", { method: "POST", body: JSON.stringify(payload) }),
  uploadResume: async (file: File, title = "", isMaster = false): Promise<ResumeItem> => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", title);
    fd.append("is_master", String(isMaster));
    const res = await fetch("/api/resumes/upload", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  deleteResume: (id: string) => req(`/api/resumes/${id}`, { method: "DELETE" }),

  listJobs: () => req<JobItem[]>("/api/jobs"),
  createJob: (payload: {
    title: string;
    description: string;
    company?: string;
    seniority?: string;
    language?: string;
    replace_existing?: boolean;
  }) => req<JobItem>("/api/jobs", { method: "POST", body: JSON.stringify(payload) }),
  deleteJob: (id: string) => req(`/api/jobs/${id}`, { method: "DELETE" }),

  // ATS Engine
  analyzeATS: (payload: {
    resume_text: string;
    job_description: string;
    target_role?: string;
    resume_id?: string | null;
    job_id?: string | null;
    language?: string;
  }) =>
    req<{ report_id: string; analysis: ATSAnalysis }>("/api/ats/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  optimizeATS: (payload: {
    resume_text: string;
    job_description: string;
    target_role?: string;
    resume_id?: string | null;
    job_id?: string | null;
    language?: string;
  }) =>
    req<ATSOptimizeResult>("/api/ats/optimize", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  applyATSSuggestions: (payload: {
    resume_text: string;
    job_description: string;
    target_role?: string;
    confirmed_skills: string[];
    applied_recommendations: Array<{ category: string; title: string; detail: string }>;
    target_pages?: number | null;
    user_notes?: string;
    resume_id?: string | null;
    job_id?: string | null;
    language?: string;
  }) =>
    req<ATSOptimizeResult>("/api/ats/apply-suggestions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  translateResume: (payload: {
    resume_text: string;
    target_language: string;
    target_role?: string;
  }) =>
    req<{ ok: boolean; translated_markdown: string; terminology_notes: string[] }>(
      "/api/ats/translate",
      { method: "POST", body: JSON.stringify(payload) }
    ),

  generateCoverLetter: (payload: {
    resume_text: string;
    job_description: string;
    company: string;
    role_title: string;
    language: string;
    tone?: string;
  }) =>
    req<{
      ok: boolean;
      cover_letter: string;
      recruiter_message: string;
      talking_points: string[];
    }>("/api/ats/cover-letter", { method: "POST", body: JSON.stringify(payload) }),

  exportResumeFile: async (
    format: "pdf" | "docx",
    markdown_text: string,
    filename: string,
    template = "modern_indigo"
  ): Promise<void> => {
    const res = await fetch(`/api/ats/export/${format}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ markdown_text, filename, template }),
    });
    if (!res.ok) throw new Error(`Export failed (${res.status})`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${filename}.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  },

  // Mock Interview
  listMockSessions: () => req<MockSession[]>("/api/mock/sessions"),
  createMockSession: (payload: Record<string, unknown>) =>
    req<MockSession>("/api/mock/sessions", { method: "POST", body: JSON.stringify(payload) }),
  getMockSession: (id: string) => req<MockSession>(`/api/mock/sessions/${id}`),
  deleteMockSession: (id: string) => req(`/api/mock/sessions/${id}`, { method: "DELETE" }),
  finishMockSession: (id: string) =>
    req<MockSession>(`/api/mock/sessions/${id}/finish`, { method: "POST" }),
  transcribeAudio: async (blob: Blob, language: string) => {
    const fd = new FormData();
    fd.append("audio", blob, "recording.webm");
    fd.append("language", language);
    const res = await fetch("/api/mock/transcribe", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<{ text: string; provider: string; is_question: boolean }>;
  },
  synthesizeTTS: async (text: string, language: string, style = "balanced"): Promise<Blob | null> => {
    const res = await fetch("/api/mock/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language, style }),
    });
    if (!res.ok) return null;
    return res.blob();
  },

  // Live Copilot
  listCopilotSessions: () => req<CopilotSession[]>("/api/copilot/sessions"),
  createCopilotSession: (payload: Record<string, unknown>) =>
    req<CopilotSession>("/api/copilot/sessions", { method: "POST", body: JSON.stringify(payload) }),
  getCopilotSession: (id: string) => req<CopilotSession>(`/api/copilot/sessions/${id}`),
  analyzeVisionOrCode: (sessionId: string, payload: Record<string, unknown>) =>
    req<{ ok: boolean; answer: string; provider: string; model: string; latency_ms: number }>(
      `/api/copilot/sessions/${sessionId}/vision`,
      { method: "POST", body: JSON.stringify(payload) }
    ),
  endCopilotSession: (id: string) =>
    req<CopilotSession>(`/api/copilot/sessions/${id}/end`, { method: "POST" }),

  // Prep & Story Bank
  listStories: () => req<StoryItem[]>("/api/prep/stories"),
  createStory: (payload: Record<string, unknown>) =>
    req<StoryItem>("/api/prep/stories", { method: "POST", body: JSON.stringify(payload) }),
  deleteStory: (id: string) => req(`/api/prep/stories/${id}`, { method: "DELETE" }),
  matchStories: (question: string, top_k = 3) =>
    req<StoryItem[]>("/api/prep/stories/match", {
      method: "POST",
      body: JSON.stringify({ question, top_k }),
    }),
  listQuestionBanks: () =>
    req<Array<{ id: string; role_title: string; company: string; seniority: string; language: string; items: PrepQuestion[]; created_at: string }>>(
      "/api/prep/questions"
    ),
  generateQuestions: (payload: Record<string, unknown>) =>
    req<{ id: string; items: PrepQuestion[]; used_ai: boolean; ai_meta: Record<string, unknown> }>(
      "/api/prep/questions/generate",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  bilingualCoach: (payload: { text: string; role_title?: string; direction: string }) =>
    req<{
      ok: boolean;
      polished_answer: string;
      concise_spoken_version: string;
      false_friends_and_fixes: Array<{ original: string; better: string; why: string }>;
      power_vocabulary: string[];
      pronunciation_or_delivery_tips: string[];
    }>("/api/prep/bilingual-coach", { method: "POST", body: JSON.stringify(payload) }),
};

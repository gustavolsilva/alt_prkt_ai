export type UILanguage = "pt-BR" | "en-US";
export type NavTab = "dashboard" | "ats" | "mock" | "copilot" | "prep" | "ai-hub";

export interface ResumeItem {
  id: string;
  title: string;
  language: string;
  source_filename: string;
  raw_text: string;
  structured: Record<string, unknown>;
  layout_diagnostics: {
    warnings?: string[];
    page_count?: number;
    has_tables?: boolean;
    has_images?: boolean;
    suspected_multi_column?: boolean;
    is_scanned_image_pdf?: boolean;
  };
  is_master: boolean;
  created_at: string;
  updated_at: string;
}

export interface JobItem {
  id: string;
  title: string;
  company: string;
  seniority: string;
  language: string;
  description: string;
  created_at: string;
}

export interface ATSDimension {
  key: string;
  label: string;
  score: number;
  weight: number;
}

export interface ATSRequirementMatch {
  requirement: string;
  score: number;
  status: "matched" | "partial" | "missing";
  best_evidence: string;
}

export interface ATSAnalysis {
  overall_score: number;
  tier: string;
  resume_language: string;
  job_language: string;
  embedding_backend: string;
  dimensions: ATSDimension[];
  keywords: {
    matched_skills: string[];
    missing_skills: string[];
    matched_domain_terms: string[];
    missing_domain_terms: string[];
    extra_resume_skills: string[];
  };
  requirement_matches: ATSRequirementMatch[];
  structure: {
    word_count: number;
    bullet_count: number;
    quantified_bullets: number;
    weak_phrases_count: number;
    sections_detected: string[];
    missing_sections: string[];
    layout_issues: string[];
    contact_found: { name: boolean; email: boolean; phone: boolean; links: number };
  };
  seniority: {
    detected_resume: string;
    detected_job: string;
  };
  recommendations: Array<{
    priority: "high" | "medium" | "low";
    category: string;
    title: string;
    detail: string;
  }>;
}

export interface BulletImprovement {
  section: string;
  before: string;
  after: string;
  reason: string;
}

export interface ATSOptimizeResult {
  report_id: string;
  used_ai: boolean;
  ai_meta: { provider: string; model: string; latency_ms?: number; error?: string | null };
  before_score: number;
  after_score: number;
  score_delta: number;
  before_analysis: ATSAnalysis;
  after_analysis: ATSAnalysis;
  optimization: {
    headline?: string;
    optimized_summary?: string;
    optimized_skills?: string[];
    bullet_improvements?: BulletImprovement[];
    optimized_resume_markdown?: string;
    keywords_integrated?: string[];
    confirmation_needed?: Array<{ skill: string; suggestion: string }>;
    strategic_notes?: string[];
  };
}

export interface MockMessage {
  role: "interviewer" | "candidate";
  content: string;
  code?: string;
  code_language?: string;
  timestamp: string;
  provider?: string;
  model?: string;
}

export interface MockScorecard {
  overall_score: number;
  hiring_signal: string;
  summary: string;
  dimensions: Array<{ name: string; score: number; feedback: string }>;
  strengths: string[];
  gaps: string[];
  answer_upgrades: Array<{
    question: string;
    candidate_summary: string;
    upgraded_answer: string;
  }>;
  next_study_plan: string[];
  ai_meta?: { provider: string; model: string; used_ai?: boolean };
}

export interface MockSession {
  id: string;
  title: string;
  resume_id: string | null;
  job_id: string | null;
  role_title: string;
  company: string;
  interview_type: string;
  seniority: string;
  interviewer_style: string;
  language: string;
  status: "active" | "completed";
  messages: MockMessage[];
  scorecard: Partial<MockScorecard>;
  created_at: string;
  updated_at: string;
}

export interface TranscriptEntry {
  speaker: "interviewer" | "candidate";
  text: string;
  is_question?: boolean;
  timestamp: string;
}

export interface CopilotSuggestion {
  question: string;
  mode: string;
  answer: string;
  provider?: string;
  model?: string;
  latency_ms?: number;
  timestamp: string;
}

export interface CopilotSession {
  id: string;
  title: string;
  resume_id: string | null;
  job_id: string | null;
  role_title: string;
  company: string;
  language: string;
  status: "active" | "completed";
  transcript: TranscriptEntry[];
  suggestions: CopilotSuggestion[];
  summary: {
    key_topics?: string[];
    questions_asked?: string[];
    action_items?: string[];
    thank_you_email?: string;
  };
  created_at: string;
  updated_at: string;
}

export interface StoryItem {
  id: string;
  title: string;
  language: string;
  category: string;
  tags: string[];
  situation: string;
  task: string;
  action: string;
  result: string;
  metrics: string;
  relevance_score?: number;
  created_at: string;
  updated_at: string;
}

export interface PrepQuestion {
  category: string;
  difficulty: string;
  question: string;
  what_they_evaluate: string;
  pitfalls: string;
  tailored_answer_framework: string;
}

export interface FreeLLMModelInfo {
  id: string;
  owned_by: string;
  category: string;
  description: string;
}

export interface FreeLLMAPICatalog {
  online: boolean;
  authenticated: boolean;
  has_key: boolean;
  base_url: string;
  dashboard_url: string;
  status: string;
  routing_models: FreeLLMModelInfo[];
  models: FreeLLMModelInfo[];
  all_model_ids: string[];
  error?: string | null;
  started?: boolean;
  already_running?: boolean;
  method?: string;
  detail?: string;
}

export interface SystemOverview {
  counts: {
    resumes: number;
    jobs: number;
    ats_reports: number;
    mock_sessions: number;
    copilot_sessions: number;
    stories: number;
  };
  metrics: {
    avg_ats_score: number;
    avg_mock_score: number;
    best_ats_score: number;
  };
  recent_reports: Array<{
    id: string;
    overall_score: number;
    language: string;
    tier: string;
    created_at: string;
  }>;
  recent_mocks: Array<{
    id: string;
    title: string;
    interview_type: string;
    language: string;
    status: string;
    score?: number;
    updated_at: string;
  }>;
  ai_ready: boolean;
  ollama_online: boolean;
  routing: {
    fast: { provider: string; model: string };
    deep: { provider: string; model: string };
    vision: { provider: string; model: string };
  };
  freellmapi?: {
    online: boolean;
    authenticated: boolean;
    has_key: boolean;
    dashboard_url: string;
    models_count: number;
    routing_models: FreeLLMModelInfo[];
    models: FreeLLMModelInfo[];
  };
}

# Free Adapt CV & Interview AI (`alt_prkt_ai`)

Alternativa **100% open-source, ilimitada, privada (local-first) e bilíngue (Português PT-BR & Inglês EN-US)** ao Parakeet AI — reunindo **Otimizador ATS de Currículos**, **Simulador de Mock Interview (Voz, Texto & Live Coding)**, **Live Interview Copilot em Tempo Real**, **Story Bank STAR com RAG Semântico** e **Central de Motores de IA Híbrida** (com suporte nativo ao **FreeLLMAPI local**).

---

## Arquitetura Geral

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind v4 + Framer Motion\n(Aurora Minimalist UI • Waveform Canvas 60fps • Ctrl+K)"]
    API["FastAPI Backend\n(REST • SSE Streaming • Real-Time Audio WebSocket)"]

    subgraph Core["Orquestração & Inteligência (PT-BR / EN-US)"]
        Router["Hybrid AI Router\n(Perfis: Fast / Deep / Vision + Fallback Chain)"]
        Prompts["Bilingual Prompts & Rubrics\n(Language Lock • Identity Guardrail • STAR • Coding)"]
        RAG["Semantic Story Bank RAG\n(FastEmbed ONNX Multilingual + TF-IDF)"]
    end

    subgraph Engines["Motores Open-Source"]
        ATS["ATS 5-Axis Scorer + PDF/DOCX Parser & Exporters"]
        Mock["Mock Interview Engine + Hiring Scorecard"]
        Copilot["Live Copilot Engine + Question Detector + Vision"]
        Speech["Faster-Whisper (int8 CPU) + Groq Whisper + Edge-TTS"]
    end

    subgraph Providers["Provedores LLM (Sem Limite)"]
        FreeLLM["FreeLLMAPI Local Gateway (:3001/v1)\nAuto-boot • /v1/models Pool • auto / auto:fast / auto:smart / fusion"]
        Local["Fallback Local Offline: Ollama (Qwen 2.5) / llama.cpp (.gguf)"]
        BYOK["BYOK Opcional: Groq / Gemini / OpenRouter / OpenAI"]
    end

    DB[("SQLite Async WAL\nCurrículos, Vagas, Relatórios ATS, Sessões, Story Bank")]

    UI <-->|"HTTP / SSE / WebSocket"| API
    API --> ATS & Mock & Copilot
    ATS & Mock & Copilot --> Router & Prompts & RAG
    Mock & Copilot --> Speech
    Router --> FreeLLM & Local & BYOK
    API <--> DB
```

---

## Módulos & Funcionalidades

### 1. Motor ATS & Otimizador de Currículos (PT-BR & EN-US)
- **Ingestão Universal & Diagnóstico de Layout**: upload drag-and-drop de **PDF, DOCX, TXT/MD** com detecção automática de tabelas, múltiplas colunas, imagens e PDFs escaneados sem texto selecionável.
- **Score ATS Auditável em 5 Eixos**:
  1. *Keywords & Hard Skills* (32%) — taxonomia bilíngue com mapa de sinônimos cross-language (PT-BR ↔ EN-US) e extração dinâmica de termos da vaga.
  2. *Aderência Semântica* (24%) — similaridade vetorial global e requisito a requisito (`fastembed` ONNX + fallback TF-IDF híbrido).
  3. *Impacto & Métricas* (18%) — detecção de verbos de ação fortes e quantificação numérica (%, moeda, latência, escala) em bullets e prosa.
  4. *Estrutura & Parseabilidade ATS* (16%) — verificação de seções essenciais (`Summary`, `Skills`, `Experience`, `Education`), cabeçalhos Markdown/negrito e densidade.
  5. *Cargo & Senioridade* (10%) — alinhamento de nível e título alvo.
- **Auto-Aplicar com Confirmação do Usuário**:
  - Chips clicáveis nas **Skills Faltantes** para confirmar apenas o que você realmente domina.
  - Checkboxes e botão **Auto-aplicar** em cada recomendação (incluindo meta de condensação automática para **1 página** ou **1–2 páginas**), com suporte a contexto opcional.
- **Travamento Automático de Idioma & Guardrails**:
  - Modo padrão **`Auto (Idioma do CV)`** identifica automaticamente o idioma do currículo importado e mantém 100% da reescrita nesse mesmo idioma.
  - **Guardrail Anti-Alucinação**: rejeita automaticamente respostas que troquem sua identidade por placeholders ou reduzam seu score artificialmente, além de oferecer botão **Restaurar Original**.
- **Biblioteca Organizada**: ao salvar ou importar currículos/vagas com nomes repetidos, oferece **Substituir existente** ou gera sufixo sequencial automático (`Nome (2)`, `Nome (3)`).
- **Tradução PT-BR ↔ EN-US, Cover Letter & Exportação**: localização idiomática intencional, geração de Cover Letter + Pitch para Recrutador e exportação **PDF & DOCX ATS-safe** (1 coluna limpa, texto 100% selecionável).

### 2. Simulador de Mock Interview (Voz, Texto & Live Coding)
- Rodadas configuráveis: *Triagem RH*, *Comportamental (STAR)*, *Técnica Profunda*, *Live Coding*, *System Design* e *Case de Produto/Negócio*, com estilo do entrevistador (*Acolhedor*, *Equilibrado*, *Rigoroso/FAANG*).
- Voz bidirecional (**Edge-TTS / Web Speech** + microfone com **Faster-Whisper / Web Speech** e visualizador de waveform 60fps) + editor técnico/whiteboard embutido.
- **Scorecard Pós-Entrevista**: nota 0–100, sinal de contratação, 5 competências avaliadas, pontos fortes, gaps, versão turbinada das suas respostas e plano de estudos.

### 3. Live Interview Copilot (Assistente em Tempo Real)
- Captura de áudio da aba da chamada (**Google Meet, Zoom Web, Teams Web** via `getDisplayMedia`) ou microfone, com transcrição contínua via **WebSocket** (`/api/copilot/ws/{session_id}`).
- Detector bilíngue de perguntas e streaming instantâneo em 4 modos (**Tópicos Rápidos**, **STAR**, **Técnico/Código**, **Perguntas ao Entrevistador**), injetando automaticamente os cases mais relevantes do seu **Story Bank** via busca semântica.
- **Análise de Código & Screenshot (`Ctrl+V`)**, **Modo Teleprompter minimalista** com fonte ajustável e resumo pós-entrevista com e-mail de follow-up.

### 4. Prep Hub, Story Bank (STAR) & Coach Bilíngue
- Gerador ilimitado de bancos de perguntas sob medida (com rubrica oculta do avaliador, armadilhas e roteiro de resposta).
- **Story Bank STAR** reutilizável com testador de busca semântica (RAG).
- **Coach Bilíngue PT ↔ EN** com correção de falsos cognatos, vocabulário executivo e script falado de 60 segundos.

### 5. Central de Motores de IA (FreeLLMAPI Local + Híbrida & Sem Limites)
- **FreeLLMAPI Local Gateway como Motor Padrão**: ao iniciar o projeto (`./app/scripts/run.sh`), o sistema auto-detecta e executa sua instância local do **FreeLLMAPI** (`~/freellmapi`, container Docker existente, comando customizado ou fallback Docker Compose em `app/scripts/docker-compose.freellmapi.yml` na porta `3001`), autentica com sua chave unificada (`FREELLMAPI_API_KEY`) e sincroniza dinamicamente **todas as LLMs do seu pool (`GET /v1/models`)** + os modos nativos (`auto`, `auto:fast`, `auto:smart`, `fusion`).
- **Otimização de Latência**: supressão automática de *thinking overhead* (`reasoning_effort="none"` com fallback gracioso) para respostas rápidas em modelos de raciocínio, além de **seletor rápido de LLM diretamente na Sidebar**.
- **Fallbacks 100% Offline & BYOK**: Ollama (`qwen2.5:3b` / `qwen2.5:7b`), **`llama-cpp-python` (.gguf embarcado)**, **`fastembed` ONNX (`intfloat/multilingual-e5-small`)**, **`faster-whisper` (int8 CPU)**, **`edge-tts`** e chaves BYOK opcionais (**Groq**, **Google Gemini**, **OpenRouter**, **OpenAI**).

---

## Stack & Motores Utilizados

| Camada | Tecnologias Open-Source |
|---|---|
| **Backend & API** | Python 3.12 (`uv`), FastAPI, Uvicorn, Pydantic v2, SSE-Starlette, WebSockets, SQLite (`aiosqlite` WAL) |
| **Frontend** | React 19, TypeScript, Vite 6, Tailwind CSS v4, Framer Motion, Lucide Icons, React Markdown (`nodeenv` no `.venv`) |
| **IA & NLP** | FreeLLMAPI (`:3001/v1`), Ollama / `llama-cpp-python`, `fastembed` (`multilingual-e5-small` ONNX) + TF-IDF (`scikit-learn`) |
| **Áudio & Documentos** | `faster-whisper` (`CTranslate2` int8), `edge-tts`, `pdfplumber`, `pypdf`, `python-docx`, `reportlab` |
| **Qualidade** | `pytest`, `pytest-asyncio`, `ruff`, `tsc -b` |

---

## Principais Endpoints da API

| Grupo | Endpoints Principais |
|---|---|
| **Sistema & IA Hub** | `GET /api/system/health`, `GET /api/system/overview`, `GET /api/system/diagnostics`, `PATCH /api/system/settings`, `POST /api/system/benchmark`, `POST /api/system/warmup-embeddings` |
| **FreeLLMAPI** | `GET /api/system/freellmapi/models`, `POST /api/system/freellmapi/start`, `POST /api/system/freellmapi/select-model` |
| **Currículos & ATS** | `GET/POST /api/resumes`, `POST /api/resumes/upload`, `GET/POST /api/jobs`, `POST /api/ats/analyze`, `POST /api/ats/optimize`, `POST /api/ats/apply-suggestions`, `POST /api/ats/translate`, `POST /api/ats/cover-letter`, `POST /api/ats/export/{pdf\|docx}` |
| **Mock Interview** | `GET/POST /api/mock/sessions`, `POST /api/mock/sessions/{id}/reply` (SSE), `POST /api/mock/sessions/{id}/finish`, `POST /api/mock/transcribe`, `POST /api/mock/tts` |
| **Live Copilot** | `GET/POST /api/copilot/sessions`, `POST /api/copilot/sessions/{id}/ask` (SSE), `POST /api/copilot/sessions/{id}/vision`, `POST /api/copilot/sessions/{id}/end`, `WS /api/copilot/ws/{id}` |
| **Prep & Story Bank** | `GET/POST/PATCH/DELETE /api/prep/stories`, `POST /api/prep/stories/match`, `GET/POST /api/prep/questions/generate`, `POST /api/prep/bilingual-coach` |

---

## Organização do Repositório (Raiz Limpa)

```text
alt_prkt_ai/
├── .gitignore                          # Regras completas (venvs, .env, modelos, bancos SQLite, builds)
├── Readme.md                           # Documentação principal
├── docs/
│   └── architecture.md                 # Arquitetura detalhada e Decision Log
└── app/                                # Aplicação autocontida (Python uv + Node virtualizado via nodeenv)
    ├── pyproject.toml                  # Dependências Python + extras (local-ml, embedded-llm, frontend, dev)
    ├── uv.lock                         # Lockfile determinístico
    ├── .env.example                    # Modelo de variáveis de ambiente
    ├── backend/                        # FastAPI, AI Router, Motores ATS/Speech/RAG, Serviços e SQLite
    ├── frontend/                       # React + TypeScript + Vite + Tailwind CSS + Framer Motion + Favicon
    ├── scripts/                        # run.sh, bootstrap_freellmapi.py, setup_local_ai.sh e compose fallback
    └── tests/                          # Suíte automatizada pytest
```

---

## Como Instalar e Executar (Ambiente Virtualizado com `uv`)

Todo o ambiente — **Python 3.12** e **Node.js 22 LTS** (via `nodeenv`) — é virtualizado dentro de `app/.venv/`, sem poluir o sistema operacional.

### 1. Configurar sua Chave do FreeLLMAPI & Iniciar (1 comando)

```bash
cp app/.env.example app/.env
# Edite app/.env e cole sua chave unificada gerada no FreeLLMAPI:
# FREELLMAPI_API_KEY=freellmapi-sua-chave-aqui

# Inicia toda a stack (venv uv + Node 22 + build React + FreeLLMAPI :3001 + AdaptCV AI :8000)
./app/scripts/run.sh
```

Acesse **`http://127.0.0.1:8000`** no navegador.
> Você também pode gerenciar sua chave, iniciar/sincronizar `/v1/models` e alternar entre qualquer LLM do pool diretamente na aba **Central de IA** ou pelo seletor rápido na **Sidebar**.

### 2. Passo a Passo Manual

```bash
cd app

# 1. Criar ambiente virtual Python 3.12 com uv e instalar dependências
uv sync --python 3.12 --extra local-ml --extra frontend --extra dev

# 2. Virtualizar Node.js 22 dentro do mesmo .venv e compilar o frontend React
uv run nodeenv -p --node=22.14.0
uv run npm --prefix frontend install
uv run npm --prefix frontend run build

# 3. (Opcional) Subir/validar FreeLLMAPI local e listar modelos
uv run python scripts/bootstrap_freellmapi.py

# 4. Iniciar servidor unificado (API + WebSocket + Interface React)
uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

> **Modo Desenvolvimento Frontend (HMR):** em um segundo terminal dentro de `app/`, execute `uv run npm --prefix frontend run dev` (porta `5173` com proxy automático para a API na `8000`).

### 3. Modelos de IA 100% Offline (Opcional)

```bash
./app/scripts/setup_local_ai.sh
```

---

## Testes & Qualidade

```bash
cd app
uv run ruff check backend tests scripts
uv run pytest -v
```

Consulte [docs/architecture.md](docs/architecture.md) para detalhes técnicos adicionais e o Decision Log do projeto.

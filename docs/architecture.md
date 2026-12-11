# Arquitetura Técnica — AdaptCV & Interview AI (`alt_prkt_ai`)

## Visão Arquitetural

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind + Framer Motion\n(Aurora Minimalist UI, Canvas Waveform, Ctrl+K)"]
    API["FastAPI Backend\n(REST, SSE Streaming, Real-Time Audio WebSocket)"]

    subgraph Core["Orquestração & Inteligência (PT-BR / EN)"]
        Router["Hybrid AI Router\n(Fast / Deep / Vision Profiles + Fallback Chain)"]
        Prompts["Bilingual Prompts & Rubrics\n(Truth-Preserving ATS, STAR, Tech, Coding, Coach)"]
        RAG["Semantic Story Bank RAG\n(FastEmbed ONNX Multilingual + TF-IDF)"]
    end

    subgraph Engines["Motores Open-Source"]
        ATS["ATS 5-Axis Scorer + PDF/DOCX Parser & Exporters"]
        Mock["Mock Interview Engine + Hiring Scorecard"]
        Copilot["Live Copilot Engine + Question Detector + Vision"]
        Speech["Faster-Whisper (int8 CPU) + Groq Whisper + Edge-TTS"]
    end

    subgraph Providers["Provedores LLM (Sem Paywall)"]
        FreeLLM["FreeLLMAPI Local Gateway (:3001/v1)\nAuto-started • /v1/models Pool • auto:fast / auto:smart / fusion"]
        Local["Fallback Local: Ollama (Qwen 2.5) / llama.cpp (.gguf)"]
        BYOK["BYOK Direto Opcional: Groq / Gemini / OpenRouter / OpenAI"]
    end

    DB[("SQLite Async WAL\nResumes, Jobs, ATS Reports, Sessions, Story Bank")]

    UI <-->|"HTTP / SSE / WebSocket"| API
    API --> ATS & Mock & Copilot
    ATS & Mock & Copilot --> Router & Prompts & RAG
    Mock & Copilot --> Speech
    Router --> FreeLLM & Local & BYOK
    API <--> DB
```

## Pilares Técnicos

1. **FreeLLMAPI Local Gateway & Roteamento Híbrido (`app/backend/engines/freellmapi_manager.py` + `ai_router.py`)**
   - Na inicialização (`app/scripts/run.sh` -> `bootstrap_freellmapi.py` e lifespan do FastAPI), detecta automaticamente o **FreeLLMAPI** local (`~/freellmapi`, container Docker existente, comando customizado ou compose fallback em `app/scripts/docker-compose.freellmapi.yml`), aguarda a porta `3001`, autentica com `FREELLMAPI_API_KEY` e descobre dinamicamente todas as LLMs via `GET /v1/models`.
   - Perfis independentes (`fast` -> `auto:fast`, `deep` -> `auto:smart`, `vision` -> `auto`) com troca instantânea para qualquer modelo do pool ou `fusion` pela Sidebar e Central de IA.
   - Cadeia automática de fallback: se o FreeLLMAPI estiver indisponível, cai automaticamente para Ollama local / BYOK / heurísticas determinísticas.

2. **Motor ATS Auditável em 5 Dimensões (`app/backend/engines/ats_scorer.py`)**
   - **Keywords & Hard Skills (32%)**: taxonomia bilíngue com mapa de sinônimos cross-language (PT-BR ↔ EN) + extração dinâmica de termos e bigramas da JD para qualquer setor.
   - **Aderência Semântica (24%)**: similaridade vetorial global + requisito a requisito via `fastembed` ONNX (`intfloat/multilingual-e5-small`) com fallback instantâneo híbrido word+char TF-IDF.
   - **Impacto & Métricas (18%)**: detecção de verbos de ação fortes (PT/EN), métricas quantitativas (%, moeda, latência, escala) e penalização de expressões passivas.
   - **Estrutura & Parseabilidade ATS (16%)**: análise real de layout PDF/DOCX (`pdfplumber`/`python-docx`) detectando tabelas, imagens, múltiplas colunas e PDFs escaneados.
   - **Cargo & Senioridade (10%)**: alinhamento de título alvo e faixa de senioridade.

3. **Pipeline de Áudio em Tempo Real (`app/backend/engines/speech.py` & `routes_copilot.py`)**
   - Captura dupla no navegador: áudio da aba de videoconferência (`getDisplayMedia`) e microfone (`getUserMedia`), transmitindo chunks binários via WebSocket para transcrição em `faster-whisper` (`int8` CPU) ou `Groq Whisper`, complementado pela Web Speech API para latência imediata.
   - Detector bilíngue de perguntas dispara automaticamente o RAG do Story Bank e o streaming da resposta no teleprompter.

4. **Frontend Virtualizado no Mesmo `.venv`**
   - O ambiente Python criado via `uv` (Python 3.12) inclui `nodeenv` no extra `frontend`, instalando Node.js 22 LTS dentro de `app/.venv/bin/` para compilar o SPA React/TypeScript/Tailwind/Framer Motion em `app/frontend/dist/`, servido diretamente pelo FastAPI em produção.

## Decision Log

| Decisão | Alternativas Consideradas | Motivo |
|---|---|---|
| **Híbrido (Local padrão + BYOK)** | 100% Local estrito; SaaS pago | Uso ilimitado e privado em CPU (15 GB RAM) com opção de latência <1s via BYOK |
| **React + TS + Tailwind v4 + Framer Motion** | HTML puro; Streamlit | Interface minimalista colorida (*Aurora*), micro-interações fluidas, waveform Canvas 60fps e tipagem estrita |
| **`nodeenv` dentro do `.venv` do `uv`** | Node global via apt/nvm | Virtualização completa declarada em `pyproject.toml` mantendo o SO limpo |
| **`fastembed` ONNX + `faster-whisper` CTranslate2** | PyTorch + Whisper padrão | Reduz footprint de >2.5 GB para ~200 MB e otimiza inferência em CPU sem GPU |
| **ReportLab + `python-docx` single-column** | HTML-to-PDF com tabelas/colunas | Exportações 100% selecionáveis e compatíveis com Gupy, Workday, Greenhouse e Lever |

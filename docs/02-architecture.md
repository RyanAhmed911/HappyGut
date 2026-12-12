# Step 2: Architecture and stack

> **Note (20 Nov 2026):** this document describes the target architecture, including parts not built yet (Neo4j, pgvector retrieval, guideline RAG, Hugging Face hosting). What is built and live is in [`portal/submission-scope.md`](portal/submission-scope.md) and on the live `/docs` page. Hosting is now Render (backend) + Vercel (web app).

> Status: **v1.0** (2026-10-21). Scope is the preliminary prototype (tiers A and B in `docs/portal/submission-scope.md`). Rules: `.specify/memory/constitution.md`.

## 1. System overview

```mermaid
flowchart LR
    subgraph Phone["📱 Patient phone"]
        PWA["React + Vite PWA<br/>(Vercel)"]
    end
    subgraph HF["Hugging Face Spaces (free CPU) · always on"]
        API["FastAPI /v1<br/>LangGraph meal-check graph · verdict engine<br/>Presidio + Bengali NER PII scrub<br/>BGE-M3 + reranker (CPU)<br/>MCP servers (Streamable HTTP)"]
        N8N["n8n<br/>(workflows stored in Supabase)"]
    end
    subgraph Cloud["Free cloud services · always on"]
        SB[("Supabase<br/>Postgres + pgvector<br/>Auth · Storage · Realtime")]
        NEO[("Neo4j AuraDB Free<br/>Food KG + Personal Gut Graph")]
        GEM["Gemini (AI Studio)<br/>vision + explanation"]
        GROQ["Groq Llama<br/>routing · fallback"]
        LF["Langfuse<br/>traces · scores"]
    end
    subgraph PC["Team PC (dual-boot) · nothing live"]
        PIPE["Windows: development, .env,<br/>load data into Supabase / Neo4j"]
        OLL["Ubuntu GPU jobs (finite, started by hand)<br/>Ollama: Qwen · Gemma · Llama · R1-Distill<br/>ROCm PyTorch: embeddings · fine-tune"]
    end
    PWA -- HTTPS + Supabase JWT --> API
    PWA -- auth · realtime --> SB
    API --> SB
    API --> NEO
    API --> GEM
    API --> GROQ
    API --> LF
    N8N --> API
    N8N --> SB
    PIPE --> SB
    PIPE --> NEO
    PIPE -. "files via git" .- OLL
```

**The live app runs entirely on always-on cloud services.** The team has one dual-boot PC. On **Windows** it's used for development, secrets and loading data. On **Ubuntu** it runs finite GPU jobs that are started by hand and finish on their own: contextual headers, Bangla aliases, corpus embeddings, synthetic test sets, evaluation judging and fine-tuning. GPU jobs read their inputs from git and commit their outputs back as versioned files, so Ubuntu needs no secrets.

**The live app never depends on the GPU machine.** Everything a judge or user touches runs on always-on free services. The GPU machine (dual-boot, usually off) does batch work when it's switched on: building the knowledge layer, evaluations, synthetic data and fine-tuning. While it's online, the backend also uses it for an extra Bangla-aware PII pass and as a local fallback model.

## 2. Meal-check request flow (the hero flow)

```mermaid
sequenceDiagram
    participant U as PWA
    participant A as FastAPI (LangGraph)
    participant L as Backend CPU (Presidio, BGE-M3, reranker)
    participant G as Gemini
    participant K as Neo4j + pgvector
    participant E as Verdict engine
    U->>A: POST /v1/meal-checks (photo or text, lang)
    A->>A: Safety Sentinel (red-flag rules) → stop + escalate if triggered
    A->>L: PII scrub (Presidio + Bangladesh rules + Bengali NER, text only)
    A->>G: Perception: photo → dishes, ingredients, method, portion, confidence
    A-->>U: SSE: dishes found
    A->>K: Resolve dishes (trigram + embeddings) → components → Rule Cards → papers
    A->>K: Hybrid RAG (guideline chunks, rerank) + personal REACTS_TO edges
    A->>E: evidence + profile (phenotype, state)
    E-->>A: verdict per dish + overall, scores, evidence IDs, confidence
    A-->>U: SSE: verdict
    A->>G: Explain (evidence packet only, cite IDs, bn/en)
    A->>A: Output guard (schema, citations ⊆ evidence, verdict match, banned words)
    A-->>U: SSE: explanation + alternative
    A->>K: Store meal_check (evidence IDs, model + prompt versions)
```

The whole path runs on always-on services. If a Gemini free-tier quota runs out, Groq takes over.

## 3. Verdict engine (`engine/`, pure Python, no network)

**Inputs**
- Resolved dishes, each with components and levels (`none`, `low`, `medium`, `high`)
- Applicable Rule Cards: (component, phenotype, disease state) → severity 0–3, `hard` flag, citation
- Personal posteriors per component: P(trigger), credible interval, number of exposures
- Profile: diagnosis (CD / UC), phenotype (incl. stricturing), state (remission / flare)
- Confidences from perception and dish resolution

**Algorithm (v0)**
1. Hard rules first. A `hard` Rule Card match (e.g. stricturing + insoluble fibre ≥ medium) → 🔴, and the reason is fixed.
2. Guideline score per component = severity × level weight (low 0.4, medium 0.7, high 1.0) × state multiplier (flare 1.3, remission 1.0).
3. Personal score per component = evidence strength × level weight, where strength = (P(trigger) − 0.5) / 0.5, floored at 0 (P = 0.5 means the diary shows no difference). With fewer than 3 exposures the strength is halved. *(engine-v0.2, 2026-11-14: before this, P itself was used, so "no evidence either way" counted as half-strength evidence.)*
4. Component risk = max(guideline score / 3, personal score). Dish risk = max over its components. Meal = max over dishes.
5. Thresholds: < 0.35 🟢 · 0.35–0.65 🟡 · > 0.65 🔴.
6. Confidence = min(perception confidence, resolution confidence, evidence coverage). Below 0.5 → ⚪ "Not sure" plus a clarifying question.
7. Output: verdict, per-component contributions (for the evidence bar), evidence IDs, and the gentler alternative (lowest-risk `GENTLER_ALTERNATIVE` dish).

All weights and thresholds live in one versioned config file. Every branch has a unit test.

## 4. Repository layout

```
apps/web/            React + Vite PWA (Lovable syncs here)
services/api/        FastAPI app, LangGraph graph, Pydantic-AI agent nodes
services/mcp/        FastMCP servers: foodgraph, guidelines, journal, evals, research
engine/              Verdict engine + Trigger Discovery (pure Python, unit-tested)
pipelines/           Knowledge build: crawl → parse → resolve → enrich → load
evals/               Test sets, promptfoo config, Ragas runs, Streamlit Eval Lab
prompts/runtime/     Versioned runtime prompts (id, version, model, schema)
data/                Raw / bronze files (gitignored), seeds (committed)
specs/               Spec-Kit feature specs (spec, plan, tasks)
docs/                Strategy, data, architecture, portal texts
docker-compose.yml   optional local n8n for development
```

## 5. Interfaces
- REST `/v1` (OpenAPI):
  - `POST /meal-checks` (SSE)
  - `GET /meal-checks/{id}`
  - `POST /meal-checks/{id}/feedback`
  - `POST /checkins` (the nightly diary: foods, reactions, stool, sleep, stress, doses)
  - `GET /insights/triggers`
  - `GET /insights/flare-risk`
  - `GET /insights/patterns` (Flare Pattern Finder, spec 003)
  - `GET /insights/periods` (remission / flare timeline and per-period summaries, spec 003)
  - `POST /stress-periods`
  - `POST /reports/previsit`
  - `GET /foods/search`
  - `GET /health`
- Auth: Supabase JWT verified in FastAPI; row-level security in Postgres as a second line.
- MCP: read-only tools only; Streamable HTTP served by the backend on Hugging Face Spaces with a bearer token.

## 6. Decision log

| # | Decision | Why | Alternatives rejected |
|---|---|---|---|
| AR1 | React + Vite PWA, not Next.js | Lovable generates React + Vite; no server rendering needed | Next.js (adds a server, doesn't match Lovable) |
| AR2 | FastAPI in Docker on Hugging Face Spaces | Free with no card, sleeps only after long idle; keeps the app up when the GPU machine is off | Render (slow cold starts), the GPU machine (single point of failure), Google Cloud Run (needs a card) |
| AR3 | ~~GPU services via Tailscale Funnel behind a Caddy API-key gateway~~ superseded by AR14 | Free, no card, stable `*.ts.net` address; Ollama has no built-in auth | Cloudflare named tunnel (needs a paid domain), quick tunnels (URL changes on restart) |
| AR4 | Deterministic verdict engine as a separate package | Safety, testability, explainability (Constitution III) | LLM-decided verdicts |
| AR5 | LangGraph + Pydantic-AI | Graph control flow + typed agent nodes; one interface to Gemini, Groq and Ollama | CrewAI / AutoGen as the main orchestrator |
| AR6 | LiteLLM router with cross-provider fallback | Free-tier quotas run out; routing keeps the demo alive | Single provider |
| AR7 | Supabase for Postgres, vectors, auth, storage, realtime | One free service instead of five | Separate vector DB, auth provider, object store |
| AR8 | Neo4j AuraDB Free for the knowledge graph | Graph RAG and the Personal Gut Graph need real graph traversal | Recursive SQL over tables |
| AR9 | ~50 dishes and ~25 Rule Cards for the prototype | 10 days left; depth and correctness beat breadth | 150 dishes |
| AR10 | ~~Degraded mode when the GPU machine is offline~~ superseded by AR12 | — | — |
| AR11 | ~~(superseded by AR14)~~ GPU machine is an AMD RX 7700 XT on Ubuntu with ROCm already installed: native Ollama (incl. BGE-M3 embeddings) and a native rerank service on ROCm PyTorch; only the gateway and n8n run in Docker (gateway uses host networking, localhost-only) | Reuses the working native ROCm stack; avoids GPU passthrough into containers | Ollama ROCm container; CPU reranker |
| AR12 | Cloud-first runtime: backend, PII scrub (Presidio + Bangladesh rules), BGE-M3 query embeddings, reranker, foodgraph MCP and n8n run on always-on free services (HF Spaces + Supabase). The GPU machine is for batch jobs and an optional enhanced mode | The GPU machine dual-boots and is usually off; judges test the live link at any time | Keeping the PC on Ubuntu 24/7 |
| AR13 | One embedding implementation everywhere: BGE-M3 via sentence-transformers (GPU for batch corpus embedding, CPU for live queries) | Corpus and query vectors must come from the same model build; Ollama's quantized `bge-m3` would differ | Ollama `bge-m3` for the corpus |
| AR14 | The local GPU is never a server. The live app runs on cloud services; Tailscale Funnel and the Caddy gateway are dropped. PII scrubbing uses Presidio + Bangladesh rules + an open-source Bengali NER model on CPU | The PC dual-boots and is usually on Windows | Using the GPU as an always-on or on-demand server |
| AR15 | Windows for development, secrets and data loading; Ubuntu only for finite GPU jobs (Ollama, ROCm PyTorch). Jobs exchange inputs/outputs as versioned files in git (`data/gpu_jobs/`), so Ubuntu holds no `.env`; only Hugging Face login for pushing the fine-tuned model | One PC; keep secrets in one place; every GPU output is reproducible and reviewable | `.env` on both systems; shared NTFS folder |
| AR16 | **Pattern Finder v0.2** (2026-12-08) runs in the app. Food links come from two detectors and the stronger finding is shown: *one strong dish* (the v0.1 worse-day comparison, now needing 5 exposures and 90%) and *the day's total*: a per-person Bayesian ridge regression of the symptom index (against the person's own 14-day median) on every component's daily dose (level × portion, today and yesterday) together with late nights, high stress, missed doses and stressful periods. "Bothered me" ticks no longer count as worse days. Code: `engine/src/happygut_engine/dose_model.py`, `PATTERNS_V02` in `patterns.py` | On realistic simulated diaries v0.1 found 14% of food triggers (0 of 26 onion/garlic) and counted wrongly blamed foods as evidence; v0.2 finds 39% with fewer false food alerts, and 38% on 200 patients it was not tuned on ([`../evals/RESULTS.md`](../evals/RESULTS.md) §1b–1c). Pure Python, explainable, no training data needed | Only counting days with one HIGH dish (v0.1); one joint model with both shapes (31% vs 40%); dropping days a habit already explains (no gain); a trained ML model (one person has ~100 days) |
| AR17 | Realistic simulator settings and a **hard-mode** evaluation are the yardstick for the Pattern Finder: portions, dose-based triggers, forgotten dishes, wrong blame, food beliefs, skipped calm days, plain food after bad days, daily habits. Off by default, so the original cohort is reproduced exactly | Perfect simulated diaries made v0.1 look better than it is; real users make these mistakes | Testing only on perfect diaries; waiting for real users |
| AR18 | Diary foods record a **portion** (small / normal / large = 0.6 / 1 / 1.5). The photo reader's portion guess is kept; the diary has a one-tap picker; blank counts as normal | The day's total needs amounts, and nobody weighs food | Grams; no portions |
| AR19 | **Model router** (2026-12-10, `services/api/src/happygut_api/router.py`). Each AI job has its own route: a first model, fallbacks when a model *fails* (quota, overload, timeout, unusable output) and a stronger model when an answer is *weak* (perception names no dish we know; the guard rejects an explanation, and the rewrite goes to a different model). Typed meals are routed by script (Bangla or English), photos separately. Models out of quota or overloaded are skipped until they recover (daily quota: until midnight Pacific). A Prompt Guard 2 classifier screens typed text and only logs. Every meal check stores its route, shown as "How this answer was made". Verdicts, red flags and stricture rules never go through a model. First choices come from `evals/ROUTER.md`. **Benchmark (11 Dec):** typed meals stay on Gemini Flash-Lite (exact dishes in 100% of 30 English and 97% of 30 Bangla meals, 0.7 s; the open models 70–97%); explanations moved from Flash-Lite to Groq gpt-oss-20b, which passed the guard on 12 of 12 drafts against Flash-Lite's 1 of 12 (mostly missing citations). Cost: the explanation now takes about 11 s instead of 1 s, but it streams after the verdict, so the verdict time is unchanged. Without a Groq key the route falls back to Google models | Judges look for model selection, not a fallback list; free tiers change by the hour (Flash-Lite and Gemma 4 were overloaded during testing on 10 Dec), so the demo must survive any one model failing; the trace makes each choice checkable | One fallback chain for everything (AR6, kept as `ROUTER=false`); a trained router such as RouteLLM (no labelled preference data for our tasks); letting a model choose the verdict |
| AR20 | **Paper retrieval (R2)** (2026-12-11, `pipelines/src/happygut_pipelines/corpus.py`, `passages.py`). 30 open-access CC BY papers on IBD and diet (7 already cited by Rule Cards) are split into 842 passages (OD-17). Search is **hybrid**: BM25 keywords plus gemini-embedding-001 (768 dimensions) fused by reciprocal rank (k = 60), all local at answer time. The query is built from engine facts (component, diagnosis, disease state, stricture), never from the person's words, so the app's 56 possible queries are embedded once offline and no model is called. For a Caution or Likely-trigger dish the best sentence that names its main concern (not about methods, medicine or animals) joins the evidence packet as `paper:<PMCID>#<n>`; the explanation may cite it (prompt meal-explanation v2) and the guard checks the ID like any other. The quote, citation, link and licence show under "Why?", and the search is a step in "How this answer was made". The verdict never depends on it. The same index serves the guidelines MCP server's `search_passages`. Context headers (prompt g1-context-header) are being written; they are used only once every passage has one | Judges score RAG; exact, licensed, cited sentences fit rule 3 better than generated summaries; engine-made queries keep user text out of the embedding service (rule 7). Measured in `evals/RAG.md`: hybrid finds an answering passage in the top 5 for 82% of the app's queries (keyword 73%, embeddings 75%); keyword search finds nothing for Bangla questions, embeddings 67% | A vector database (pgvector, Qdrant): unneeded for 842 passages; embedding the person's own text (privacy, and Bangla); letting retrieval change a verdict; ESPEN/IOIBD full text (licences don't allow it) |
| AR21 | **Ask HappyGut** (2026-12-12, `services/api/src/happygut_api/assistant.py`, `POST /v1/ask`, page `/ask`). Red flags (rules) stop the question; medicine questions get a fixed reply; personal details are scrubbed; a planner (Gemini Flash-Lite, route `ask_plan`; keyword rules when no model answers) picks one read-only tool with its date, dish or English search phrase; the tool (no model) reads her diary day and "why was it worse", her patterns, a dish's verdict from the engine, paper quotes, a 14-day overview or the food test; a writer (gpt-oss-20b, route `ask_answer`) words the answer from those facts only; a check (no model) rejects banned words, the wrong language, sources not given, any number not in the facts, claims about what research didn't find, and naming a disease a quote doesn't mention; a rejected answer goes to a stronger model once, then to a fixed template. The patient always comes from the session. The flare state is the diary's (effective) state. Also: the AI transparency page `/about/ai` (numbers generated from the evaluation files by `ai_card.py`) | Judges score tool use and grounded generation; open questions are the riskiest place for an AI in health, so every fact comes from tested functions and the model only words them. `evals/ASSISTANT.md`: right tool for 24 of 24 questions in Bangla and English, 20 answers shown as written, 4 of 4 safety questions handled with no model call | A chatbot answering from model memory; a model calling tools in a loop (harder to bound and test); letting the model choose the verdict |

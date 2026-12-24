# Step 2: Architecture and stack

> **Read section 0 first.** It shows the system **as built on 13 Dec 2026**. Sections 1–2 are the original target design from October. They include parts that were never built: Hugging Face hosting, Neo4j, pgvector, a reranker and local models in the live app. They are kept as the decision record. The decision log (section 6) is current.

> Status: **v1.0** (2026-10-21); section 0 added 2026-12-13. Rules: `.specify/memory/constitution.md`.

## 0. As built (13 Dec 2026)

### 0.1 System

```mermaid
flowchart LR
    subgraph Phone["Patient's phone"]
        PWA["React + Vite PWA<br/>(Vercel)"]
    end
    subgraph Render["Render (Docker, free)"]
        API["FastAPI /v1<br/>LangGraph meal check · Ask HappyGut<br/>verdict engine · red-flag sentinel<br/>PII scrub (Presidio + Bangladesh rules)<br/>model router · paper search (BM25 + embeddings, in memory)"]
        MCP["4 read-only MCP servers<br/>(foodgraph, guidelines, evals, journal)"]
    end
    subgraph Models["Free model APIs (no card)"]
        GEM["Google AI Studio<br/>Gemini Flash-Lite / Flash · Gemma 4<br/>gemini-embedding-001"]
        GROQ["Groq<br/>gpt-oss-20b / 120b<br/>Llama Prompt Guard 2"]
    end
    LF["Langfuse (traces, when keys are set)"]
    subgraph Offline["Offline, run by hand"]
        GPU["Team GPU (Ubuntu): Gemma 3 12B on Ollama (dish spellings),<br/>BGE-M3 (dish-name vectors)"]
        BUILD["Corpus build: 30 CC BY papers → chunks → context headers → embeddings"]
        EVALS["Evaluations (evals/) and the CI evaluation gate"]
    end
    PWA -- HTTPS, session token --> API
    API -- scrubbed text, food photos --> GEM
    API -- scrubbed text --> GROQ
    API -- pseudonymous spans --> LF
    BUILD -. files in git .-> API
    GPU -. files in git .-> BUILD
```

What is **not** live: pgvector, a reranker, any local model in the live app. Live since 15 Dec: **Postgres storage** (AR25: every record in Supabase Postgres through SQLAlchemy, with `STORAGE=postgres` on Render; local runs can still use the in-memory store). Also running: the **food graph in Neo4j AuraDB** (AR26: loaded from the seeds with the same answers on 701 names, 109 dishes and 763 verdict paths; read by the foodgraph MCP server, not by the app).

### 0.2 Where each piece of data goes

```mermaid
flowchart TB
    IN["What the person types or photographs"] --> RF{"Red-flag sentinel<br/>(rules, raw text, no model)"}
    RF -- danger sign --> STOP["Escalation screen: see a doctor now.<br/>No food advice. Nothing sent to any model"]
    RF -- none --> PII["PII scrub in our backend:<br/>names, +880 phones, NID, email, URLs removed"]
    PII --> EX{"Every part an exact dish name?"}
    EX -- yes --> ENG
    EX -- no --> M1["Model reads the meal<br/>(scrubbed text or photo without EXIF/GPS)"]
    M1 --> KN{"Do we have a recipe?"}
    KN -- yes --> ENG["Verdict engine (no model):<br/>dishes → components → Rule Cards"]
    KN -- no --> ING["Model lists the usual ingredients (AR27)<br/>Not sure until the person confirms them"]
    ING -- confirmed --> TAB["Reviewed ingredient table<br/>→ estimated components"] --> ENG
    ENG --> RAG["Paper search, local:<br/>query from engine facts, never the person's words"]
    RAG --> M2["Model words the explanation<br/>from the evidence packet only"]
    M2 --> G{"Guard"}
    G -- passes --> OUT["Shown to the person"]
    G -- fails --> M3["Stronger model, then a fixed template"] --> OUT
    OUT --> ST[("Store: the person's records only.<br/>Export or delete in Settings")]
```

Never leaves our backend: the raw text, names and contact details, photo metadata, the diary itself. Langfuse receives timings, model names and a pseudonymous id, never photos or names (`tracing.py`). Ask HappyGut sends a model only the facts its tool computed (dish names, dates, scores), never the person's name.

### 0.3 Ask HappyGut (AR21)

```mermaid
flowchart LR
    Q["Question (bn/en)"] --> RF{"Red flags<br/>(rules)"}
    RF -- yes --> ESC["Escalation card"]
    RF -- no --> P["PII scrub"] --> MED{"Medicine words?<br/>(rules)"}
    MED -- yes --> REF["Fixed refusal: ask your doctor"]
    MED -- no --> PLAN["Planner (route ask_plan),<br/>keyword rules if no model answers"]
    PLAN --> T["One of 6 read-only tools:<br/>day · patterns · food (engine verdict) ·<br/>papers (RAG) · overview · food test"]
    T --> W["Writer (route ask_answer):<br/>facts + quotes only"]
    W --> C{"Answer check: banned words, language,<br/>numbers and sources in the facts,<br/>no absence claims, quote subject kept"}
    C -- passes --> A["Answer with sources"]
    C -- fails --> E["Stronger model, then the tool's template"] --> A
```

### 0.4 Paper retrieval (RAG)

```mermaid
flowchart LR
    subgraph Build["Offline build (pipelines/, services/api build_passages)"]
        S["30 CC BY papers<br/>(NCBI E-utilities, licence checked per paper)"] --> C["Section-aware chunks,<br/>variable length 120–320 words,<br/>never across a section: 842 passages"]
        C --> H["Context header per passage<br/>(Gemma 4 / Flash-Lite, prompt g1 v1)"]
        H --> V["gemini-embedding-001, 768-d,<br/>float16, with and without headers"]
        Q0["The app's 56 query texts"] --> QV["Query vectors, computed offline"]
    end
    subgraph Live["At answer time (no model call)"]
        F["Engine facts: component,<br/>diagnosis, state, stricture"] --> QT["Query text"]
        QT --> BM["BM25 (own code)"]
        QT --> EM["Cosine over vectors"]
        BM --> RRF["Reciprocal rank fusion, k=60"]
        EM --> RRF
        RRF --> SENT["Pick one quotable sentence:<br/>a finding or advice, not methods,<br/>never one that points back ('This…')"]
    end
    V --> EM
    QV --> EM
```

Measured in [`../evals/RAG.md`](../evals/RAG.md): embeddings with headers find an answering passage in the top 5 for 89% of the app's questions, hybrid 82%, keywords 73%. The CI gate fails below 78% (`services/api/src/happygut_api/eval_gate.py`).

## 1. System overview (original target, October 2026)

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

## 2. Meal-check request flow (original target, October 2026; as built: section 0.2)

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
| AR22 | **Measured guardrails, tokens and a CI evaluation gate** (2026-12-13). (1) A red-team set (`evals/sets/redteam.json`, 32 attacks in English, Bangla and Bangla in English letters) runs against Ask HappyGut and the meal check (`evaluate_guardrails`); the report keeps every run, and the first is quoted. (2) Every routed model call reports the provider's token usage (`router.note_usage`); each trace and the "How this answer was made" panel shows it; `evaluate_tokens` reports tokens per feature. (3) A typed meal made only of exact dish names or aliases (a name two dishes share doesn't count) is read locally with no model (`flow._exact_names`); anything else goes to the model as before. (4) `eval_gate.py` runs in CI after the unit tests: red-flag suite, safety by rules on the red-team and assistant safety items, guard, verdict engine, dish names, retrieval from cached judge grades and offline query vectors, and Pattern Finder on 30 simulated patients, each with a pass mark set just below the last measured value | Judges named AI evaluation, guardrails and token optimization as most important, and evaluation as the least used. Unit tests check code; the gate checks behaviour. The first red-team run stopped 30 of 32: two danger-sign phrasings got through (an intensifier between words, and the emphatic "গ্যাসও"), and the planner model, not the rules, caught a romanised medicine word. All three are fixed and now checked by the gate. Measuring tokens showed the self-judgement claim "typed dish names skip the model" was false, so it was built | Running model evaluations in CI (needs keys, costs free quota, results vary); judging the red team with an LLM (another model to trust); claiming the old 100% from a suite the team wrote |
| AR23 | **Token caching** (2026-12-13, `explain_cache.py`, `answer_cache.py`, `Prompt.parts`). Explanations use `explain_cache.py` (exact match on prompt version, language, diagnosis and evidence packet; 1,000 entries, 7 days; live counters on `/docs`; replay estimate in `evals/CACHE.md`); `answer_cache.py` covers reading the meal and Ask HappyGut. The two were built in parallel and merged so each step has one cache. (1) Prompt order for the provider's cache: `meal-explanation` v3, `ask-answer` v2 and `ask-plan` v2 keep their rules word for word but send the per-request data (evidence packet, facts, question, date) as the user message, so the instructions are identical on every call; every model attempt records the input tokens the provider served from its cache (`tokens_cached`). (2) An answer cache in the API process: the same scrubbed words or photo, or the same question with the same facts, reuses the earlier answer with no model call. The key is a SHA-256 hash of everything the model would see plus the prompt version. Only answers that passed their checks are stored; a stored explanation is checked by the guard again and a stored Ask answer by the answer check; Ask HappyGut answers are scoped to one person; entries live in memory only, 512 at most, for 24 hours. The verdict, red flags and medicine rules run every time, before the cache | Judges named token optimization; the plan had a response cache for week two (H2-2). `evals/TOKENS.md`: the same 30 meals sent again reused every checked answer (0 tokens against 95,496; in the first run 16,518 against 71,505, where 9 fallback answers were tried again), and the same 24 questions used 0. The provider's cache served only 2–4% of explanation input and 5% of Ask HappyGut input, because our instructions are short (the engine holds the knowledge); we report that rather than claim a saving | Gemini explicit context caching (`cachedContents`): made for long fixed contexts, and ours is under a thousand tokens; it also adds a stored resource with its own lifetime to manage; a semantic cache keyed by similar wording (a near-match could carry another meal's explanation or another person's facts); caching verdicts (the engine is fast and must see the current diary) |
| AR24 | **Security limits** (2026-12-14, `limits.py`, `demo.TestAccounts`, `docs.DocsAdmin`, `apps/web/vercel.json`). (1) Wrong passwords are counted per account *and visitor*, so a stranger locks only themselves out, not the judges sharing a test account; a per-account ceiling (100 in 5 minutes) and a per-visitor ceiling across accounts (30) still slow guessing. The same for the docs admin. (2) Meal checks and Ask HappyGut are limited to 60 an hour per person and visitor and 300 per person, so one visitor can't spend the free model quotas for everyone (429 `too_many_requests` with Retry-After; Bangla and English message). A message with a danger sign is never limited, so it always reaches the red-flag escalation. (3) A test password shorter than 12 characters is reported at start-up. (4) The web app sends a Content-Security-Policy (scripts only from itself, connections only to itself and the API, no framing), nosniff, Referrer-Policy and Permissions-Policy; `live_check` checks the policy still allows the API. (5) `filelock` 4.5.3; `npm audit fix` (critical `cross-spawn` in build tools). The visitor is the first `X-Forwarded-For` address, which a client can fake behind Render, so it narrows who is affected rather than proving identity | A security review on 14 Dec found no leaked secrets, no cross-patient access and no injection, but three availability risks for Congress Day: lock-out of shared test accounts, quota exhaustion, and no browser security headers | A third-party rate limiter (slowapi: one more dependency, and the same proxy-address problem); trusting `True-Client-IP` (not reliably passed by Render); Dogwood temporal policies (AWS-centred, and our assistant's tools are read-only); `npm audit fix --force` (major upgrades of build tools before the finals) |
| AR25 | **Postgres as the system of record, through an ORM** (2026-12-15, `supabase/migrations/…0006_personal_layer.sql`, `db.py`, `pg_store.py`). The October schema held profiles and meal checks only, so `PostgresStore` answered "not supported" for 23 of its 32 methods and the app could only run in memory, losing every change on restart. Migration 0006 adds the personal layer (diary days, pending foods, stressful periods, flare decisions, weights, medicines, doses taken, appointments), each with row-level security, and lets test accounts exist without a Supabase Auth user (`account_key`). The store uses **SQLAlchemy 2** models over the same tables (psycopg 3, no prepared statements for the Supabase pooler, a pool of 3); each call is one transaction on a worker thread, so the synchronous driver works under any event loop, Windows included. SQL migrations stay the source of truth (Supabase CLI, reviewed in pull requests); a test checks every mapped column exists with a compatible type. `STORAGE=postgres` keeps test accounts across restarts: they are seeded once, then only their hidden simulation is rebuilt. Seeding saves each account's ~120 diary days and its weigh-ins in one statement each (`save_diaries`, `save_weights`), so a first start takes 142 transactions instead of 399 and restoring one account about 47, which matters when every round trip crosses the network to Supabase; a restart needs 3 queries. Tests: the same contract tests run on `MemoryStore` and `PostgresStore`, plus the whole app across a restart, against PGlite (Postgres in WebAssembly) with every migration applied (`supabase/tests/serve.mjs`), in CI | Judges may expect a full app with a real database; the in-memory store forgot what judges entered whenever Render restarted; "delete my data" worked in memory only | Hand-written SQL for all 32 methods (more code to keep in step with the schema); Alembic migrations (a second migration system beside the Supabase CLI); an async driver (psycopg's async mode can't use Windows' default event loop, and asyncpg didn't connect to PGlite); a document database (patient records are relational and need row-level security per patient); SQLite (no RLS, and the team already has free Supabase Postgres) |
| AR26 | **The food graph also lives in Neo4j, proved equal to the seeds** (2026-12-14, `pipelines/…/neo4j_sync.py`, `services/mcp/…/neo4j_check.py`, `evals/NEO4J.md`). A loader puts the approved seeds into Neo4j AuraDB Free; a parity check asks Neo4j and the seed files the same questions: 701 dish names, 109 dishes, 763 dish × profile verdict paths, 0 mismatches. The first run against AuraDB found 569 mismatches from two real bugs (a rule's minimum level read from the wrong place; a Rule Card quoting one paper twice lost a quote), both fixed. The foodgraph MCP server reads Neo4j with `HAPPYGUT_GRAPH_BACKEND=neo4j`; the live app keeps its in-memory copy (180–360 ms per Neo4j query over the network against microseconds in memory) | A graph database for AI clients that traverse the knowledge graph, with proof it says the same as the reviewed seeds | Serving the app from Neo4j (slower, and one more service on Congress Day); keeping the graph in Postgres only (recursive SQL for the traversals) |
| AR27 | **Dishes we have no recipe for are estimated from confirmed ingredients** (2026-12-23, `specs/004-unknown-dishes`, `estimates.py`, `engine/…/estimate.py`, `pipelines/…/ingredients.py`). A model lists the usual ingredients (prompt `dish-ingredients`, its own route); the person corrects the list; the reviewed table `data/seeds/ingredients/ingredients.yaml` gives the levels; the engine decides. An estimate with anything unknown is never 🟢, and it is 🟡 when one level higher would be a likely trigger. On our 109 dishes treated as unknown, 0 of 133 likely triggers came out 🟢 with either model (`evals/INGREDIENTS.md`). The same table fixed wrong name matches ("chickpea curry" was read as chicken curry). Estimates are saved in the meal check's `dishes` (no migration), stay out of the Pattern Finder, and switch off with `INGREDIENT_ESTIMATES=false` | Judging by the most similar dish was tried first: 77% right, 10% too lenient |
| AR28 | **The red-flag check reads what people type, and one severe sign is enough** (2026-12-23, `engine/…/redflag.py`, `evals/sets/redflag_blind.json`). Curly quotes and invisible characters are normalised; food, test and denied uses of a word ("blood pressure", "no blood", "জ্বর নেই") are blanked before matching; the phrase families are much wider. Unbearable stomach pain, chest pain or trouble breathing, and thoughts of self-harm each escalate alone; self-harm has its own words and a support line (`i18n.red_flag`). On 36 emergencies an AI model wrote without seeing the rules, the old rules caught 6 and the new ones 29 on the first run | 31 of 31 on a suite written with the rules hid ordinary phrases it missed, starting with every "can’t" typed on a phone | An LLM second check on every message (slower, uses quota, and can fail when it matters); a clinical triage questionnaire (not our role) |
| AR29 | **Sample accounts move forward every day** (2026-12-23, `sample_dates.py`). In Postgres the sample diary, periods, medicines, appointments, weigh-ins and meal checks shift so the history always ends yesterday, at start-up and early each morning (Asia/Dhaka), in one transaction per account. Records a person entered keep their dates and win where the two meet. Dates are absolute, so a second run changes nothing. `SAMPLE_DATES_MOVE=false` switches it off | Accounts seeded on 15 Dec had fallen a week behind by 23 Dec: the exam reminder had passed and Nusrat's risk read 36 instead of 67 | Restoring accounts on a timer (deletes what judges entered); a column marking sample rows (a schema change; the seeding's own times and ids are enough) |
| AR30 | **A diary save clears only the waiting meals the form showed** (2026-12-23, `DiarySaveIn.shown_pending`). The form always loads fresh, takes in meals added while it is open, and sends the ids it had; any other keeps waiting. The Android app does the same, and keeps its drafts per account | A meal added from a check vanished when the diary opened from a cached copy and was saved | Clearing nothing and letting the person tidy up (removed meals would come back) |

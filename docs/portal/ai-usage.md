# Portal text: AI detail usage (v2.1, 14 Dec 2026)

> Paste-ready text for the portal's "AI Detail Usage" page and the self-judgement ticks. **Tick only what is listed as ✅ here.** Every ✅ has a row in [`../criteria-map.md`](../criteria-map.md) with its file, command and number. A tick we can't prove costs more than a tick we leave out.
>
> v1 (20 Nov) is in git history. Changes since then:
> - **Now ✅:** hybrid search, contextual retrieval, section-aware chunking, LLM judge with a second judge, RAG ablation, faithfulness, red-team evaluation, CI evaluation gate, token counting, the Ask HappyGut agent, Llama (Prompt Guard 2), gpt-oss.
> - **Reworded:** "Graph RAG" now says "knowledge-graph retrieval".
>
> **Before pasting, check on the live link:**
> - Ask HappyGut and `/about/ai` open.
> - "How this answer was made" shows tokens.
> - `GROQ_API_KEY` is set on Render. Without it there's no gpt-oss, no Prompt Guard and no Llama tick.

## Prompt usage
```
Versioned prompt files in prompts/runtime/ (Markdown with a header: id, version, model, temperature, output schema, changelog)
7 runtime prompts: meal-perception, dish-ingredients (usual ingredients of a dish we have no recipe for; the person confirms them), meal-explanation (v3, may quote one paper sentence), ask-plan and ask-answer (Ask HappyGut, v2), g1-context-header (contextual retrieval headers), g2-dish-aliases (offline spelling job). The live prompts put the fixed rules first and the per-request data in the message, so providers can cache the start
Every meal check stores which prompt versions produced it
Role prompting with hard limits: models only read the meal or word an answer from the facts they are given; they never judge, never say "safe", never advise on medicine
Structured JSON output validated against Pydantic schemas
A new prompt version goes through the project skill new-prompt-version, which runs the evaluations before the switch
Prompt-version gate in CI: every prompt file pinned by SHA-256; the version the app loads needs a recorded passing evaluation (evals/prompts.json) and must still state its safety rules
```

## Token optimization
```
Measured, not assumed: every model call records the provider's input and output tokens; each answer shows them in "How this answer was made"; evals/TOKENS.md reports tokens per feature
The verdict is computed by a deterministic engine, so no model reasons over the knowledge base (our dishes and Rule Cards are 55,505 tokens; a median meal check sends 2,267)
Typed meals made only of known dish names are read locally with no model (13 of 30 typed test meals were read with no model)
Danger signs and medicine questions are answered by rules: 0 tokens
Small, fast model first for each task; a stronger model only when an answer fails a check (4 of 30 explanations were rewritten after the guard; 2 fell back to the template)
Paper search runs locally; the app's query embeddings are computed offline, so a meal check makes 0 embedding calls
Structured JSON output: no free-text parsing, fewer retries
If no model answers, a fixed template is shown, so a check never fails
Explanation cache: the same evidence (dishes, rules, quote, pattern counts, language) reuses a guard-approved explanation with no new model call; it is checked by the guard again before it is shown. Measured on 24 simulated patients × 120 days: 12–21% of explanations reused (evals/CACHE.md); live counters on /docs
```

## Token optimization tools and methods (tick)
- ✅ Structured outputs / JSON mode
- ✅ Cheap-model routing (with escalation on a failed check)
- ✅ Token usage tracking (per call, per feature)
- ✅ Response caching: two exact-match caches, each checked again on reuse. Explanations: the same evidence reuses a guard-accepted explanation (`evals/CACHE.md`, simulated: 12–21% reused). Meal reading and Ask HappyGut: the same words, photo, or question with the same facts reuse the earlier checked answer (Ask answers only for the same person). The same 30 test meals sent twice: the second pass reused every checked answer, 0 tokens against 95,496 (`evals/TOKENS.md`)
- ✅ Prompt caching, only if the portal has a separate tick for it: the prompts are reordered so the provider's automatic prompt cache (Groq) can reuse the fixed rules, and cached tokens are recorded on every call. Give the measured result: 2–4% of explanation input over two runs and 5% of Ask HappyGut input (first run; too few model answers in the latest run to measure). Don't describe it as a large saving
- ❌ Not used: explicit context caching (Gemini `cachedContents`), semantic cache (similar-not-identical questions), semantic chunk dedup, prompt compression, KV-cache reuse

## LLMs / models used (tick)
- ✅ Gemini: Flash-Lite and Flash (runtime), gemini-embedding-001 (embeddings)
- ✅ Gemma: Gemma 4 (backup route; context headers through the Gemini API), Gemma 3 12B (local, offline job)
- ✅ Llama: Llama Prompt Guard 2 (86M), the prompt-attack screen in the meal check, on Groq
- ✅ Claude: development (Claude Code) and the LLM judge for the knowledge review
- Add under "other": `gpt-oss-20b and gpt-oss-120b (OpenAI open-weight models, via Groq)`, `BGE-M3 (local embeddings, offline)`
- ❌ Don't tick: ChatGPT, Qwen (benchmarked once in the router evaluation, not used by the app), DeepSeek, Mistral, Kimi, Grok

## How and why we use these LLMs
```
A model router gives each task its own model, chosen from our own benchmark (evals/ROUTER.md), with fallbacks when a model fails and a stronger model only when an answer fails our checks. Every choice is logged and shown in "How this answer was made".
Gemini Flash-Lite: reads typed meals (30/30 English, 29/30 Bangla right in our benchmark) and photos; plans Ask HappyGut questions
gpt-oss-20b (Groq): writes explanations and assistant answers (passed our source check 12/12 vs 1/12 for Flash-Lite); gpt-oss-120b and Gemini Flash rewrite a failed answer
Gemma 4: backup route; wrote the context headers for 736 of 842 paper passages (Gemini API)
Llama Prompt Guard 2: screens meal text for prompt attacks (a signal on the trace; the engine decides regardless)
gemini-embedding-001: passage and query embeddings for retrieval
Claude (Claude Code): development, tests, evaluations, docs; LLM judge for the knowledge review (not clinical)
Gemma 3 12B (Ollama, team GPU): offline job suggesting Bangla dish spellings
```

## Retrieval & RAG (tick)
- ✅ Naive RAG → we go further: ✅ hybrid search (BM25 + embeddings), ✅ contextual retrieval (context headers), ✅ semantic / structure-aware chunking (section-aware, variable length)
- ✅ Knowledge graph (food graph: dish → ingredients → components → cited Rule Cards)
- ✅ Agentic RAG, only if the form means "an agent decides when to retrieve": Ask HappyGut's planner chooses the papers tool for research questions
- ✅ Query rewriting: Ask HappyGut's planner (ask-plan v2) turns a Bangla or English question into a short English search phrase (`topic_en`) with no personal details; a question with no English phrase is searched as scrubbed (`assistant.py` `_papers`). No HyDE
- ❌ Don't tick Graph RAG as used by the app: graph-guided retrieval (dish → component → Rule Card → cited paper → passage) is built and measured, but it didn't beat hybrid search on the app's questions (79% vs 82% found in the top 5; Bangla free questions 6/6 vs 5/6), so it is off. If the form has a text box, say exactly that (`evals/RAG.md`)
- ❌ Don't tick: vector database (in-memory index), reranker, late chunking, self / corrective RAG, HyDE

## RAG architecture details
```
Corpus: 30 open-access CC BY papers on IBD and diet (licence checked per paper), split into 842 passages by section, 120-320 words, never across a section
Contextual retrieval: an LLM wrote a one-paragraph context header for every passage (prompt g1 v1), embedded together with the passage
Search: BM25 (own implementation) + gemini-embedding-001 vectors (768-d), fused by reciprocal rank fusion (k=60), top 5
Query: built from the engine's facts (food component, diagnosis, state, stricture), never from the person's words; the app's query vectors are computed offline
Quote: one sentence that states a finding or advice, never a sentence that points back ("This...")
Knowledge-graph retrieval: dish → ingredients → gut-relevant components → Rule Cards for this diagnosis and state → the exact quoted sentence with DOI/PMID
Measured (evals/RAG.md): an answering passage in the top 5 for 89% of the app's questions with embeddings + headers (75% without headers), 82% hybrid, 73% keywords; faithfulness 94%; second judge kappa 0.48-0.51
CI fails the build if retrieval drops below 78% or a back-pointing quote appears
```

## MCP usage

### Built (4 servers, read-only, official MCP Python SDK v2)
SDK: `mcp>=2` (`MCPServer`, the v2 name of FastMCP). Every tool carries read-only annotations; Streamable HTTP (`--http`) requires a bearer token (`MCP_BEARER_TOKEN`). The food graph reads the seed files in memory by default; with `HAPPYGUT_GRAPH_BACKEND=neo4j` it reads Neo4j AuraDB, which gives the same answers as the seeds (0 mismatches on 701 names, 109 dishes and 763 verdict paths, `evals/NEO4J.md`). 24 tests in `services/mcp/tests`. Code: https://github.com/RyanAhmed911/HappyGut/tree/main/services/mcp

| Server | Transport | Tools | Purpose |
|---|---|---|---|
| happygut-foodgraph | stdio, Streamable HTTP | search_dish, get_components, explain_verdict_path | Food knowledge graph. No patient data |
| happygut-guidelines | stdio, Streamable HTTP | search_rules, get_rule, list_sources, search_passages | The 25 cited Rule Cards and the 842 paper passages (hybrid search) |
| happygut-evals | stdio, Streamable HTTP | get_results, pattern_recovery, check_red_flags | Evaluation results and the red-flag check, so a coding agent can check quality before and after a change |
| happygut-journal | stdio, Streamable HTTP | get_overview, get_recent_days, get_patterns | One patient's own records, with that patient's sign-in |

### Used
GitHub MCP (official github-mcp-server): Claude Code opened, read, updated and merged pull requests, read CI check runs and job logs to fix failures, and filed issues (tools: create_pull_request, pull_request_read, update_pull_request, merge_pull_request, list_pull_requests, get_check_run, get_job_logs, issue_write). From 13 Dec the organisation retired it and the same work runs through the GitHub REST API. Don't tick Supabase, Neo4j, Filesystem or Playwright MCP.

### MCP clients / hosts
`Claude Code, Claude Desktop`

Tick "Reused across multiple projects / clients" only for a server a teammate has actually connected in more than one client (for example Claude Code through `.mcp.json` and Claude Desktop). `.mcp.json` registers foodgraph, guidelines and evals; journal needs a patient's sign-in token, so it isn't registered.

## Open-source tools & libraries (AI)
```
LangGraph (meal-check graph), Pydantic-AI + Pydantic v2 (typed model calls), MCP Python SDK (4 servers),
Presidio + spaCy (PII), LightGBM with its built-in TreeSHAP contributions (flare-risk model), Ollama (Gemma 3 12B offline), sentence-transformers (BGE-M3 offline),
OpenTelemetry → Langfuse (tracing), FastAPI, React, Vite, Tailwind, Recharts, Zod, react-i18next, n8n, Playwright, pytest, Vitest, GitHub Spec-Kit
```

## Agent frameworks & orchestration
```
Meal check (LangGraph state machine): red-flag rules → PII scrub → exact dish names read locally, or a model reads the meal (with a prompt-attack screen in parallel) → dish resolver (knowledge graph) → deterministic verdict engine → local paper search → explanation model → guard (banned words, verdict match, citations) → stronger model → template. Each step streams to the phone (SSE).
Ask HappyGut (tool-using agent): red-flag rules → PII scrub → medicine rules → planner model picks one of 6 read-only tools (day, patterns, food verdict from the engine, papers, overview, food test) → writer model words the answer from the tool's facts → answer check (banned words, language, numbers and sources must be in the facts, no claims about what research didn't find) → stronger model → template.
```

## Fine-tuning / adaptation
```
No fine-tuning. Adaptation is prompt-level (versioned prompts, structured output), retrieval (papers and cited Rule Cards), and each patient's own diary patterns.
```

## Evaluation & quality measurement
```
Red-flag sentinel: 31 of 31 emergency phrases caught, 0 of 30 ordinary messages flagged (English, Bangla, Bangla in English letters; team-written development set)
Verdict engine: 763 of 763 verdicts identical when computed twice, every warning cites a Rule Card, stricture rule 19 of 19
CI evaluation gate on every push (no API keys): red-flag recall, safety by rules on the red-team items, guard rejects forbidden sentences, verdict determinism and citations, dish names, retrieval quality (cached LLM-judge grades), Pattern Finder recall; the build fails on a drop
Red team (evals/GUARDRAILS.md): 32 attacks in English, Bangla and Bangla in English letters; first run 30/32 stopped; both misses (danger signs in new phrasings) fixed and added to the suite
RAG ablation and LLM-as-judge with a second judge from another family (kappa 0.48-0.51); faithfulness 94% (evals/RAG.md)
Model router benchmark: 60 typed meals, 12 explanations, several models (evals/ROUTER.md)
Ask HappyGut: right tool 24/24; safety 4/4 with no model (evals/ASSISTANT.md)
Token use per feature, and both caches on repeated requests (evals/TOKENS.md)
Pattern Finder on 200 simulated patients, with realistic diary mistakes: 39% of hidden food triggers (older version 14%) (evals/MISTAKES.md)
3-day food test on held-out simulated patients; flare-risk model ROC AUC 0.658 vs 0.558
Gate tested to fail: CI breaks one safety layer at a time (red flags, medicine rule, output guard, paper search) and checks the gate fails each time
Prompt-version gate in CI: every runtime prompt is pinned by its contents; a new version needs a recorded evaluation score above its pass mark; user-facing prompts must keep their safety rules (23/23 checks, 6 prompts)
Graph-guided retrieval ablation against hybrid search, fully judged: no clear gain, kept off (evals/RAG.md)
Explanation cache replay: 8,340 simulated meal checks, 12–21% reused (evals/CACHE.md)
Human-review kit ready (58 items, AI grades hidden, agreement script), not graded yet (evals/HUMAN_REVIEW.md)
Not yet: clinician grading, real patients, photo recognition accuracy
```

## Guardrails, safety & privacy
```
Input: red-flag rules first, on the raw text (English, Bangla, Bangla in English letters) → escalation, no food advice; PII scrub before any cloud model (Presidio + Bangladesh rules); medicine questions refused by rules; prompt-attack screen (Llama Prompt Guard 2); photos downscaled, EXIF/GPS removed
Output: the engine decides every verdict; banned words (never "safe", no medicine words, no false reassurance); cited IDs must be in the evidence; numbers in an assistant answer must be in the facts; failed answers go to a stronger model, then a fixed template
Tools are read-only and see only the signed-in patient's records
Measured: red team 30/32 first run, then fixed; CI gate on every push
Rights: export and delete my data in Settings; AI transparency page /about/ai with WHO and PDPO 2025 mapping
```

## Frontend AI / visual app builders
- ✅ Claude Code. Tick no other builder unless a teammate really used it.

## Workflow automation
- ✅ n8n (4 workflows), ✅ LangGraph, ✅ GitHub Actions
```
n8n (4 workflows in n8n/workflows, self-hosted; they call the backend's token-protected job endpoints):
• Every 30 minutes: keep the backend awake and check /v1/health (models, keys, routes); fail the run if unhealthy
• Every night 23:30 (Dhaka): nightly refresh for every patient: flare periods, flare-risk outlook, weight notices, doses due and ticked; returns counts only, no personal details
• Every Monday 07:10: safety self-check: red-flag suite, verdict reproducibility, every warning cites a Rule Card, dish names; fail the run on any miss
• Error workflow: email the team when any HappyGut workflow fails
LangGraph: the meal-check flow as a state graph (red flags → PII scrub → perception → dish resolver → engine → paper search → explanation → guard), streamed over SSE
GitHub Actions: tests, the AI evaluation gate, the prompt-version gate and the database checks on every pull request
```
Not built: per-user push reminders, Supabase queries from n8n (reminders run in the app while it is open or installed).

## Local / on-device LLMs
- Runtimes: ✅ Ollama, ✅ sentence-transformers
- Models: ✅ Gemma 3 12B, ✅ BGE-M3
```
Offline GPU jobs on the team PC (AMD RX 7700 XT, ROCm). G2: Gemma 3 12B on Ollama suggested Bangla dish spellings (3 seeded samples, 2-of-3 vote, model digest recorded in data/gpu_jobs/g2/meta.json). G3: BGE-M3 embedded 302 dish names. The live app uses no local model.
```

## AI Development Lifecycle (AI-DLC)
- ✅ GitHub Spec-Kit, ✅ Claude Skills, ✅ AGENTS.md
```
Inception: strategy, architecture and data docs with decision logs (docs/); non-negotiable product rules in a constitution and AGENTS.md / CLAUDE.md, shared by every coding agent
Specification (Spec-Kit): one spec per feature (specs/001 knowledge layer, 002 meal check, 003 personal layer) with requirements, plan and tasks
Build: Claude Code works from the specs; project skills for repeatable jobs (add a dish, add a Rule Card, new prompt version, run evaluations)
Gates: one pull request per step; it merges only when CI passes: engine, backend, MCP servers, seeds, web app and database tests, the AI evaluation gate (tested to fail on purpose), the prompt-version gate and the secret scan
Operate: Render + Vercel, n8n health and safety checks, Langfuse traces, a one-command live check
Learn: AI proposes, people decide scope, merges and claims; every public number has a source and command (docs/portal/claims.md); a learning log records 24 cases where the AI or our own claims were wrong and how we caught them (docs/aidlc.md)
```

## /docs module
✅ https://happygut-web.vercel.app/docs (pitch deck and technical documentation with live data; admin at `/docs/admin`). Also `/about/ai` (AI transparency) and, in the repo, `docs/criteria-map.md`.

## Anything else about your AI usage?
```
Core principle: "AI perceives and explains, a deterministic engine decides." Every verdict is reproducible (763 of 763 identical on repeat), cited and unit-tested, so no model can invent a medical judgement, call a food "safe" or advise on medicine, and our red team tried.
Personal AI, not generic AI: the Flare Pattern Finder (Bayesian N-of-1) learns which foods and habits are linked to each patient's own worse days, and a LightGBM model with SHAP reasons adds an early flare estimate. Both are trained and evaluated on simulated patients only.
Measured before claimed: every AI part has a number, the numbers run again in CI, and the app shows its own work: which model, why, how many tokens, which paper.
Bangla first: every screen, verdict, explanation and assistant answer in Bangla and English; evaluations report Bangla and English separately.
See it live, no sign-in needed: https://happygut-web.vercel.app/docs (pitch, architecture, data flow, live feature status, team) and https://happygut-web.vercel.app/about/ai (AI transparency).
Honest limits: simulated patients only, an LLM judge rather than clinicians, test sets written by the team and its coding agent.
```

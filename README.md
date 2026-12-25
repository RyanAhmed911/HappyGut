# HappyGut

**An AI-native companion for people living with Crohn's disease and ulcerative colitis (IBD), built for Bangladesh, in Bangla and English.**

Type or photograph a meal and see in seconds whether it is likely to bother *you*, why, with a cited sentence from research, and what to eat instead. A nightly diary lets HappyGut learn which foods and habits are linked to *your* worse days. It warns you and your doctor early, and it stops all food advice when a danger sign appears.

International AI Builders Congress 2026 · HealthSphere AI · ChronicCare AI · **Live app:** https://happygut-web.vercel.app (three test accounts with simulated patients: [`docs/portal/test-credentials.md`](docs/portal/test-credentials.md))

> **Reviewing the project?** [`docs/criteria-map.md`](docs/criteria-map.md) maps each judging topic (AI-DLC, guardrails, AI evaluation, token optimization, LLM use, vibe coding, RAG, MCP, docs, local AI) to the code, the command that reproduces it, the measured number and its limits. [`docs/judging-gaps.md`](docs/judging-gaps.md) explains what we changed for the AI-led judging and which gap each change closes.

> HappyGut is a self-management support tool, not a medical device. It doesn't diagnose, treat, or replace a clinician. All patients in the app and in the evaluations are **simulated**.

## The core idea: AI perceives and explains, a tested engine decides

```mermaid
flowchart LR
    A["Meal: text or photo<br/>Bangla or English"] --> R{"Red-flag rules"}
    R -- danger sign --> D["See a doctor now<br/>(no food advice, no model)"]
    R -- ok --> P["PII scrub"] --> M["AI reads the meal<br/>(skipped when every part is a known dish name)"]
    M --> E["Verdict engine (no AI):<br/>dish → ingredients → components → cited rules<br/>+ this person's own patterns"]
    E --> S["Paper search (hybrid, local)"]
    S --> X["AI explains, from the evidence only"]
    X --> G{"Guard"}
    G -- ok --> V["🟢 Likely OK · 🟡 Caution · 🔴 Likely trigger · ⚪ Not sure<br/>+ why + citation + alternative"]
    G -- fails --> T["Stronger model, then a fixed template"] --> V
```

Every answer has a "How this answer was made" panel showing which steps used AI, which model, why it was chosen, and how many tokens it took.

## AI in HappyGut, and how well it works

| Part | What it does | Measured (details in [`evals/`](evals/)) |
|---|---|---|
| **Model router** | Each task has its own model, fallbacks when a model fails, and a stronger model only when an answer fails a check | Typed meals: Gemini Flash-Lite named the right dishes in 30/30 English and 29/30 Bangla meals; explanations: gpt-oss-20b passed the source check 12/12 vs Flash-Lite 1/12 ([ROUTER](evals/ROUTER.md)) |
| **Contextual hybrid RAG** | 30 CC BY papers, 842 section-aware passages (120–320 words) with LLM-written context headers; BM25 + embeddings fused by RRF. Graph-guided retrieval (dish → component → Rule Card → cited paper) built and tested too | Answering passage in top 5: embeddings + headers 89%, hybrid 82%, keywords 73%; graph-guided 79%, so it stays off; faithfulness 94% ([RAG](evals/RAG.md)) |
| **Dishes we have no recipe for** | An AI lists the usual ingredients, the person corrects the list, and the engine estimates the dish from a reviewed table of 120 ingredients. Anything unknown means it is never "Likely OK" | Our 109 dishes treated as unknown, 7 profiles, nobody correcting the list: 0 of 133 likely triggers shown as "Likely OK"; 67% same verdict, 28% stricter, 2% milder ([INGREDIENTS](evals/INGREDIENTS.md)) |
| **Ask HappyGut** | A tool-using assistant over the person's own diary and the papers: planner → 6 read-only tools → writer → answer check | Right tool 24/24; medicine and danger-sign questions handled with no model 4/4 ([ASSISTANT](evals/ASSISTANT.md)) |
| **Guardrails** | Red-flag rules first, PII scrub, medicine rules, prompt-attack screen (Llama Prompt Guard 2), output guard, read-only tools | Red-flag suite 70/70 caught, 0/55 false alarms; 29 of 36 emergencies in messages the rules had never seen; red team: 30/32 attacks stopped on the first run, both misses fixed ([GUARDRAILS](evals/GUARDRAILS.md)) |
| **Token use** | Rules before models, local dish matching, offline query embeddings, small models first, an exact-match explanation cache and an answer cache for meal reading and Ask HappyGut (both checked again on reuse), prompts ordered for the provider's cache | Typed meal check ≈ 3,200 tokens; 13 of 30 test meals read with no model; danger signs 0 tokens; the same 30 meals sent again reused every checked answer (0 tokens against 95,496); explanation reuse 12–21% on simulated patients ([CACHE](evals/CACHE.md)); deciding verdicts with a model would need 55,505 tokens of knowledge per request ([TOKENS](evals/TOKENS.md)) |
| **Pattern Finder** | Bayesian N-of-1 over food components, sleep, stress and missed doses | With realistic diary mistakes, finds 39% of hidden food triggers after 120 days (older version 14%), on 200 simulated patients ([MISTAKES](evals/MISTAKES.md)) |
| **Flare-risk model** | LightGBM with SHAP drivers, shown as a second opinion | Held-out simulated patients: ROC AUC 0.658 vs 0.558 for rules on the food data it was trained with (18 Nov); re-tested on today's, it ties with the rules, 0.607 vs 0.594 ([FLARE_MODEL](evals/FLARE_MODEL.md)) |
| **MCP servers** | 4 read-only servers: food graph, guidelines, evaluations, a patient's own journal | 28 tests ([services/mcp](services/mcp)) |
| **Data** | Every record in Supabase Postgres through SQLAlchemy (row-level security on each table); the food knowledge graph also in Neo4j for AI tools | Same behaviour as the in-memory store, records kept across a restart (13 tests on real Postgres); Neo4j gives the same answers as the seeds, 0 mismatches ([NEO4J](evals/NEO4J.md)) |

**CI evaluation gate.** Every push runs the AI checks that need no API key, with pass marks: red-flag recall, safety by rules, the guard, verdict determinism and citations, dish names, retrieval quality, and the Pattern Finder. A drop fails the build ([`eval_gate.py`](services/api/src/happygut_api/eval_gate.py)), and CI proves the gate notices by breaking each safety layer on purpose. A second gate pins every runtime prompt: a new version needs a recorded evaluation score above its pass mark ([`prompt_gate.py`](services/api/src/happygut_api/prompt_gate.py)).

## How we built it

With a coding agent (Claude Code) inside an AI-DLC loop: specs (GitHub Spec-Kit) → one pull request per step → tests and evaluations → people review what merges and what we claim. Our rules for every agent are in [`AGENTS.md`](AGENTS.md). The process, and a log of what the AI got wrong and how we caught it, are in [`docs/aidlc.md`](docs/aidlc.md).

## Repository

| Folder | Contents |
|---|---|
| [`engine/`](engine) | Verdict engine, red-flag sentinel, Pattern Finder, simulator (pure Python, no network) |
| [`services/api/`](services/api) | FastAPI: LangGraph meal check, Ask HappyGut, model router, guard, PII scrub, evaluations |
| [`services/mcp/`](services/mcp) | The 4 MCP servers |
| [`pipelines/`](pipelines) | Knowledge build: seeds, paper corpus, chunks, GPU jobs |
| [`apps/web/`](apps/web) | React + Vite PWA, every string in Bangla and English |
| [`data/seeds/`](data/seeds) | 109 dishes, 25 cited Rule Cards, the paper corpus |
| [`evals/`](evals) | Evaluation reports, test sets and results |
| [`prompts/`](prompts) | Runtime prompts (versioned) and the build prompts we gave the coding agent |
| [`specs/`](specs) | Spec-Kit feature specs |
| [`supabase/`](supabase) | Postgres migrations with row-level security for every table the app uses, tested in CI; the backend's Postgres store (SQLAlchemy) runs on them with `STORAGE=postgres` |
| [`n8n/`](n8n) | Health check, nightly refresh, weekly safety self-check, failure alert |

## Docs

| Doc | Contents |
|---|---|
| [Handoff](docs/HANDOFF.md) | Start here to work on the code: current state, commands, traps, what is left |
| [How it works](docs/how-it-works.md) | The whole system explained from start to finish, with one worked example |
| [Criteria map](docs/criteria-map.md) | Each judging topic → code, command, number, limits |
| [Judging gaps](docs/judging-gaps.md) | What we changed for the AI-led judging, and which gap each change closes |
| [Architecture](docs/02-architecture.md) | As built (system, data flow, assistant, RAG), then the original design and the decision log |
| [Data lifecycle](docs/03-data.md) | Sources, licences, storage, governance |
| [AI-DLC and learning log](docs/aidlc.md) | How we build with AI; what went wrong and what changed |
| [Feature guide](docs/feature-guide.md) | Every feature: what it does and how to use it |
| [Business model](docs/business-model.md) | Bangladesh pricing, costs, adoption, validation plan |
| [Claims](docs/portal/claims.md) | Every number we say in public, with its source and command |
| [Live docs](https://happygut-web.vercel.app/docs) | Pitch, architecture, data flow, live feature status, API, AI layer, evaluations, team |
| [AI transparency page](https://happygut-web.vercel.app/about/ai) | Each AI part, what it sees and how accurate it is, in Bangla and English |
| [Setup](docs/setup.md) | Free accounts, local run, GPU jobs |
| [Roadmap and roles](docs/00-roadmap.md) | Steps, dates and who leads what |
| [Area briefs](docs/portal/area-briefs.md) | One page per area (router, RAG, guardrails, evaluation, Pattern Finder, tokens, AI-DLC) for rehearsals |
| [Congress Day checklist](docs/portal/finals-day-checklist.md) | Freeze, live test (script + by hand), what to do if something fails |

## Run it locally

```bash
cd services/api && uv run --extra pii uvicorn --factory happygut_api.main:app --port 8000   # .env at the repo root (docs/setup.md)
cd apps/web && npm ci && npm run dev
cd services/api && uv run python -m happygut_api.eval_gate                    # the CI evaluation gate, no keys needed
cd services/api && uv run python -m happygut_api.live_check                   # smoke test of the live app (Render + Vercel)
```

## Honest limits

- No real patients yet: every patient and every Pattern Finder number is simulated.
- Knowledge was reviewed by an LLM judge against published sources, not by clinicians. A grading sheet for people is ready ([`evals/HUMAN_REVIEW.md`](evals/HUMAN_REVIEW.md)) but not graded yet.
- Test sets were written by our coding agent, so they find failures; they don't prove there are none.
- Estimates for dishes we have no recipe for lean strict, and were tested on our own (mostly Bangladeshi) dishes only.
- Free model tiers set the limits: when a model is out of quota the router moves on, and the app falls back to fixed templates.

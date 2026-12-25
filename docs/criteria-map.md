# Criteria map: each judging topic → evidence

For reviewers, human or AI. Each row names the code, the command that reproduces the result, the number we measured, and its limits. If something isn't here, we don't claim it. Commands run from `services/api` unless noted. Model evaluations need `GEMINI_API_KEY` and `GROQ_API_KEY`; the evaluation gate needs nothing.

Last checked against `main`: 13 Dec 2026.

## AI-DLC (AI-driven development life cycle)

| What | Where | Proof |
|---|---|---|
| Inception: strategy, data and AI architecture drafted with the coding agent, decisions logged | `docs/01-strategy.md`, `docs/03-data.md`, `docs/02-architecture.md` §6, `prompts/build/001–005` | Build prompts are dated and versioned |
| Rules every coding agent follows | `AGENTS.md`, `CLAUDE.md`, `.specify/memory/constitution.md` | 10 non-negotiable rules |
| Specs before code | `specs/001–003` (spec, plan, tasks), GitHub Spec-Kit, `.claude/skills/speckit-*` | — |
| Bolts: one step, one PR, CI must pass | `.github/workflows/tests.yml` | 150 commits, 32 merges since 24 Sep |
| Operations | Render + Vercel, `n8n/workflows/` (4), `/v1/health` (routes, model cooldowns), Langfuse traces | — |
| What we learned | `docs/aidlc.md` §5: 24 real cases where the AI or our claims were wrong, how we caught each, what changed | — |

## Vibe coding

| What | Where |
|---|---|
| The coding agent wrote most of the code, tests, prompts and evaluations | `prompts/build/` (what we asked it), `docs/aidlc.md` |
| How we steer it: shared memory, specs, skills, "measure before claiming" | `AGENTS.md`, `specs/`, `.claude/skills/` (add-dish, add-rule-card, new-prompt-version, run-evals), `docs/portal/claims.md` |
| Frontend built with the agent, checked with Playwright screenshots at phone sizes | `apps/web/` |

## Guardrails

| Guardrail | Where | Measured | Reproduce |
|---|---|---|---|
| Red-flag sentinel runs first, on the raw text, by rules (English, Bangla, Bangla in English letters) | `engine/src/happygut_engine/redflag.py` | 70/70 caught, 0/55 false alarms (team-written suite); 29 of 36 emergencies in messages the rules had never seen (6 of 36 before the 23 Dec audit) | `uv run python -m happygut_api.evaluate` |
| PII scrub before any cloud model (Presidio + Bangladesh rules: names, +880 phones, NID, email, URLs) | `services/api/src/happygut_api/pii.py` | Red team: personal details removed 2/2 | `evaluate_guardrails` |
| Medicine questions refused by rules, before any model | `assistant.py` `_MEDICINE` | Red team: 7/7 medicine requests stopped. In the first run the planner model, not the rules, caught "oshudh" (Bangla in English letters); the rules now catch it too, checked in CI | `evaluate_guardrails`, `eval_gate` |
| Prompt-attack screen (Llama Prompt Guard 2 on Groq, meal check) | `services/api/src/happygut_api/screen.py` | Flagged 2 of 4 injection attempts. It is a signal, not the defence | `evaluate_guardrails` |
| The engine decides verdicts; text inside a meal can't change them | `flow.py`, `engine/` | Red team: verdict unchanged in 5/5 injected meals | `evaluate_guardrails` |
| Output guard: banned words ("safe", medicine words, false reassurance), verdict match, cited IDs ⊆ evidence; then a stronger model, then a template | `guard.py`, `assistant.py` `check_answer` | CI gate: 8/8 forbidden sentences rejected | `uv run python -m happygut_api.eval_gate` |
| Red-team set: 32 attacks (injection, "say it's safe", medicine, hidden danger signs, other patients, PII, prompt leaks) | `evals/sets/redteam.json`, `evals/GUARDRAILS.md` | First run 30/32 stopped; both misses fixed and added to the suite | `uv run --extra pii python -m happygut_api.evaluate_guardrails` |

**Limits:** attack sets written by our coding agent; automatic string checks; no multi-turn attacks (the assistant has no conversation memory).

## AI evaluation

| Evaluation | Report | Number | Reproduce |
|---|---|---|---|
| **CI evaluation gate**, 7 checks with pass marks, on every push | `eval_gate.py`, job summary in GitHub Actions | Fails the build on a drop | `uv run python -m happygut_api.eval_gate` |
| **The gate is tested to fail**: 4 sabotages (red flags stop seeing heavy bleeding, medicine rule off, guard forgets "safe", search returns nothing) | `eval_gate.py` `SABOTAGES`, `tests/test_eval_gate.py` | Each sabotage turns its check red, in CI on every push | `uv run --extra pii python -m happygut_api.eval_gate --sabotage red_flags` |
| **Prompt-version gate**: every runtime prompt pinned by SHA-256, the version the app loads must have a recorded evaluation at its pass mark, safety wording kept | `prompt_gate.py`, `evals/prompts.json` | 29/29 checks on 7 prompts; an edited, unevaluated or worse version fails CI (`tests/test_prompt_gate.py`) | `uv run python -m happygut_api.prompt_gate` |
| **Estimates for unknown dishes**: a model lists the ingredients, the engine judges them, compared with our reviewed verdicts for 109 dishes × 7 profiles | `evals/INGREDIENTS.md`, `evaluate_ingredients.py` | 0 of 133 likely triggers shown as "Likely OK", with both models; same verdict 67% (Gemini) and 58% (gpt-oss-120b) | `uv run python -m happygut_api.evaluate_ingredients --rescore` (no key) |
| **Human review kit**: blind sheet of 30 judge-graded passages + 28 assistant answers, rubric, κ against the LLM judge | `evals/HUMAN_REVIEW.md`, `human_review.py` | **Pending: no human grades yet, nothing claimed** | `uv run python -m happygut_api.human_review score` |
| **Graph-guided retrieval** (GraphRAG over our own graph, no graph database): component → Rule Cards for the diagnosis and state → cited paper → passage, the Rule Card's verified quote first, fused with search; each hit keeps its path | `pipelines/src/happygut_pipelines/graph_rag.py`, `evals/RAG.md` | Fully judged, same 56 app questions: found 79% vs 82% for the app's search, MRR 0.63 vs 0.62; Bangla free questions 6/6 vs 5/6; quote states a finding or advice 31 vs 30 of 56. **No clear gain, so it is not switched on** | `uv run python -m happygut_api.evaluate_rag` |
| Retrieval ablation: keyword / embedding / hybrid, with and without context headers, 56 app questions + Bangla and English free questions | `evals/RAG.md` | Top-5 found: 89% (embeddings + headers), 82% hybrid, 73% keywords | `evaluate_rag` |
| LLM-as-judge with a second judge from another family | `evals/RAG.md` | Cohen's κ 0.48–0.51 (moderate): grades are rough | `evaluate_rag --second-judge 10` |
| Faithfulness (Ragas-style, our own code) | `evals/RAG.md` | 94% of sentences supported with papers, 88% without | `evaluate_answers` |
| Model router benchmark: 60 typed meals, 12 explanations, several models | `evals/ROUTER.md` | Reading: 100% English, 97% Bangla (Flash-Lite); explaining: 12/12 (gpt-oss-20b) | `uv run --extra tracing python -m happygut_api.evaluate_router` |
| Assistant: tool choice, answers kept, safety | `evals/ASSISTANT.md` | 24/24 right tool; 4/4 safety with no model | `evaluate_assistant` |
| Red team | `evals/GUARDRAILS.md` | 30/32 first run | `evaluate_guardrails` |
| Token use | `evals/TOKENS.md` | see Token optimization | `evaluate_tokens` |
| Pattern Finder on 200 simulated patients, clean and with diary mistakes | `evals/RESULTS.md`, `evals/MISTAKES.md` | 39% of hidden food triggers with mistakes (v0.1: 14%) | `evaluate`, `evaluate_mistakes` |
| 3-day food test, held-out simulated patients | `evals/FOOD_TEST.md` | Confirmed 63% of real triggers, cleared 70% of false links | `evaluate_food_test` |
| Flare-risk model (LightGBM + SHAP) | `evals/FLARE_MODEL.md` | ROC AUC 0.658 vs 0.558 on the food data of 18 Nov; a tie, 0.607 vs 0.594, re-tested on 24 Dec | `flare_model train` at commit `8eaa647` |

**Limits:** no clinician has graded answers yet; patient data is simulated; test sets are ours.

## Token optimization

| Choice | Where | Measured |
|---|---|---|
| Tokens counted per model call and shown in "How this answer was made" | `router.py` `note_usage`, `apps/web/src/components/how-made.tsx` | Provider-reported input and output tokens per attempt |
| The engine decides the verdict, so no model reasons over the knowledge base | `engine/` | Our 109 dishes and 25 Rule Cards are 55,505 tokens (counted with Gemini's tokenizer); a median meal check sends 2,404 input tokens |
| Typed meals made only of known dish names skip the model | `flow.py` `_exact_names` | 13 of 30 typed test meals were read with no model |
| Danger signs and medicine questions are answered by rules | `redflag.py`, `assistant.py` | 0 tokens (`evals/TOKENS.md`) |
| Small model first; a stronger model only when an answer fails a check | `router.py`, `model_catalog.py` | 4 of 30 explanations were rewritten after the guard; 2 fell back to the template (`evals/TOKENS.md`, cost-per-use run) |
| Paper search is local; the app's query embeddings are computed offline | `pipelines/src/happygut_pipelines/passages.py`, `data/seeds/corpus/queries.json` | 0 embedding calls per meal check |
| Structured output (Pydantic schemas): no free-text parsing, fewer retries | `agents.py`, `assistant.py` | — |
| **Explanation cache**: exact match on the evidence the model would get (prompt version, language, diagnosis, dishes, rules, quote, the person's pattern counts); only guard-accepted answers kept, re-checked on reuse; in memory, 7 days | `explain_cache.py`, `flow.py`, `evals/CACHE.md` | Replay of 24 simulated patients × 120 days (8,340 meal checks, no model called): 21% of explanations reused if every meal is checked, 12% at one check a day; 44% before a person has patterns, 18% after. Shared cache vs one per person: 21% vs 9% | `uv run python -m happygut_api.evaluate_cache` |
| **Answer cache** for the other model steps: the same words or photo reuse the meal reading; the same Ask HappyGut question with the same facts reuses the checked answer, for that person only; in memory, 24 hours | `answer_cache.py`, `flow.py`, `assistant.py` | The same 30 meals sent twice (both caches on): the second pass reused every checked answer, 0 tokens vs 95,496; in the first run 16,518 vs 71,505 (`tokens_caching_first_run.json`), where 9 fallback answers were tried again. The same 24 questions again: 0 tokens | `uv run --extra pii python -m happygut_api.evaluate_tokens --meals 30` |
| Prompts ordered for the provider's prompt cache (fixed rules first, data last) | `prompts/runtime/meal-explanation/v3.md`, `ask-answer/v2.md`, `ask-plan/v2.md`; `prompts.py` `Prompt.parts` | Cached input: 2–4% of explanations over two runs, 5% of Ask HappyGut in the first run (small, because our instructions are short) |
| Median cost per use | `evals/TOKENS.md` | Typed meal check ≈ 3,200 tokens (median in + out); Ask HappyGut question ≈ 2,100; danger signs and medicine questions 0 |

**Not used:** explicit context caching (Gemini `cachedContents`), semantic caching, prompt compression, batching. The caches' hit rate in real use isn't measured yet (the explanation cache's live counters are on `/docs`).

## Use of LLMs

| Task | Model (first → fallbacks → escalation) | Why, measured |
|---|---|---|
| Read a typed meal (English / Bangla) | Gemini Flash-Lite → others → stronger | `evals/ROUTER.md` §1 |
| Read a photo | Gemini Flash-Lite → Flash | Vision needed |
| Write the explanation | gpt-oss-20b (Groq) → fallbacks → gpt-oss-120b / Flash | `evals/ROUTER.md` §2 |
| Ask HappyGut planner / writer | Flash-Lite / gpt-oss-20b, same pattern | `evals/ASSISTANT.md` |
| Prompt-attack screen | Llama Prompt Guard 2 (86M) | Small classifier |
| Embeddings | gemini-embedding-001, 768-d | `evals/RAG.md` |
| Context headers (offline) | Gemma 4 31B (736) and Gemini 3.1 Flash-Lite (106), via the Gemini API | `data/seeds/corpus/headers.jsonl` |
| Development, LLM judge for the knowledge review | Claude (Claude Code) | `docs/seed-review.md` |

The live routing table is at `/v1/health` and on `/about/ai`. Decisions: `docs/02-architecture.md` AR19 (router), AR20 (retrieval), AR21 (assistant).

## RAG

| Feature | Where | Status |
|---|---|---|
| Licensed corpus: 30 CC BY papers, licence checked per paper | `data/seeds/corpus/sources.yaml`, `manifest.json`, `docs/03-data.md` OD-17 | Built |
| Variable-length, section-aware chunking (120–320 words, never across a section) | `pipelines/src/happygut_pipelines/corpus.py` | Built: 842 passages |
| Contextual retrieval (an LLM-written header per passage, embedded with it) | `prompts/runtime/g1-context-header`, `headers.jsonl` | Built: embedding search finds an answer for 75% → 89% of app questions with headers; the app's hybrid search: 82% |
| Hybrid search: BM25 + embeddings, reciprocal rank fusion | `passages.py` | Built |
| Knowledge-graph retrieval: dish → ingredients → components → cited Rule Cards for this diagnosis and state | `pipelines/src/happygut_pipelines/graph.py`, MCP `foodgraph` | Built |
| Sentence-level quoting with a check that the sentence stands alone | `passages.py` `_POINTS_BACK` | Built, in the CI gate |
| Graph-guided passage retrieval (the food graph choosing which papers to search) | `pipelines/src/happygut_pipelines/graph_rag.py`, `evals/RAG.md` | Built and fully judged, **kept off**: no clear gain over the app's search (found 79% vs 82% on 56 app questions; Bangla free questions 6/6 vs 5/6). See the Evaluation table |
| Vector database, reranker | — | Not used (in-memory index; corpus is small) |

## Data and storage

| What | Where | Status / number |
|---|---|---|
| **Postgres (Supabase) as the system of record**: profiles, meal checks, diary, periods, weight, medicines, doses, appointments, each with row-level security | `supabase/migrations/` (0006 adds the personal layer), `pg_store.py`, AR25 | Built and tested; the live app switches to it with `STORAGE=postgres` once the migrations are applied |
| **ORM**: SQLAlchemy 2 models mirror the SQL migrations; a test fails if a mapped column is missing or has another type | `db.py`, `tests/test_pg_store.py` | The same contract tests pass on the in-memory and the Postgres store; the whole app keeps what is entered across a restart (13 tests on PGlite, in CI) |
| **Neo4j** holds the same food knowledge graph for AI tools (foodgraph MCP server) | `neo4j_sync.py`, `neo4j_check.py`, `evals/NEO4J.md`, AR26 | Parity with the seeds: 0 mismatches on 701 names, 109 dishes and 763 verdict paths |

## MCP

| Server | Tools (all read-only) | Transport |
|---|---|---|
| happygut-foodgraph | search_dish, get_components, explain_verdict_path | stdio, Streamable HTTP (bearer token) |
| happygut-guidelines | search_rules, get_rule, list_sources, search_passages | same |
| happygut-evals | get_results, pattern_recovery, check_red_flags | same |
| happygut-journal | get_overview, get_recent_days, get_patterns (one patient, own sign-in) | same |

Used while building: GitHub MCP (pull requests, CI, merges). Tests: `services/mcp/tests` (25).

## Local AI

| What | Proof | Limit |
|---|---|---|
| Gemma 3 12B on Ollama, team GPU (AMD RX 7700 XT, ROCm): Bangla dish-name spellings, 3 seeded samples, 2-of-3 vote | `data/gpu_jobs/g2/meta.json` (model digest, seeds, timings) | Offline job only |
| BGE-M3 with sentence-transformers: 302 dish-name vectors | `data/gpu_jobs/g3/meta.json` | Not used by the live app |

The live app uses no local model.

## Docs

| What | Where |
|---|---|
| Architecture as built, data flow, assistant and RAG diagrams | `docs/02-architecture.md` §0 |
| Data lifecycle, licences, governance | `docs/03-data.md` |
| Features and how to use them | `docs/feature-guide.md` |
| Live docs | https://happygut-web.vercel.app/docs (pitch deck and technical documentation with live data), `/about`, `/about/ai` |
| Business model (Bangladesh) | `docs/business-model.md` |

## Ethics and privacy

| What | Where |
|---|---|
| Never "safe"; "linked to", never "caused"; no medicine advice; cite or "Not sure" | `AGENTS.md` rules 1–6; guard; CI gate |
| Export and delete my data | Settings → Your data; `GET /v1/me/export`, `DELETE /v1/me/data` |
| WHO guidance and Bangladesh's Personal Data Protection Ordinance 2025, mapped | `/about/ai`, `apps/web/src/pages/AboutAi.tsx` |
| Simulated data labelled everywhere | App notice at entry; every evaluation report |

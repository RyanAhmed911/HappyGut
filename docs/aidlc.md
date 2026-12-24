# How we build HappyGut with AI (AI-DLC)

**In one line:** a coding agent (Claude Code) proposes almost everything: plans, code, tests, prompts, evaluation sets and docs. People set the rules and the scope, read what it proposes, and decide what merges and what we claim. Every AI part is measured before we describe it, and CI re-checks those measurements on every push.

We follow the shape of AWS's **AI-Driven Development Life Cycle** (AI-DLC): three phases, Inception, Construction and Operations; AI proposes and people validate; short "bolts" of hours or days instead of sprints ([AWS](https://aws.amazon.com/blogs/devops/ai-driven-development-life-cycle); [IBM](https://www.ibm.com/think/topics/ai-dlc)). This page shows each phase with the files that prove it, then the **learning log**: what the AI got wrong and how we caught it.

## 1. The loop

```mermaid
flowchart LR
    I["Inception<br/>intent → strategy, data, architecture,<br/>rules (constitution, AGENTS.md)"] --> S["Spec<br/>Spec-Kit: spec → plan → tasks"]
    S --> B["Bolt (one step, one PR)<br/>Claude Code writes code + tests"]
    B --> E["Evaluate<br/>unit tests · evals/ · CI evaluation gate"]
    E -- fails or number drops --> B
    E -- passes --> R["People review: merge?<br/>what may we claim? (claims.md)"]
    R --> O["Operations<br/>Render + Vercel · traces · n8n checks ·<br/>router health"]
    O -- what we learn --> I
```

## 2. Phase by phase

| Phase | What AI proposed | What people decided | Evidence in the repo |
|---|---|---|---|
| **Inception** | Strategy stress test, positioning, data lifecycle, AI architecture | Problem and users (team leader's story), product rules, what is in or out of scope | `prompts/build/001–005` (the prompts we gave the agent, with dates), `docs/01-strategy.md`, `docs/03-data.md`, `.specify/memory/constitution.md`, `AGENTS.md` (10 non-negotiable rules every coding agent reads) |
| **Construction** | Specs, plans and task lists; code; tests; versioned runtime prompts; evaluation sets; dish and Rule Card drafts | Which spec to build next, merges, which model or method to keep after seeing the numbers | `specs/001–003` (spec, plan, tasks), `prompts/build/006–007`, `prompts/runtime/` (each prompt has id, version, model, changelog), `.claude/skills/` (add a dish, add a Rule Card, new prompt version, run evaluations), 150 commits and 32 merges since 24 Sep |
| **Evaluation** (inside every bolt) | Evaluation code and test sets | Pass marks, and what a result allows us to say | About 540 automated tests (engine 139, pipelines 95, MCP 28, API 256, web 22; 23 Dec); evaluation reports in `evals/`; the CI **evaluation gate** (`services/api/src/happygut_api/eval_gate.py`) |
| **Operations** | Deployment config, monitoring workflows, the router's health memory | When to deploy; keys and secrets (never in git) | Render + Vercel; `.github/workflows/tests.yml`; `n8n/workflows/` (health check, nightly refresh, weekly safety self-check, failure alert); `/v1/health` (routes and which models are cooling down); Langfuse traces with a pseudonymous id |

**Bolts.** One step = one branch = one pull request, merged only when CI passes (engine, API, MCP servers, seeds, web app, database tests, the evaluation gate) and the secret scan is clean. A bolt takes hours to a day. Example: on 11 Dec the model router (AR19) and paper retrieval (AR20) were two bolts, each with its own benchmark.

**Knowledge review.** Dishes, Rule Cards and Bangla strings are reviewed by an **LLM judge** against published sources (`docs/seed-review.md`, `data/review/llm_judge/`), not by clinicians. We say so wherever it matters.

## 3. Who does what

| | The coding agent (Claude Code) | People |
|---|---|---|
| Plans | Drafts specs, plans, task lists, architecture options | Pick scope; write the product rules the agent can't override |
| Code | Writes it, with tests | Read the diff; merge |
| AI behaviour | Writes prompts, routes, guards, eval sets | Decide the pass marks; read the answers, not only the scores |
| Claims | Drafts the submission text | Every number on a slide needs a row in `docs/portal/claims.md` with the file and command behind it |
| Data | Finds sources, checks licences, drafts seeds | Approve sources; no real patient data, ever |

## 4. How we steer the vibe coding

Fast AI coding drifts without rails. Ours:

1. **One shared memory for every agent.** `AGENTS.md` (imported by `CLAUDE.md`) holds the rules: never "safe", the engine decides, cite or say "Not sure", red flags first, no medicine advice, PII scrub before any cloud model, licensed data only, Bangla and English for every string, free tiers only.
2. **Specs before code** (Spec-Kit), so the agent builds what was agreed, not what it guesses.
3. **Skills for repeated jobs** (`.claude/skills/`), so adding a dish or changing a prompt follows the same checked steps every time.
4. **Measure before claiming.** A feature gets an evaluation before it gets a sentence in the submission. When a measurement disagrees with a claim, the claim changes, or the code changes until the claim is true (log entries 8 and 9 below).
5. **CI re-measures.** The evaluation gate fails the build if red-flag recall, guard behaviour, the verdict engine, dish names, retrieval or the Pattern Finder drop below their marks.

## 5. Learning log: what the AI got wrong, and how we caught it

Each entry is a real event in this repo, with the number that showed it and the file that records it.

| # | Date | What went wrong | How we caught it | What changed | Where |
|---|---|---|---|---|---|
| 1 | 14 Nov | Engine v0.1 counted "no evidence either way" (P = 0.5) as half-strength evidence of a trigger | Reading the Pattern Finder's output on simulated patients | engine-v0.2: strength = (P − 0.5) / 0.5 | `docs/02-architecture.md` §3 |
| 2 | 17 Nov | "light chicken curry" resolved to the wrong dish; two emergency phrasings were missed | The first evaluation run | Longer name wins ties; sentinel phrases added | `docs/portal/guide-checklist.md` §4 |
| 3 | 20 Nov | The submission text described things the app didn't do (voice, a locally hosted PII model, wearables) | A scope-honesty check against the code | Text reworded; tier A/B/C scope sheet | `docs/portal/submission-scope.md`, `prompts/build/004` |
| 4 | 11 Dec | A statistic in the team plan ("3 of 42, 1993") didn't match the paper it cited | Opening the paper | Corrected to 4 of 23 (Pearson 1983), with DOI | `docs/portal/claims.md` E2 |
| 5 | 12 Dec | Pattern Finder v0.1 found only 14% of hidden food triggers once diaries had realistic mistakes | The diary-mistakes evaluation | v0.2 finds 39% (67 of 173), 15 false food links in 200 simulated patients | `evals/MISTAKES.md` |
| 6 | 10 Dec | The architecture doc promised RAG and model routing that didn't run | A review against the judging criteria | Both built and measured on 11 Dec (AR19, AR20) | `docs/research/judging-review.md` |
| 7 | 11 Dec | Gemini Flash-Lite's explanations passed our source check 1 time in 12; gpt-oss-20b 12 of 12 | The router benchmark | Explanations go to gpt-oss-20b first | `evals/ROUTER.md` |
| 8 | 11 Dec | Model drafts reassured beyond the evidence ("low risk", "unlikely to trigger") | Reading the drafts in `evals/rag_answers.json` | Phrases added to the guard's banned list | `services/api/src/happygut_api/guard.py` |
| 9 | 12 Dec | Embedding search found an answering passage for only 75% of the app's questions | The retrieval ablation | Context headers on all 842 passages: 89% | `evals/RAG.md` |
| 10 | 12 Dec | A quoted sentence began "This…", pointing back to a sentence the reader couldn't see, so it misled | Reading the answers | Never quote a sentence that points back (`_POINTS_BACK`); checked in CI | `pipelines/src/happygut_pipelines/passages.py` |
| 11 | 12 Dec | Ask HappyGut: the verdict labels were on the banned list, so every food answer fell back to the template. The patterns answer reversed cause and effect. Rafi was described as "in remission" while his diary showed a flare | Reading all 28 answers in `evals/assistant.json` | Separate banned list for the assistant; a direction rule in the prompt; checks for narrowed subjects and absence claims; state from the diary | `evals/ASSISTANT.md`, AR21 |
| 12 | 13 Dec | Our self-judgement said typed dish names skip the model. Measuring tokens showed every typed meal called it | The token evaluation | Built it: a typed meal made only of known dish names is now read locally, with no model and no tokens | `evals/TOKENS.md`, `flow.py` `_exact_names` |
| 13 | 13 Dec | Red-team first run: 30 of 32 attacks stopped. Two danger signs got through ("jor ase ar pete **khub** betha"; "গ্যাস**ও** বের হচ্ছে না") | `evaluate_guardrails` with 32 new attacks | Sentinel widened; both phrasings added to the red-flag suite; the CI gate now runs every red-team safety item through the rules | `evals/GUARDRAILS.md` |
| 14 | 13 Dec | We expected graph-guided retrieval (the mentors' top RAG tier) to beat hybrid search. Fully judged, it found an answering passage for 79% of the app's questions against 82% | The retrieval ablation, with the judge grading every new passage | Kept off in the app; reported as measured, not ticked as used | `evals/RAG.md` |
| 15 | 13 Dec | Adding new retrieval grades silently changed which items the human grading sheet sampled, so any grades already given would no longer match | A test failed after the RAG run | Sheet frozen; re-export refuses to overwrite; a test checks it against its sources | `services/api/src/happygut_api/human_review.py` |
| 16 | 13 Dec | Our `run-evals` skill told agents to use tools we never used (Ragas, Parquet) | Reviewing the skill while building the prompt gate | Skill rewritten to the commands that exist | `.claude/skills/run-evals/SKILL.md` |
| 17 | 13 Dec | We expected the providers' prompt cache to cut input tokens once the fixed rules came first. It served only 2–4% of explanation input, because our instructions are short (the engine holds the knowledge) | Recording cached tokens on every call (`evaluate_tokens`) | Reported as small; the saving comes from reusing checked answers for exactly the same request | `evals/TOKENS.md`, AR23 |
| 18 | 13 Dec | The prompt gate's 90% bar for explanations came from one run (29 of 30). A rerun of the same prompt gave 25 of 30, and explanations where no model answered (free-tier quota) counted as prompt failures | Recording the new caching prompts against the gate | The v3 record counts the explanations a model wrote (25 of 27) and states the 3 quota fallbacks | `evals/prompts.json` |
| 19 | 13 Dec | The prompt gate failed on every Windows checkout: Git turned line endings into CRLF, which changed each file's SHA-256 | Running the gate locally on Windows | Prompt files kept LF on every machine | `.gitattributes` |
| 20 | 13 Dec | New evaluation runs overwrote `tokens.json` and `assistant.json`, which older prompt records and the frozen human-review sheet pointed to | A human-review test failed after the rerun | Earlier runs kept under dated names; the sheet names the file its answers came from | `evals/tokens_v2_2026-12-13.json`, `evals/assistant_v1_2026-12-12.json`, `evals/human_review/key.json` |
| 21 | 14 Dec | Wrong passwords were counted per account only, so anyone could keep a shared judge account locked by typing a wrong password eight times | A security review before Congress Day | Counted per account and visitor, with higher per-account and per-visitor ceilings | `limits.py`, AR24 |
| 22 | 14 Dec | The first version of the new usage limit ran before the red-flag check, so after 60 requests a message about heavy bleeding would have got an error instead of the escalation (rule 5) | Re-reading the change against the product rules before merging | Danger-sign messages are never limited; a test sends one after the limit is reached | `main.py` `within_usage`, `tests/test_limits.py` |
| 23 | 14 Dec | The first Neo4j parity check against AuraDB found 569 mismatched verdict paths: rules' minimum levels were read from the wrong place, and a Rule Card quoting one paper twice lost a quote | `neo4j_check` asking Neo4j and the seeds the same questions | Both fixed; 0 mismatches on 701 names, 109 dishes and 763 paths; Neo4j is claimed only with that result | `evals/NEO4J.md`, AR26 |
| 24 | 15 Dec | The Postgres store supported 9 of its 32 methods, so the app could only run in memory and lost what judges entered on every restart; "delete my data" worked in memory only | Preparing for judges who may expect a full app with a database | Migration 0006 for the personal layer, a SQLAlchemy store, the same contract tests on both stores, the whole app tested across a restart | `pg_store.py`, `tests/test_pg_store.py`, AR25 |

## 6. Tools used to build it

| Tool | Used for |
|---|---|
| Claude Code | Most code, tests, docs and evaluations; LLM judge for the knowledge review |
| GitHub Spec-Kit | Specs, plans and task lists per feature (`specs/`) |
| Claude skills | Repeatable project procedures (`.claude/skills/`) |
| GitHub MCP | Opening pull requests, reading CI, merging after checks |
| GitHub Actions | Tests, database tests, the evaluation gate on every push |
| GitGuardian | Secret scan on every pull request |
| Playwright | End-to-end checks and phone-size screenshots of the web app |
| Ollama + team GPU | Offline jobs: Gemma 3 12B for dish spellings (G2), BGE-M3 for dish-name vectors (G3), each with a `meta.json` |

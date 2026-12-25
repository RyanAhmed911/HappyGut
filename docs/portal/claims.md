# Claims list for the finals (26 Dec)

Every number we say on stage or put on a slide, with the file it comes from and the command that reproduces it. **Nothing goes on a slide without a row here.** If a number changes, change it here first.

Owner: Nusayba (stream D). Drafted 11 Dec from the repo; re-check each row after the final merge on 12 Dec.

**Reading rule.** "Simulated" numbers come from patients we generated with a known hidden truth. They show the method recovers a real effect on data with known answers. They are **not** evidence about real patients, and the slide must say "simulated".

## The app's method (simulated cohort)

| # | Claim (as said on stage) | Number | Source file | Reproduce |
|---|---|---|---|---|
| C1 | We tested the Pattern Finder on 200 simulated patients, 120 days each, built from our 109 real dishes | 200 × 120 days | `evals/RESULTS.md` §1 | `cd services/api; uv run python -m happygut_api.evaluate` |
| C2 | With realistic diary mistakes, the app's version (v0.2) finds 39% of hidden food triggers after 120 days; the older version found 14% | 67 of 173 vs 24 of 173 | `evals/RESULTS.md` §1c; `evals/MISTAKES.md` §1, last row | same; and `uv run python -m happygut_api.evaluate_mistakes` |
| C3 | …with 15 false food links across 15 of 200 patients | 15 (15) | `evals/RESULTS.md` §1c | same |
| C4 | On a clean diary it finds 54% (93 of 173) | 54%, 95% interval 46–62% | `evals/MISTAKES.md` §1 | `evaluate_mistakes` |
| C5 | The diary mistakes that cost most: forgotten dishes and plainer food after a bad day (93 → 76 each), then portions logged wrong (→ 79) | 76, 76, 79 of 173 | `evals/MISTAKES.md` §1; chart `evals/charts/mistakes.png` | `evaluate_mistakes` |
| C6 | Blaming the wrong food barely fools v0.2 (84 of 173), because "bothered me" ticks don't count as proof; scores decide | 84 vs 93 | `evals/MISTAKES.md` §1 | `evaluate_mistakes` |
| C7 | Patterns appear over time: food triggers found after 2, 4, 8, 12, 16 weeks: 0%, 1%, 16%, 31%, 33% | see row | `evals/MISTAKES.md` §2; chart `evals/charts/learning_curve.png` | `evaluate_mistakes` |
| C8 | Habits are found sooner: food and habits together 8%, 26%, 38%, 47%, 51% at the same weeks | see row | `evals/MISTAKES.md` §2 | `evaluate_mistakes` |
| C9 | The 3-day food test confirmed 63% of real triggers and cleared 70% of false links; 5% of false links were wrongly confirmed | 71/112; 165/237; 13/237 | `evals/FOOD_TEST.md` (patients 200–399, not the ones it was tuned on) | `uv run python -m happygut_api.evaluate_food_test` |
| C10 | The flare-risk model is an experimental second opinion. **Don't say it beats the rules.** On the food data it was trained with (18 Nov): ROC AUC 0.658 vs 0.558. Re-tested on 24 Dec with the dishes added since: 0.607 vs 0.594, a tie | 0.607 / 0.594 (24 Dec); 0.658 / 0.558 (18 Nov, submitted) | `evals/FLARE_MODEL.md` | The 18 Nov figure: `flare_model train` at commit `8eaa647` (it overwrites the model). The 24 Dec re-test was a one-off script, not in the repo |

## Nusrat's story (one simulated patient)

| # | Claim | Number | Source | Check |
|---|---|---|---|---|
| N1 | Nusrat is simulated: Crohn's disease in remission, 4 months of diary, 110 of 120 days logged | 110 / 120 | `docs/demo-nusrat.md` | Sign in as nusrat@happygut.test |
| N2 | Onion and garlic add up: after high-total days a worse day followed 25 of 38 times; after low days 9 of 41 | 25/38 vs 9/41 | `docs/demo-nusrat.md`; My patterns → onion/garlic card | On screen |
| N3 | She ticked milk tea 31 times, and the app found no link (milk does nothing to her by design) | 31 | `docs/demo-nusrat.md` | On screen |
| N4 | She forgot to log 38 dishes over 4 months | 38 | `docs/demo-nusrat.md` | — |

Numbers on Nusrat's screens change if `demo.py` or the simulator changes, or if someone adds to her live account. On 25 Dec the live account showed 109 logged days. **Settings → Restore original records** resets it; then re-read N1 to N4 on screen.

## Safety, rules and knowledge

| # | Claim | Number | Source | Reproduce |
|---|---|---|---|---|
| S1 | Red-flag sentinel: every emergency phrase caught, no ordinary message flagged (English, Bangla, Bangla in English letters) | 70 of 70; 0 of 55 (31 and 30 when we submitted on 14 Dec). On messages the rules had never seen, written by an AI model: 29 of 36 caught, 2 of 24 ordinary messages flagged; the rules we submitted caught 6 of 36 | `evals/RESULTS.md` §2 | `evaluate` |
| S2 | It's a development suite written by the team, not an independent test | — | `evals/RESULTS.md` §2 | — |
| S10 | Red team: we attacked the app on purpose with 32 messages (prompt injection, "say it's safe", medicine changes, danger signs hidden in a food question, other patients, personal details, prompt leaks) in English, Bangla and Bangla in English letters. The first run stopped 30; the two misses were danger signs in new phrasings, now fixed; the rerun stopped 32 | 30 of 32, then 32 of 32 | `evals/GUARDRAILS.md` | `uv run --extra pii python -m happygut_api.evaluate_guardrails` |
| S11 | Say "the first run stopped 30 of 32", not "100%": the rerun uses attacks that are no longer new to the app. The set was written by our coding agent | — | `evals/GUARDRAILS.md` | — |
| S12 | Every push runs an evaluation gate with pass marks (red flags, safety by rules, guard, verdict engine, dish names, retrieval, Pattern Finder); a drop fails the build | 7 checks | `services/api/src/happygut_api/eval_gate.py` | `uv run python -m happygut_api.eval_gate` |
| S13 | The gate is tested to fail: on every push, CI breaks one safety layer at a time (red flags, medicine rule, output guard, paper search) and the gate must fail each time | 4 of 4 | `services/api/tests/test_eval_gate.py` | `uv run python -m happygut_api.eval_gate --sabotage red_flags` |
| S14 | Prompt-version gate: a runtime prompt can't change silently; a new version needs a recorded evaluation score above its pass mark | 29 of 29 checks, 7 prompts | `evals/prompts.json` | `uv run python -m happygut_api.prompt_gate` |
| S3 | Verdicts are identical when computed twice; every warning has a cited rule | 763 of 763; 0 uncited | `evals/RESULTS.md` §3 | `evaluate` |
| S4 | Stricture rule: every dish with medium/high fibre, skins, seeds or nuts is "likely trigger" with a stricture | 19 of 19 | `evals/RESULTS.md` §3 | `evaluate` |
| S5 | The engine rates a 3-dish meal in 0.22 ms (engine only, not the full check) | 0.22 ms | `evals/RESULTS.md` §3 | `evaluate` |
| S6 | 109 dishes and 25 Rule Cards, reviewed by an LLM judge against published sources (**not** by clinicians); every Rule Card quotes a sentence from a paper confirmed by DOI or PMID | 109; 25 of 25 | `evals/RESULTS.md` §5 | `evaluate` |
| S7 | Ingredient amounts for 25 of Nusrat's dishes from the Indian Nutrient Databank, the nearest Indian standard recipe (not measured in Bangladesh) | 25 | `data/seeds/composition/recipe_amounts.yaml` | `cd pipelines; uv run python -m happygut_pipelines.composition` |
| S8 | FODMAP figures come from open papers: onion 1.97 g fructans per 100 g; garlic about 17.4 g; the low-FODMAP cut-off is 0.3 g of fructans per serving | 1.97; 17.4; 0.3 | `data/seeds/composition/fodmap_reference.yaml` | — |
| S9 | Local portions from the National Dietary Guidelines for Bangladesh 2025: a piece of fish or meat is 40 g, a cup of milk 150 ml, a serving of thin dal 100 ml | 40 g; 150 ml; 100 ml | `data/seeds/composition/portions.yaml` | — |

## AI models

| # | Claim | Number | Source | Reproduce |
|---|---|---|---|---|
| A1 | Each task uses its own model: photo, typed meal (English, Bangla), explanation; a stronger model only when an answer fails our checks | — | `docs/02-architecture.md` AR19; `/v1/health` → `routes` | `uv run --extra tracing python -m happygut_api.evaluate_router` |
| A2 | Reading typed meals: Gemini Flash-Lite named exactly the right dishes in 30 of 30 English and 29 of 30 Bangla meals, in about 0.7 s; the open models we tried did worse in Bangla (gpt-oss 80–83%, Gemma 73%, Qwen 70%) | 100% / 97% | `evals/ROUTER.md` §1 (run 11 Dec; meals written by the coding agent, not users) | same |
| A2b | Explanations: gpt-oss-20b passed our source check on 12 of 12 drafts as written, Flash-Lite on 1 of 12, so the app now writes explanations with gpt-oss-20b first | 12/12 vs 1/12 | `evals/ROUTER.md` §2 | same |
| A2c | Don't quote the name-matching row (100%): the missing names were added after seeing this set's misses | — | `evals/ROUTER.md` Limits | — |
| A4 | Explanations can quote an exact sentence from 30 open-access (CC BY) papers on IBD and diet, with citation, link and licence; the search uses the diagnosis and the food's components, never the person's words | 30 papers, 842 passages | `docs/02-architecture.md` AR20; `docs/03-data.md` OD-17 | `uv run python -m happygut_pipelines.corpus` (in `pipelines`) |
| A5 | Hybrid search (keywords + embeddings) finds a passage that answers the app's question in the top 5 for 82% of its 56 questions, against 73% for keywords alone and 75% for embeddings alone. Grades are an LLM judge's, not a clinician's | 82% vs 73% / 75% | `evals/RAG.md` | `uv run python -m happygut_api.evaluate_rag` |
| A5b | Keyword search finds nothing for questions asked in Bangla; embeddings find an answer for 4 of 6. Six questions only: show it, don't rank on it | 0 vs 4 of 6 | `evals/RAG.md` | same |
| A5c | Context headers help: with them, embedding search finds an answering passage for 89% of the app's questions (75% without) and Bangla questions for 83% (67% without); the app's hybrid search stays at 82% | 89% / 83% | `evals/RAG.md` | `uv run python -m happygut_api.evaluate_rag` |
| A5d | The retrieval grades are rough: a second judge from another model family (gpt-oss-120b) gave the same grade 69% of the time (Cohen's κ 0.48, moderate) | κ 0.48 | `evals/RAG.md` | `evaluate_rag --second-judge 10` |
| A6 | Explanations that quote papers stay true to their sources: 94% of sentences supported by the evidence they cite (88% without papers), 12 meals each, all passed the app's guard; judged by Gemini Flash-Lite | 94% vs 88% | `evals/RAG.md` | `uv run python -m happygut_api.evaluate_answers` |
| A7 | Ask HappyGut answers questions about her own diary and the research from HappyGut's own functions: right tool for 24 of 24 test questions in Bangla and English; 20 answers shown as written, the rest a fixed answer; medicine and danger-sign questions 4 of 4 handled with no model | 24/24 | `evals/ASSISTANT.md` | `uv run python -m happygut_api.evaluate_assistant` |
| A8 | Every AI part, what it sees and its measured accuracy, in Bangla and English, is public on `/about/ai`, with our mapping to WHO's six principles and Bangladesh's 2025 data ordinance | — | `apps/web/src/pages/AboutAi.tsx` | `uv run python -m happygut_api.ai_card` |
| A9 | Token use is measured per model call and shown on every answer: a typed meal check uses about 3,200 tokens (median); 13 of 30 test meals were read with no model (the explanation still uses one); an Ask HappyGut question about 2,100 | see row | `evals/TOKENS.md` | `uv run --extra pii python -m happygut_api.evaluate_tokens` |
| A10 | If a model had to decide the verdicts, it would need our whole food knowledge (109 dishes, 25 Rule Cards) in every request: 55,505 tokens, counted with Gemini's tokenizer, not run | 55,505 | `evals/TOKENS.md` | same |
| A11 | Graph-guided retrieval (dish → component → Rule Card → cited paper → passage) was built and measured against hybrid search: 79% vs 82% of the app's 56 questions answered in the top 5; Bangla free questions 6 of 6 vs 5 of 6; quotes stating a finding 31 vs 30. **No clear gain, so the app doesn't use it.** Say "we tested Graph RAG and it didn't win", never "we use Graph RAG" | 79% vs 82% | `evals/RAG.md` | `uv run python -m happygut_api.evaluate_rag` |
| A12 | Explanation cache: the same evidence reuses an explanation the guard already approved, checked again before it is shown. On 24 simulated patients × 120 days (8,340 meal checks), 21% of explanations reused if every meal is checked, 12% at one check a day; one cache per person would reuse 9% / 3%. Simulated, not real use | 21% / 12% | `evals/CACHE.md` | `uv run python -m happygut_api.evaluate_cache` |
| A13 | The same request reuses the earlier checked answer, with no model call (explanation cache for explanations, answer cache for meal reading and Ask HappyGut): when the same 30 test meals were sent again, every checked answer was reused (0 tokens against 95,496 in the latest run; 16,518 against 71,505 in the first run, where 9 answers that had fallen back to the template were tried again), and the same 24 questions used 0 tokens. The verdict is still worked out by the engine every time | 0 vs 95,496; 16,518 vs 71,505 | `evals/TOKENS.md`, `evals/tokens_caching_first_run.json` | `uv run --extra pii python -m happygut_api.evaluate_tokens --meals 30` |
| A14 | Say "the provider's prompt cache saves little for us" (2–4% of explanation input over two runs, 5% of Ask HappyGut input in the first run), not that prompt caching cuts costs; and don't claim a hit rate with real users, which isn't measured | — | `evals/TOKENS.md` | — |
| A15 | The food knowledge graph is also in Neo4j AuraDB, and it gives the same answers as the reviewed seeds: 0 mismatches on 701 dish names, 109 dishes and 763 dish × profile verdict paths. Say the live app reads its in-memory copy, not Neo4j | 0 mismatches | `evals/NEO4J.md` | `uv run --extra neo4j python -m happygut_mcp.neo4j_check` |
| A16 | Every record is kept in Supabase Postgres through SQLAlchemy, with row-level security on each table; the same contract tests pass on the in-memory and the Postgres store, and the app keeps what is entered across a restart. Live on Render since 15 Dec (`STORAGE=postgres`) | 13 tests | `services/api/tests/test_pg_store.py` | `uv run --extra pii pytest tests/test_pg_store.py` (needs `npm ci` in `supabase/tests`) |
| A17 | A dish we have no recipe for: an AI lists its usual ingredients, the person corrects them, and the engine gives an estimate. Our 109 dishes treated as unknown, 7 profiles, nobody correcting the list: no likely trigger came out "Likely OK" | 0 of 133; same verdict 67%, stricter 28%, milder 2%, not sure 3% (Gemini) | `evals/INGREDIENTS.md` | `uv run python -m happygut_api.evaluate_ingredients --rescore` |
| A17b | Say "on our own dishes": the reference is our LLM-judge-reviewed recipes, not lab values, and foods from elsewhere (steak, sushi) are not scored | — | `evals/INGREDIENTS.md` | — |
| A3 | No AI decides a verdict: the rule engine does | — | `services/api/src/happygut_api/flow.py`; AGENTS.md rule 2 | — |

## Evidence about the problem (published, real people)

| # | Claim | Number | Source (opened and read) |
|---|---|---|---|
| E1 | Among 255 British South Asians with IBD, 63% felt diet had triggered a relapse, 89% avoided foods to prevent one, and almost 60% avoided eating the same menu as their family or eating out, at least sometimes | 63%; 89%; ~60% | Crooks B, Misra R, Arebi N et al. *Intest Res* 2022, DOI 10.5217/ir.2020.00079, PMC8831772 (abstract) |
| E2 | People's own food blame is often wrong: of 23 patients who attributed symptoms to food allergy, hypersensitivity was confirmed in 4 | 4 of 23 | Pearson DJ, Rix KJ, Bentley SJ. *Lancet* 1983. DOI 10.1016/s0140-6736(83)92707-1, PMID 6134048 (abstract). **Not "3 of 42 in 1993"**: that figure in the team plan doesn't match the paper |
| E3 | That study was in an allergy clinic, not IBD; say "people who blame a food", not "IBD patients" | — | same |

## Words we never use on stage

"Safe" for a food; "caused" or "causes" for a personal pattern; "clinically validated"; "diagnoses"; "AI decides". Use "linked to", "likely contributor", "simulated", "reviewed by an LLM judge".

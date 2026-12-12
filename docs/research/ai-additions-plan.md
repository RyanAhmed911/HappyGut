# Plan: the AI additions we can build without the team (10–13 Dec 2026)

Follows [`judging-review.md`](judging-review.md). These are the items worth points that one person can build alone on free services: a **model router**, a **small licensed hybrid RAG**, and an **AI transparency page**. Everything here uses free tiers with no card (project rule 10). Every limit below was checked on 10 Dec 2026; the official pages don't publish most free-tier numbers, so the ones marked *(reported)* come from third-party trackers and must be checked in our own dashboards.

## 1. What the research changed

| Finding | Source | What it means for us |
|---|---|---|
| Gemini's free **Flash** may be down to about **20 requests a day** per project; **Flash-Lite** about 500 a day; **Gemma 4** about 14,400 a day *(reported)*. Google's own rate-limit page says to read the numbers in AI Studio | [Google rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), [aifreeapi](https://www.aifreeapi.com/en/posts/gemini-api-rate-limits-per-tier), [imisofts](https://imisofts.com/blog/gemini-api-free-tier-limits/) | Our photo fallback is Flash. On demo day, judges trying the app could use up Flash in minutes. The router is protection for the demo, not only points |
| Gemma 4 (`gemma-4-31b-it`, `gemma-4-26b-a4b-it`) runs on the same Gemini API key and accepts images | [Gemma on the Gemini API](https://ai.google.dev/gemma/docs/core/gemma_on_gemini_api) | A high-quota backup for photos and text, from a different model family |
| Groq's official page: gpt-oss-120b / 20b and qwen3.8-27b at 30 a minute and **1,000 a day**; **Llama Prompt Guard 2** at 14,400 a day; Whisper at 2,000 a day. No change announced on the page | [Groq rate limits](https://console.groq.com/docs/rate-limits), [Groq models](https://console.groq.com/docs/models) | Groq stays the explanation fallback. Prompt Guard 2 is a free, separate safety model for typed text |
| One tracker says Groq's free tier drops to **100 a day from 14 Dec**, the day before our demo. Not on Groq's page | [klymentiev](https://klymentiev.com/blog/groq-pricing) | Unconfirmed. The router must survive Groq disappearing; the template is the last step |
| On Google's free tier, "content is used to improve our products" | [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) | We already scrub PII before any cloud call (rule 7). Say this plainly on the transparency page |
| Render's free service has **512 MB RAM and 0.1 CPU** and sleeps after 15 minutes | [Render free](https://render.com/docs/free), [compute plans](https://render.com/docs/compute-plans) | No embedding or reranking model can run inside the API. Embed the corpus offline; embed queries through the free Gemini API; keyword search runs in-process |
| Europe PMC: free, no key; `OPEN_ACCESS:y AND LICENSE:"cc by"` works. A narrow IBD-diet search returned **1,842** CC BY reviews; full text downloads as XML with the licence inside (tested on PMC13589753) | [Europe PMC REST](https://europepmc.org/RestfulWebService), [PMC OA terms](https://pmc.ncbi.nlm.nih.gov/tools/openftlist) | A licensed corpus can be built by script, with a licence manifest per paper |
| Bangla speech: Gemini batch 13.3% character error rate against Groq Whisper large-v3 30.7% on 1,001 Bangla clips (Sept 2026). Gemini 3.5 Transcribe lists bn-BD as "Experimental" | [Riverborn benchmark](https://riverborn.com/research/bangla-speech-to-text-benchmark), [Gemini 3.5 Transcribe](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-transcribe) | Voice would use Gemini, not Whisper. But audio can't be scrubbed before it reaches the cloud, which breaks rule 7. **Deferred; needs a team decision** |
| Routing practice: a cheap model first, rules or a classifier for the first choice, and a threshold that escalates to a stronger model | [FrugalGPT](https://arxiv.org/abs/2305.05176), [RouteLLM](https://arxiv.org/abs/2406.18665), [routing survey 2026](https://arxiv.org/abs/2603.04445), [clinical routing 2026](https://arxiv.org/abs/2610.26937) | Our router: rules by task and input, escalation on checkable failures, quota-aware fallback |
| Retrieval practice: a short context header per chunk plus keyword + embedding search cut failed retrievals by 49% in Anthropic's tests; medical RAG gains depend on the corpus | [Contextual retrieval](https://www.anthropic.com/engineering/contextual-retrieval), [MedRAG](https://arxiv.org/abs/2402.13178) | We already have the header prompt (`prompts/runtime/g1-context-header`). Measure each step instead of assuming it helps |

"Really cheap" paid options (Gemini Tier 1, OpenRouter's $10 credit for 1,000 free requests a day) all need a card, which rule 10 forbids. They are listed only as a team decision if the free tiers fail.

## 2. R1. Model router (~1 day)

**What judges see:** each task goes to the model that suits it, with a reason; a stronger model is used only when a check fails; the verdict and red flags never go to a model.

| Task | First choice | Steps up to (and when) | If quota runs out | Why |
|---|---|---|---|---|
| Photo of a meal | Gemini Flash-Lite (vision, 1–2 s) | Gemini Flash when no dish is recognised, the output fails its schema, or the photo has several dishes | Gemma 4 31B (vision, high quota) | Fast and cheap first; Flash is scarce, so it's kept for hard photos |
| Typed meal, English | Groq gpt-oss-20b *(if the benchmark agrees)* | Gemini Flash-Lite when no dish resolves | Gemma 4 | Text only, so no vision model is needed; fastest |
| Typed meal, Bangla | Gemini Flash-Lite *(if the benchmark agrees)* | Gemini Flash | Gemma 4 | Gemini did best on Bangla in the speech benchmark above; for typed Bangla our own benchmark decides |
| Typed-text safety screen | Llama Prompt Guard 2 86M (Groq) | — | Skip and log | A separate classifier for prompt injection. It doesn't list Bangla among its languages, so it only flags and logs; it never blocks a meal on its own |
| Explanation | Gemini Flash-Lite | Groq gpt-oss-120b when citations are missing or invalid | Template text (no model) | The explanation must cite only the evidence packet; a failed citation check escalates |
| Retrieval embeddings | gemini-embedding-001 (768 dims) | — | Keyword search only | Free; strong cross-lingual results; same model offline and live |
| Judging faithfulness (offline evaluation only) | Groq gpt-oss-120b | — | — | A different model family from the one that wrote the text, so it doesn't grade itself |
| Assistant: understanding the question (which tool to call, with which date and dish) | Gemini Flash-Lite (function calling, Bangla) | Groq gpt-oss-120b when the tool call is invalid | Rule-based intent matching for the top 6 questions | Needs reliable tool calls in Bangla and English; see §8 |
| Assistant: writing the answer from tool results | Groq gpt-oss-20b (fast) | Gemini Flash-Lite when the grounding check fails | Template answer per tool | Only rephrases numbers the tools returned |
| Verdict, red flags, stricture rules | **No model, by design** | — | — | Deterministic and unit-tested (rules 2, 4, 5) |

**How it works**
- `services/api/src/happygut_api/router.py`: the table above as data (task → ordered steps with a reason code), loaded from `settings` so models can be swapped without code changes. Model names still pass through `model_catalog.py`, which already replaces retired names at start-up.
- Three kinds of decision: **before** the call (task, photo or text, language detected by script), **after** the call (schema failure, no dish resolved, citation check failed → next step), and **quota** (429 or timeout → next provider; a per-model counter that resets at midnight Pacific time skips a model known to be out of quota).
- Every meal check stores its route: models tried, the reason for each step, time taken. It goes into Langfuse and into the meal record.
- **"How this answer was made"**: a folded panel on the verdict card (Bangla and English). For example: "Photo read by Gemini Flash-Lite (fast vision model) · Verdict from HappyGut's rule engine (no AI) · Explanation by Gemini Flash-Lite, checked against 3 sources."
- A response cache for identical scrubbed inputs (the demo dishes), so judges repeating Nusrat's checks don't spend quota.

**Benchmark (`evals/ROUTER.md`):** 60 typed meals, 30 English and 30 Bangla, written from the demo dishes, with the expected dish IDs. Each candidate model reads them; we record dish accuracy, schema failures and time. The router's first choices come from this table, not from guesses. About 300 calls in all, spread across models. Photos: about 15 photos the team takes of real meals (no patient data), since the Mendeley photo sets still have unchecked licences.

**Tests:** route selection per task and language; escalation on each failure type; quota skip; the template as the last step; the verdict path never calls a model.

## 3. R2. Small licensed hybrid RAG (~1.5 days)

> **Status 11 Dec: built** (decision AR20, results in [`../../evals/RAG.md`](../../evals/RAG.md)). Differences from the plan below:
> - Corpus: 30 CC BY papers (7 Rule Card papers + 23 from PMC searches; Europe PMC's search was down, so PMC's "cc by license" filter was used and each licence re-checked in the paper's XML), 842 passages of 120–320 words.
> - Keyword search is our own BM25 in pure Python instead of `bm25s` (842 passages don't need it, and it keeps the server image small).
> - The app's queries are a fixed set (component × diagnosis × state, 56 in all), so their embeddings are made offline: no model call at answer time.
> - Context headers: done for all 842 passages (736 by Gemma 4, 106 by Gemini 3.1 Flash-Lite, because Gemma was overloaded on 11 Dec: up to 90 s a call, then 503s; each header records its model). Their embeddings wait for tomorrow: the free embedding quota is **1,000 texts a day** per model, and 11 Dec used it. Run `build_passages embed` then `evaluate_rag` after it resets (midnight Pacific). The app is unaffected: it makes no embedding call at answer time.
> - Faithfulness of explanations (`evaluate_answers`): the first run showed the model reassuring about dishes with nothing flagged ("free of known triggers", "low risk") and narrowing "people with IBD" to "people with Crohn's". Prompt v2 and the guard now forbid both; after that, 94% of sentences were supported with papers and 88% without (12 meals each, Gemini Flash-Lite as judge).
> - Labels: an LLM judge (Gemini Flash-Lite) grades every passage any method ranks in the top 5, and also the quoted sentence itself. Nobody has read every label yet; that is the team's job before quoting the numbers.
> - The quote is one sentence, picked to name the dish's main concern and to state a finding or advice, never about medicine or animal studies.

**What judges see:** the explanation quotes the exact sentence from an open-access paper, with a link and its licence; with nothing relevant, it says so; and we show measured retrieval quality for each search method.

**Corpus**
- Start: the CC BY papers our Rule Cards already cite (27 Rule Card citations point to CC BY 4.0 papers).
- Add 20–40 CC BY reviews and guidelines from Europe PMC (`OPEN_ACCESS:y AND LICENSE:"cc by"`), on IBD diet, FODMAPs, fibre and strictures, exclusive enteral nutrition, and dietary trials. CC BY and CC0 only; no NC or ND.
- `scripts/corpus/fetch_europepmc.py` writes `data/corpus/manifest.json` (PMCID, DOI, title, licence, retrieval date) and one row per source in `docs/03-data.md` before anything is indexed (rule 8). `03-data.md` is Tajvi's file, so announce it in the group.
- ESPEN and IOIBD full text stays out until their licences allow it.

**Index (built offline, shipped with the app)**
- Split the JATS XML by section into chunks of 300–500 tokens; drop references, tables and figure captions.
- One context header per chunk from the existing G1 prompt, made once by Gemma 4 on the free API, or on the local GPU (qwen3:14b, as the prompt specifies). About 1,500 chunks fit in a day's Gemma quota.
- Embed the header plus chunk with gemini-embedding-001 at 768 dimensions: about 1,500 × 768 × 4 bytes ≈ 5 MB, fine for 512 MB.
- Keyword index with `bm25s` (pure Python and NumPy, small). Combine both lists with reciprocal rank fusion (k = 60).

**Query: built from the engine's facts, not the user's words**
- The query is made in English from the evidence packet: food component, diagnosis, disease state, dish ingredients (for example "fructans onion garlic Crohn's disease remission").
- So no user text, and no personal data, reaches the embedding API, and keyword search works even when the patient writes in Bangla.

**Use**
- Retrieved passages join the evidence packet as `paper:<PMCID>#<chunk>` with the exact sentence. The explanation must cite them; the existing citation check rejects anything else.
- Below a score threshold, no passage is added and the explanation says the papers don't cover it. The verdict itself is unchanged: it stays with the engine.
- The guidelines MCP gets a `search_passages` tool using the same index, replacing keyword-only search.

**Evaluation (`evals/RAG.md`; closes the "RAG ablation" item in roadmap step 4)**
- 50 questions from real verdict situations, each with the chunks that answer it. An LLM drafts the labels; we read and correct every one, and the doc says so.
- **Retrieval:** recall@5, MRR and nDCG@10 for keyword only, embeddings only, hybrid, and hybrid with context headers.
- **Answers:** citation validity (deterministic: every cited ID was retrieved) and faithfulness (share of explanation sentences supported by their cited passage, judged by gpt-oss-120b), for explanations with and without RAG. Faithfulness follows the [Ragas](https://arxiv.org/abs/2309.15217) definition; we compute it ourselves so there is no heavy dependency.
- Honest limit: a small corpus. We use retrieval for exact citations, and it grows with the corpus.

## 4. R3. AI transparency page (~half a day)

> **Status 12 Dec: built.** `/about/ai` (public) and "Download / Delete my data" in Settings. Its numbers come from the evaluation files through `services/api/src/happygut_api/ai_card.py`, and a test fails if they drift. The consent screen is still a draft (`docs/portal/consent-draft.md`).

- `/about/ai` in Bangla and English, built from the router table and the evaluation files so the numbers can't drift.
- For each model: its task, what it sees (scrubbed text or a photo; never names or the diary history), its measured accuracy, and what happens when it fails.
- Plain statements:
  - Free-tier providers may use requests to improve their products, which is why we scrub first.
  - Verdicts and red flags never come from AI.
  - Personal patterns say "linked to", never "caused".
- A mapping to the [WHO guidance on large multimodal models](https://www.who.int/news/item/18-01-2024-who-releases-ai-ethics-and-governance-guidance-for-large-multi-modal-models) (transparency, human oversight, accountability, data protection) and to Bangladesh's Personal Data Protection Ordinance 2025 (consent, purpose limit, deletion).
- "Download my data" and "Delete my data" buttons (the demo store is in memory, so this is small).

## 5. Optional and deferred

| Item | Decision |
|---|---|
| "Ask HappyGut" assistant | Moved into the plan as R4 (§8) |
| Typed diary ("had khichuri for lunch and two singara"), turned into diary items with portions | After the 15th |
| A plain-language summary for the doctor's report | After the 15th; the report stays deterministic |
| Bangla voice input | Deferred: audio reaches the cloud before scrubbing, against rule 7. Needs a team decision or a rule change, with consent shown first |
| Reranker (Jina's free key gives 10M tokens; Cohere's trial key is rate-limited) | Only if the evaluation shows hybrid search ranking the right chunk low |
| A local embedding model | Not on Render free (512 MB) |
| Extra Gemini projects or accounts to get more quota | No: it works around the provider's limits |

## 6. Order

Work goes on a new branch off `feat/story-why-food-test`, so it merges after F1–F7.

| When | Work |
|---|---|
| 10 Dec | Router core and tests; the "today check" engine function and its tests |
| 11 Dec | Assistant: tools, pipeline, side panel, quick answers without a model; benchmark meals; "How this answer was made" panel |
| 12 Dec | RAG (the 7 papers plus about 20 CC BY reviews) as an assistant tool and in the meal explanation; `evals/ROUTER.md`, `evals/ASSISTANT.md`, `evals/RAG.md`; merge |
| 13 Dec | Transparency page (small), Bangla check of the new strings, final numbers, redeploy |

This is tight: about 4 days of work in 3½. If behind, cut in this order: RAG evaluation down to retrieval scores only → transparency page down to a section on `/about` → assistant answers in English and Bangla but quick answers only for 3 questions. Never cut: the today check's tests, the red-flag stop, the grounding check.

## 7. Needs a person, not code

- **You:** read the real free limits in AI Studio (Rate limits page) and the Groq console, especially whether Groq changes on 14 Dec.
- **Tajvi:** agree to the corpus rows in `03-data.md`.
- **Zarin:** add the new environment variables on Render when redeploying.
- **Team:** decide on voice (rule 7).

## 8. R4. "Ask HappyGut": an assistant that reads her own data (~1.5 days)

> **Status 12 Dec: built** (AR21, [`../../evals/ASSISTANT.md`](../../evals/ASSISTANT.md)): six tools (day, patterns, food, papers, overview, food test), red flags and medicine handled by rules, a planner and a writer on their own router routes, and an answer check. Right tool for 24 of 24 test questions; 20 answers shown as written. Not built from this plan: `today_check` with portions and today's total (the food tool gives the engine's verdict for her current state), the 6 quick answers without any model beyond keyword planning, and `get_period` / `get_appointments` tools.

A chat panel that answers questions about the person's own diary and patterns, by calling the app's existing functions. **The models choose which function to call and put the answer into words; every fact and every verdict comes from the functions.** This is where model routing is easiest to see: one question passes through several models, each picked for its step.

### Where it lives
- A "Ask HappyGut" button on every page: a side panel on desktop, a bottom sheet on the phone.
- Suggested questions that depend on the page: on a diary day, "Why was this day worse?"; in the food guide, "Can I have this today?"; on My patterns, "What's linked to my bad days?".
- Every answer ends with "Based on" links (the diary day, the pattern card, the paper) that open the screen it came from.

### What it can answer (tools, all read-only)

| Question (Bangla or English) | Tool | Uses what already exists |
|---|---|---|
| "Was I in a flare on 8 Dec?" | `get_period(date)` | Remission / flare periods (`/v1/insights/periods`) |
| "Did I have any discomfort on Tuesday?" | `get_day(date)` | The diary day: pain, stool, reactions, sleep, stress (`/v1/diary/{day}`) |
| "Why was Tuesday bad?" | `explain_day(date)` | "Why was this day worse?" (F6) |
| "Can I have biryani today?" / "a bit of biryani?" | `find_dish(name)` then `today_check(dish, portion)` | **New**, see below |
| "What's linked to my bad days?" | `get_patterns(scope)` | Pattern Finder v0.2 |
| "How am I doing lately?" | `get_overview(days)` + `get_flare_risk()` | The same summary the journal MCP serves; flare outlook |
| "How can I check if onion bothers me?" | `food_test(factor)` | The 3-day food test (F7) |
| "What does research say about onion and Crohn's?" | `search_passages(query)` | RAG (R2) |
| "What should I eat this week?" | `get_meal_plan()` | `/v1/foods/plan` |
| "When is my next appointment?" | `get_appointments()` | Appointments |

The tools are the same functions the API and the journal MCP server already use, so the "tools over MCP" story holds: the assistant and outside agents see the same functions.

### "Can I have a bit of biryani today?": the new today check

Today's verdict looks only at the dish and the person's history. It ignores how much she eats and what she has already eaten today. `today_check` (new, in `engine/`, deterministic and unit-tested) adds both:

1. **Red flags first.** If today's or yesterday's diary has a red-flag symptom, stop and point to a clinician (rule 5).
2. **Stricture rules** before anything else (rule 4).
3. **The dish's personal verdict**, as now (`assess_dish` with her personal evidence).
4. **Portion.** A small, normal or large portion turns each component level into a dose, as the Pattern Finder already does for day totals.
5. **Today so far.** For each food she has a "day total" link with (for Nusrat, onion/garlic), today's logged meals plus this portion are compared with her own amounts: her usual calm-day level and the level on days before worse days, from her dose model.
6. **Her current state.** A flare period or a high flare outlook moves the result one step more cautious. A worse day yesterday is mentioned.
7. **The answer:** a graded verdict (never "safe"), the reasons, and what would change it, for example: "a small plate is 🟡 Caution; a full plate after today's dal is 🔴 Likely trigger for you", plus an alternative from the food guide.

The model only words this. The verdict and the portion comparison come from the engine.

### One question, several models

1. **Red-flag sentinel** (rules, no model). Red flag → the escalation card. Nothing else runs.
2. **PII scrub** (Presidio and our Bangladesh rules), as for meal checks.
3. **Prompt Guard 2** (Groq, small classifier) flags prompt injection; it is logged and shown in the trace. It doesn't list Bangla among its languages, so it never blocks on its own.
4. **Tool chooser** (Gemini Flash-Lite, function calling) picks the tool and its arguments. Dates like "Tuesday", "yesterday" or "৮ ডিসেম্বর" are resolved against today's date in Dhaka, which the server supplies. The patient ID always comes from the session, never from the model.
5. **Tools run in our backend** (no model).
6. **Answer writer** (Groq gpt-oss-20b, fast) words the answer from the tool results, in the question's language.
7. **Checks** (no model):
   - every number and date in the answer must appear in the tool results;
   - no "safe" and no "caused";
   - no medicine advice.

   A failed check → one retry with a stronger model → the template answer.
8. **No model at all** if every provider is out: the top 6 questions have rule-based intent matching and template answers, so the demo still works.

Each step appears in "How this answer was made".

### Privacy
- Tool results are personal health data, and they go to a cloud model to be worded. Send the minimum: no names, no free-text notes, dates only as needed, numbers already summarised.
- The panel says once, in Bangla and English, that answers are written by AI services that may keep the text, and that it can be switched off. With it off, quick answers only (no model).
- The constitution (rule 7) covers identifiers. We still disclose on the transparency page that health summaries reach the model.

### Out of scope, answered with a fixed reply
- Medicine questions ("Can I stop my pill?") → "Ask your doctor; HappyGut doesn't advise on medicine" (rule 6).
- Diagnosis ("Do I have a stricture?") → refer to a clinician.
- Writing to the diary from chat → after the 15th, with a confirmation step.

### How we measure it (`evals/ASSISTANT.md`)
50 questions, 25 English and 25 Bangla, on Nusrat's and Rafi's simulated diaries, where the right answers are known:
- the right tool and arguments;
- the facts in the answer match the tools;
- refusals for medicine and red flags;
- grounding-check failures;
- which model answered;
- time taken.

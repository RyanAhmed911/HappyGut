# HappyGut against the finals judging criteria (review of 10 Dec 2026)

**Bottom line.** HappyGut is strongest where most teams are weak: personal learning with measured proof (Pattern Finder, story mode, "why was this day worse?", the 3-day food test, LightGBM with SHAP), safety and Bangla. It is weakest exactly where the judges said they will give points: **RAG** and **choosing different AI models for different tasks**. Our architecture document promises both (hybrid RAG with BGE-M3, reranking, pgvector, model routing), but none of it runs: guideline search is keyword-only, and both LLM jobs use the same model with a fallback list. Two days of focused work can close most of that gap honestly: a **task-based model router with measured reasons** and a **small, licensed, evaluated hybrid RAG**, both visible in the app and on `/about`. Everything else on this page is smaller.

Score estimates below are this reviewer's judgement against the band descriptions, not a prediction of what judges will give.

## 1. Scorecard

| Criterion (weight) | What we can show today | Gaps a judge will notice | Estimate now | After the plan |
|---|---|---|---|---|
| **1. Innovation** (20%) | Personal food-trigger learning from a messy diary (day totals, one-dish triggers, habits weighed together); story mode against a hidden truth; a planned food test that clears 70% of false diary links; a deterministic verdict engine with the LLM kept to perception and explanation | Judges may read the core as "statistics, not AI". The generative AI is a thin layer | 13–15 | 15–17 |
| **2. Technical execution** (20%) | LangGraph meal-check graph; Gemini vision + text perception; explanation with a citation guard; fallback chains and model auto-resolution; Presidio PII scrub; red-flag sentinel; Bayesian dose model; LightGBM + SHAP; 4 MCP servers; n8n; Langfuse; about 290 automated tests (engine 128, API 125, MCP 24, web 15); reproducible evaluations | **No RAG** (keyword search over 25 Rule Cards). **No model-selection logic** (same model for both jobs). BGE-M3 vectors for 302 dish names exist (GPU job G3) but nothing uses them. Diary storage is in memory | 11–13 | 15–17 |
| **3. Business model + global readiness** (20%) | Clinic licence, patient-support programmes, freemium (draft); Bangladesh + diaspora beachhead; cuisines and languages are data | No prices, no validated demand (interviews, letters), market figures marked "verify" | 9–11 | 11–14 |
| **4. Real-world impact + ethical AI** (20%) | Graded verdicts, never "safe"; red flags stop advice; no medicine advice; PII scrubbed before cloud calls; simulated data labelled; red-flag results by language | No real users yet; no clinician review; no published model/data card; bias results only for red flags; no explicit alignment with Bangladesh's 2025 data-protection ordinance or WHO guidance | 12–14 | 14–16 |
| **5. Scalability + NRB collaboration** (10%) | Docker, Render + Vercel, Supabase migrations tested in CI, modular knowledge | In-memory store; **no NRB or international collaborator listed** ("none" in the one-page summary); no standards alignment shown | 4–5 | 6–8 |
| **6. Presentation** (10%) | A strong story now: messy diary → pattern appears → why that day → how to check it | The AI pipeline must be explained in one picture, with *why each model* | 6–8 | 8–9 |

## 2. The AI gap in detail

Criterion 2 names "model selection logic" and "integration of AI technologies (LLMs, ML, RAG, multimodal systems)". What a judge will look for, and what we have:

| They look for | We have | Verdict |
|---|---|---|
| LLMs | Gemini Flash-Lite / Flash, Groq gpt-oss-120b, structured outputs (Pydantic AI) | ✅ |
| ML | Bayesian N-of-1 Pattern Finder, per-person ridge dose model, LightGBM + SHAP | ✅ strong |
| RAG | Rule Cards picked by the engine; keyword search in the guidelines MCP | ❌ not retrieval in the usual sense |
| Multimodal | Photo → dishes (Gemini vision) | ✅ one modality; voice is not built |
| Model selection | Same model for perception and explanation, plus a fallback order | ❌ a fallback list is not selection |
| Explainability of the AI core | SHAP drivers, pattern cards, day explanations, citations | ✅ strong |

## 3. What to add, in order

### A. Task-based model router (highest value per hour; ~1 day; stream A)

Replace the two fixed model lists with one small router that picks a model per task, logs **which model and why**, and escalates when the first answer is weak. This is the standard cost/quality pattern: FrugalGPT queries a cheap model first and escalates only when needed (a cascade), and RouteLLM routes each query to a strong or weak model ([FrugalGPT, Chen, Zaharia & Zou](https://arxiv.org/pdf/2305.05176); [RouteLLM, Ong et al. 2024](https://arxiv.org/html/2406.18665v2)).

| Task | First choice | Escalate to | Why (to measure, not assume) |
|---|---|---|---|
| Photo → dishes | Gemini Flash (vision) | Flash → second vision model if confidence < 0.6 or no dish resolves | Only vision models can do it; low confidence is cheap to detect |
| Typed meal → dishes | Fast small model (Flash-Lite) | Gemini Flash when a name doesn't resolve | Most typed meals are easy; unknown names need more |
| Explanation, one dish | Flash-Lite | gpt-oss-120b / Flash if the citation guard fails | Cheap and fast for the common case |
| Explanation, several dishes or personal evidence | Stronger model first | Template explanation (already built) | More reasoning needed; guard pass rate decides |
| Bangla output | The model that scores best on our Bangla set | — | Decide from a measured table, not reputation |
| Bangla **voice** (new, optional) | Gemini audio | — | Whisper large-v3 is reported at very high word error on Bengali out of the box (78.8% for turbo before fine-tuning, [mozilla-ai](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn)); Gemini is reported far better, though that comparison is a vendor's ([ElevenLabs](https://elevenlabs.io/speech-to-text/bengali)). Measure on 20 clips first |
| Query embeddings for RAG (B) | gemini-embedding-001 | Keyword (BM25) only | Free on AI Studio, ~1,000 requests/day per forum reports ([Google](https://developers.googleblog.com/gemini-embedding-available-gemini-api/); [limits thread](https://discuss.ai.google.dev/t/gemini-embedding-free-tier-documentation/112553)); cache queries |
| Red flags | Deterministic sentinel (stays first) | — | Never hand safety to a probabilistic model |

**What judges see:** on every verdict, a folded "How this answer was made" panel: model per step, why it was chosen, escalations, time per step (from the trace we already keep). On `/about`, a routing table with measured numbers.

**How to measure (Zarin, ~half a day):** 60 typed meals (30 English, 30 Bangla, from our 109 dishes and their aliases) + photos only if licensed. Per model: dishes recognised (top-1), guard pass rate, median latency. The router's choices then cite this table.

**Risk:** free-tier limits. Several blogs say Groq's free tier shrinks in mid-December 2026 and that some Llama models left it in August ([summary](https://www.activepieces.com/blog/groq-free-tier-daily-request-limits-2026-guide)); this is unconfirmed, so check the Groq console. Keep Gemini as the demo path, keep the template explanation as the last fallback, and show the fallback working.

### B. Small, licensed, evaluated hybrid RAG (~1–1.5 days; streams A + B)

**Corpus (Tajvi):** start with the **7 CC BY 4.0 papers our Rule Cards already cite** (licences recorded in each card), plus more CC BY / CC0 IBD-diet papers found through Europe PMC (licence filtering is built into its search; record each in `docs/03-data.md` first, project rule 8). **Not** ESPEN or IOIBD full text: their licences are unclear ([ESPEN 2023, PubMed 36739756](https://pubmed.ncbi.nlm.nih.gov/36739756/)); keep those as Rule Cards with citations, as now.

**Pipeline:**
1. Split each paper by section into ~300-word chunks, each with a one-line context header ("From Morton 2020, Nutrients, Results: diet and symptoms in UK IBD patients"). Contextual retrieval lowered top-20 retrieval failures by 49% in Anthropic's tests, combining contextual embeddings and BM25 ([Anthropic](https://www.anthropic.com/engineering/contextual-retrieval)). GPU job G1 already exists for these headers.
2. Embed chunks offline with gemini-embedding-001 (same model as the queries) and keep a BM25 index; fuse with reciprocal rank fusion; top 5.
3. Use it in three places:
   - the meal-check explanation gets 1–2 passages per component, cited by DOI (the guard already checks that cited IDs are in the packet);
   - the guidelines MCP gets semantic search;
   - the assistant (C), if built.
4. If no passage scores above a threshold, say "Not sure" (Constitution rule 3).

**Measure (Zarin):** 40 questions (EN + BN) with the passage that answers each. Report:
- recall@5 and MRR for BM25 alone, embeddings alone, hybrid, and hybrid + headers (the "RAG ablation" already in roadmap step 4);
- faithfulness: share of explanation sentences supported by a cited passage, judged by an LLM and spot-checked by a person ([Ragas](https://arxiv.org/pdf/2309.15217)).

**Be honest about scale:** the corpus is small. Anthropic notes that under ~200k tokens one could put everything in the prompt; we retrieve anyway to cite exact passages and to scale as the corpus grows. Medical RAG helps on benchmarks (up to +18% accuracy across six LLMs in MedRAG, [Xiong et al. 2024](https://arxiv.org/abs/2402.13178)), but an expert review found that only 22% of top-16 retrieved passages were relevant ([arXiv 2511.06738](https://arxiv.org/pdf/2511.06738)). That is why we measure retrieval and say "Not sure" rather than trusting it.

### C. "Ask HappyGut": a grounded assistant (optional, ~1 day; only if A and B are done by 12 Dec)

A Bangla/English question box that **routes** each question to tools instead of answering from the model's memory:
- "Why was yesterday bad?" → the day explanation (F6);
- "Can I have haleem tonight?" → the engine's verdict (the LLM never decides);
- "What do studies say about onion in Crohn's?" → RAG with citations;
- "How do I check if fat bothers me?" → the food test (F7).

The red-flag sentinel runs first, and the guard runs after: no medicine advice, no "safe", every claim cited, "Not sure" otherwise. This puts RAG, tool use and routing into one demo moment. **Risk:** open questions are the hardest place to keep safe. Cut it before cutting A or B.

### D. Ethical AI, made visible (~half a day; stream D with A)

- **AI transparency page** (`/about`): every model, what it does, what data it receives (scrubbed text, food photos), provider, free-tier data terms, measured accuracy, known limits. Map our safeguards to WHO's 2024 guidance on large multimodal models in health ([WHO](https://www.who.int/news/item/18-01-2024-who-releases-ai-ethics-and-governance-guidance-for-large-multi-modal-models)).
- **Bangladesh's Personal Data Protection Ordinance 2025** (gazetted November 2025, amended February 2026: [Daily Star](https://www.thedailystar.net/tech-startup/news/bangladeshs-personal-data-protection-ordinance-2025-key-takeaways-4015401); [TBS](https://www.tbsnews.net/node/1281356)): show data minimisation, consent and data-subject rights (an "export my data" and a "delete my data" button). Have someone check the gazette text before quoting it.
- **Bias slices beyond red flags:** dish recognition and verdict agreement by language (Bangla vs English) from the router benchmark in A.

### E. Scalability + NRB (~people work; stream D)

- **NRB / international collaborator with a defined role.** The criterion names it, and the participants guide gives credit for it (`portal/guide-checklist.md`). A Bangladeshi gastroenterologist, dietitian or data scientist abroad, reviewing the food test protocol or the evaluation, listed by name and role. This is worth more points than any feature in this section.
- Say what scales, and show it: stateless API, model router with quotas and fallbacks, cuisines and languages as data. Name the next step (Postgres storage via the tested Supabase migrations) instead of claiming it.
- Standards (optional): a FHIR export of the doctor's report would show "alignment with international standards". Only claim what is built.

### F. Business (~stream D, no code)

Put numbers on the existing model: a price in BDT per clinic per month and for the patient tier, the clinic count in Dhaka you target first, and **any validation**: the clinician call, 5 usability testers, a letter of interest. Verify the market figures already in `01-strategy.md` §6 before quoting them.

## 4. Plan for 10–14 Dec

| Day | Stream A (Raiyan) | B (Tajvi) | C (Zarin) | D (Nusayba) |
|---|---|---|---|---|
| 10 Dec | Merge F1–F7 into `main`; then router (A) + trace panel | Find and record CC BY papers; chunk the 7 we have | Live link (team plan, 11 Dec) comes first; then the 60-meal router benchmark | Ask NRB contacts; transparency page copy |
| 11 Dec | RAG (B) in the explanation and the MCP | Context headers; Bangla check of new strings | Router + RAG numbers (recall@5, MRR, faithfulness) | PDPO / WHO mapping; business numbers |
| 12 Dec | Assistant (C) only if A and B are merged; else voice or polish | Bangla pass | Redeploy; numbers into `/about` and the deck | Slides: one AI pipeline picture with *why each model* |
| 13–14 Dec | Fixes, rehearsals, freeze | | | |

## 5. Don't

- Don't claim GraphRAG, Neo4j, pgvector, federated learning or a research layer: none run. `02-architecture.md` still describes them as the target.
- Don't call the fallback list "intelligent routing" until the router chooses by task and logs why.
- Don't quote the ESPEN or IOIBD text in RAG until a licence allows it.
- Don't let any model decide a verdict or a red flag. Keeping them deterministic is our strongest safety argument; say so on stage.

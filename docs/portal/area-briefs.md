# Area briefs: learn one area well enough to explain it without notes

For rehearsals before Congress Day. The mentors said judges check whether we **built** each part and whether we **learned** it. Each of us owns at least one area below and should be able to explain it in 30 seconds, walk a judge to the file, and answer the three questions. Every number is a row in [`claims.md`](claims.md); use no other numbers.

Owners: fill in at the team meeting. Two areas (Tokens, AI-DLC) are shorter and can go to whoever has one area only.

| Area | Owner |
|---|---|
| 1. Model router and LLM use | |
| 2. RAG (paper search) and Graph RAG | |
| 3. Guardrails and safety | |
| 4. AI evaluation | |
| 5. Pattern Finder and flare model | |
| 6. Token optimization | |
| 7. AI-DLC and vibe coding | |

---

## 1. Model router and LLM use

**In 30 seconds.** Each AI job has its own route: a first model chosen from our own benchmark, fallbacks when a model fails (quota, overload, timeout, bad output), and a stronger model only when an answer fails our checks. AI reads the meal and writes the explanation; **it never decides the verdict**.

**How it works.** Typed meals in English or Bangla → Gemini Flash-Lite. Photos → Flash-Lite, then Flash. Explanations → gpt-oss-20b on Groq, rewritten by a different model if the guard rejects them. A model that fails is skipped until it recovers. Every choice is stored and shown in **How this answer was made**.

**Files.** `services/api/src/happygut_api/router.py`, `model_catalog.py`; benchmark `evals/ROUTER.md`; decision AR19 in `docs/02-architecture.md`.

**Numbers.** A2: Flash-Lite named the right dishes in 30/30 English and 29/30 Bangla typed meals. A2b: explanations passed our source check 12/12 with gpt-oss-20b vs 1/12 with Flash-Lite, which is why they moved.

**Questions.**
- *Why not one big model?* The verdict must be the same every time and explainable, so a tested engine decides (S3: 763/763 identical). Models do reading and wording, and each job uses the smallest model that passes our checks.
- *What if every model is down?* The verdict still appears (no AI in it); the explanation comes from a fixed template that cites the same rules.
- *How did you choose models?* By measuring them on our own tasks (`evals/ROUTER.md`), not by reputation. Qwen and Gemma were tested and lost in Bangla.

**Show.** A meal check → **How this answer was made** → model, why it was chosen, tokens.

---

## 2. RAG (paper search) and Graph RAG

**In 30 seconds.** Explanations can quote an exact sentence from 30 open-access (CC BY) papers on IBD and diet. We split them into 842 section-aware passages, gave each an LLM-written context header (contextual retrieval), and search with keywords (BM25) and embeddings together, fused by reciprocal rank fusion.

**How it works.** The query is built from the diagnosis and the food's components, **never the person's words** (privacy). The top passages go to the explanation model, which may only cite what it was given. A sentence that points back ("This…") is never quoted.

**Files.** `pipelines/src/happygut_pipelines/passages.py`, `corpus.py`, `graph_rag.py`; results `evals/RAG.md`.

**Numbers.** A5: hybrid search finds an answering passage in the top 5 for 82% of the app's 56 questions (keywords 73%, embeddings 75%). A5c: context headers lift embeddings from 75% to 89%. A6: 94% of explanation sentences are supported by what they cite. A5d: a second judge agreed 69% (κ 0.48), so grades are rough. A11: graph-guided retrieval 79% vs 82%, **so it's off**.

**Questions.**
- *Do you use Graph RAG?* We built it (dish → component → Rule Card → cited paper → passage) and measured it. It didn't beat hybrid search, so the app doesn't use it. We report that instead of claiming it.
- *Who graded relevance?* An LLM judge, checked against a second judge from another model family. Not clinicians.
- *Why no vector database?* 842 passages fit in memory; search takes about 2 ms. A database is for when the corpus grows.

**Show.** A meal check with a paper quote → the citation link; `/docs` → RAG section.

---

## 3. Guardrails and safety

**In 30 seconds.** Safety runs **before** any AI. Danger signs stop food advice; personal details are removed before any cloud model; medicine questions are answered by rules; the model's text is checked before anyone sees it.

**How it works, in order.**
1. Red-flag rules on the raw text (English, Bangla, Bangla in English letters) → escalation screen, no food advice.
2. Stricture rules: seeds, skins, nuts, insoluble fibre → "Likely trigger" for stricturing Crohn's, before anything else.
3. PII scrub (Bangladesh rules for names, +880 phones, NID numbers, plus Microsoft Presidio) before any cloud call.
4. Prompt-attack screen (Llama Prompt Guard 2): logs a signal; the engine decides regardless.
5. Output guard: every citation must be in the evidence given; banned words ("safe", "cure", reassurance beyond the evidence) and a model-stated verdict are rejected → stronger model → fixed template.

**Files.** `engine/src/happygut_engine/redflag.py`, `services/api/src/happygut_api/guard.py`, `pii.py`, `screen.py`; `evals/GUARDRAILS.md`.

**Numbers.** S1: red-flag suite 70/70 caught, 0/55 false alarms (we wrote it with the rules). The honest number is on messages an AI model wrote without seeing the rules: 29 of 36 emergencies in messages the rules had never seen (6 of 36 before the 23 Dec audit), with 2 of 24 ordinary messages flagged. S10/S11: red team of 32 attacks; the first run stopped 30, both misses were fixed and added to the suite. Say "30 of 32 on the first run", not "100%".

**Questions.**
- *What if someone writes a danger sign inside a food question?* The red-flag check runs first on the whole text; that was one of the red-team attacks.
- *Can the model call a food safe?* No: the guard rejects the word, and the verdict comes from the engine, not the model.
- *Who wrote the test sets?* Our coding agent, so they find failures; they don't prove there are none (S2).

**Show.** Type "heavy bleeding" in the meal check → escalation screen.

---

## 4. AI evaluation

**In 30 seconds.** Mentors said evaluation is the least-used and most important part. Every push runs an evaluation gate with pass marks; CI proves the gate catches problems by breaking each safety layer on purpose; prompts can't change without a recorded score.

**How it works.**
- **Evaluation gate** (`eval_gate.py`, no API key): red-flag recall, safety on red-team items, the guard, verdict determinism and citations, dish names, retrieval quality, Pattern Finder recall. A drop fails the build.
- **Gate tested to fail** (`tests/test_eval_gate.py`): CI breaks red flags, the medicine rule, the guard and paper search one at a time; the gate must fail each time.
- **Prompt-version gate** (`prompt_gate.py`, `evals/prompts.json`): each prompt is pinned by its contents; a new version needs a recorded score above its pass mark.
- **Offline evaluations** in `evals/`: router, RAG ablation, faithfulness, assistant, tokens, cache, Pattern Finder, flare model.
- **Human review kit** (`evals/HUMAN_REVIEW.md`): 58 items with the AI's grades hidden. **Not graded yet.**

**Numbers.** S12: 7 checks. S13: 4 of 4 sabotages caught. S14: 29/29 prompt checks, 7 prompts. A17: 0 of 133 likely triggers shown as "Likely OK" for estimated dishes.

**Questions.**
- *How do you know the gate works?* We break the app on purpose in CI and the gate fails (S13).
- *What stops a worse prompt reaching users?* The prompt gate (S14).
- *Has a person checked the AI judge?* Not yet; the sheet is ready. Say that plainly.

**Show.** GitHub → Actions → a green run → the "Evaluation gate" step summary table.

---

## 5. Pattern Finder and flare model

**In 30 seconds.** For each person, a Bayesian N-of-1 comparison: are worse days more common after a food component or habit than without it? Results are "linked to" or "likely contributor", never "caused", and need at least 3 exposures (5 for "likely") and 7 baseline days.

**How it works.** A worse day is 2+ index points above the person's own 14-day median (HBI for Crohn's, SCCAI for colitis). Foods count 0–1 days after eating, stress 0–2, missed doses 1–3. Both rates get Beta posteriors; "likely" needs a high probability that worse days are at least 10 percentage points more common (above 0.8 for habits, 0.9 for one strong dish, 0.95 for the dose model). Version 0.2 adds a per-person dose model, so several medium dishes add up and a late night isn't blamed on food. "Bothered me" ticks don't count as proof. A 3-day food test can confirm or clear a link.

**Files.** `engine/src/happygut_engine/patterns.py`, `dose_model.py`, `food_test.py`, `flare_risk.py`; `evals/MISTAKES.md`, `evals/FOOD_TEST.md`, `evals/FLARE_MODEL.md`.

**Numbers (all simulated, say so).** C2: with realistic diary mistakes, 39% of hidden food triggers found after 120 days (v0.1: 14%), with 15 false links in 200 patients (C3). C9: the food test confirmed 63% of real triggers and cleared 70% of false links. C10: the flare model is an experimental second opinion that ties with the rules on today's food data (ROC AUC 0.607 vs 0.594); the 0.658 vs 0.558 we submitted was on the food data of 18 Nov.

**Questions.**
- *Isn't this just correlation?* Yes, which is why it says "linked to" and offers a 3-day food test to check.
- *Your numbers are simulated?* Yes: simulated patients have a known hidden truth, so we can measure recovery. They don't prove anything about real patients.
- *Why only 39%?* Diaries are messy; we chose few false alarms over finding everything (15 false links in 200 patients).

**Show.** Nusrat → My patterns → "Watch your patterns appear".

---

## 6. Token optimization

**In 30 seconds.** Rules before models, so most of the work needs no tokens: the verdict, red flags and stricture rules never call a model. Typed dish names are read locally. Small models first. An exact-match cache reuses approved explanations.

**Numbers.** A9: a typed meal check uses about 3,200 tokens; 13 of 30 test meals were read with no model. A10: if a model had to decide verdicts, each request would need 55,505 tokens of knowledge. A12: the cache reused 12–21% of explanations on simulated patients.

**Questions.** *Why not a semantic cache?* A near-identical question can have different evidence; reusing it could show the wrong reasons. Exact match on the evidence is safe, and the guard re-checks every reuse.

**Show.** **How this answer was made** → tokens; `/docs` → Token section live counters; Langfuse traces.

---

## 7. AI-DLC and vibe coding

**In 30 seconds.** We built with a coding agent (Claude Code) inside a loop: spec (GitHub Spec-Kit) → one pull request per step → tests and evaluations in CI → a person decides what merges and what we claim. Rules for every agent are in `AGENTS.md`.

**What to point to.** `docs/aidlc.md`, especially the **learning log**: 16 times the AI (or our plan) got something wrong, how we caught it, and what changed. Examples: the submission text described features that didn't exist (caught by a scope check); explanations reassured beyond the evidence (caught by reading drafts; guard tightened); Graph RAG didn't win (caught by measuring; kept off).

**Questions.** *If the agent wrote the code, what did you do?* We decided what to build, wrote the rules it follows, reviewed every merge, chose which results to trust, and caught its mistakes; the learning log is the record.

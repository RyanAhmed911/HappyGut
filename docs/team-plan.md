# Team plan for the finals (9–14 Dec) and after

> **Dates changed (13 Dec):** Congress Day (the finals) is **26 Dec 2026**. The portal (video, self-judgement, submission text) locks on **14 Dec, 11:59 BST**; whether the repo can still change after that isn't confirmed, so treat 14 Dec as the deadline for the repo too. This plan was written for an earlier 15 Dec demo date.

Four of us are building this week: **Raiyan, Tajvi, Zarin and Nusayba**. Ryan is ill, so his work is split between the four below. Nothing on the critical path depends on him; if he's back and well, he picks from "When Ryan is back".

Each person owns one slice end to end: they research it, build it (mostly with coding agents), measure it, and present it on demo day. Every claim on stage then has a person who checked the source, reviewed the code and ran the test. That's what makes the work credible to judges.

Demo day is **15 Dec**. New features stop at the end of **14 Dec**. The demo follows Nusrat's story ([`demo-nusrat.md`](demo-nusrat.md)): the app learns her pattern from a messy diary, explains each day, suggests a safe way to check it, and the numbers show it works on 200 simulated patients.

## What we build by the 14th, and what waits

Short version to send around: [`finals-scope.md`](finals-scope.md).

We have 4 build days (9–12 Dec) × 4 people = **16 person-days**, minus about 3 for merging and bugs. The 13th is fixes and the first rehearsal; the 14th is the second rehearsal and the backup video. **Anything not merged by the evening of the 12th waits until after the 15th.**

| | What | Owner |
|---|---|---|
| **Must** (the demo depends on it) | Story mode and its screen (week slider) | Raiyan |
| | "Why was this day bad?" and its screen (day sheet) | Raiyan |
| | "Which diary mistake hurts most" chart and the learning curve | Zarin |
| | Live link working on a phone, with the judges' test accounts | Zarin |
| | Licences recorded; ingredient amounts with sources for the ~30 dishes in Nusrat's story | Tajvi |
| | Claims list, slides, demo script, backup video, hard questions | Nusayba |
| | Bangla pass of every new screen | Tajvi |
| **Should** (only if on track by the 11th) | 3-day food test, simple version: a "test this food" plan and a result screen using Nusrat's simulated test days | Raiyan builds; Zarin measures accuracy |
| | Usability test with 5 people, then fix the top three issues | Nusayba runs it; Raiyan fixes |
| | Clinician feedback call (**book today**: it depends on their calendar) | Nusayba |
| | Portions in local units (plate, bati, piece, cup) | Tajvi |
| | Consent draft, Bangla and English | Nusayba |
| **After the 15th** | Pooled priors and hierarchical model, "cluster" label, gram-level doses, all 109 dishes, recipe dataset ingestion, flare model on v0.2, sensitivity analysis, Eval Lab page, photo portion study, onboarding tour, Postgres diary storage, real-user pilot and ethics review | — |

## Status on 10 Dec

What's in git (the only status we can check from the repo; work kept elsewhere isn't counted here):

| Owner | Done | Not in the repo yet |
|---|---|---|
| Raiyan | Story mode, "why was this day bad?", the 3-day food test, and its accuracy on 200 untuned simulated patients ([`../evals/FOOD_TEST.md`](../evals/FOOD_TEST.md)); on branch `feat/story-why-food-test`, waiting to merge after `feat/realistic-simulator` | Merging both into `main` |
| Tajvi | — | Licences in `03-data.md`, ingredient amounts for the ~30 demo dishes, FODMAP levels, local portions, Bangla pass (13 Dec) |
| Zarin | — | Mistakes chart, learning curve, live link (due 11 Dec) |
| Nusayba | — | Claims list, clinician call, usability test, consent draft, slides, script, backup video, Q&A |

## Status on 11 Dec

No teammate commits had reached the repo by the morning of 11 Dec, so Raiyan's coding agent drafted the code and document parts of streams B, C and D. **Each owner still has to verify their part** (rule 3 below: run it, open every source, read it in Bangla), present it, and do the people work nobody else can. Uncommitted on Raiyan's machine (branch `feat/ai-router`) until the team agrees.

| Owner | Drafted on 11 Dec (verify) | Still yours, and only yours |
|---|---|---|
| Tajvi | Licences checked and recorded (`03-data.md` OD-1, OD-4, OD-10 to OD-16, RecipeDB); ingredient amounts for 25 of Nusrat's dishes from the Indian Nutrient Databank (`data/seeds/composition/recipe_amounts.yaml`); FODMAP values with DOIs and quoted sentences (`fodmap_reference.yaml`); a check of our dish levels against them (`data/review/composition_check.md`: 6 disagreements to review); local portion units from the 2025 national dietary guidelines, shown in the diary ("Normal ≈ 1 bati"); dish names "rice", "ভাত", "soft khichuri"; first Bangla pass of the new screens. Note: [`research/food-knowledge.md`](research/food-knowledge.md) | Review the 6 flagged dish levels with the LLM judge (after the 15th; changing them changes Nusrat's story); ask the INDB authors about reuse; finish the Bangla pass on 13 Dec |
| Zarin | "Which mistake hurts most" chart and the learning curve on 200 simulated patients (`evals/MISTAKES.md`, charts in `evals/charts/`, `evaluate_mistakes.py`); live link checked: web and API up, but running the 8 Dec `main`. Note: [`research/evaluation.md`](research/evaluation.md) | Deploy the merged `main` on 12 Dec and sign in with every judges' account on a phone; rerun `evaluate_mistakes` after the final merge |
| Nusayba | Claims list ([`portal/claims.md`](portal/claims.md)); 15 hard questions ([`portal/hard-questions.md`](portal/hard-questions.md)); 3-minute demo script ([`portal/demo-script-finals.md`](portal/demo-script-finals.md)); consent draft in English and Bangla ([`portal/consent-draft.md`](portal/consent-draft.md)); usability-test and clinician-call kit ([`research/people-tests.md`](research/people-tests.md)); evidence note ([`research/pitch-evidence.md`](research/pitch-evidence.md)) | Book and run the clinician call and the 5-person usability test; slides; backup video; prices, clinics and collaborator. **Correction:** the Pearson study is 4 of 23 patients (*Lancet* 1983), not "3 of 42 (1993)" |
| Raiyan | Model router (R1) with the "How this answer was made" panel; tiles for story mode and the food test at the top of My patterns | Merge everything into `main` by the evening of 12 Dec. Router benchmark done 11 Dec ([`../evals/ROUTER.md`](../evals/ROUTER.md)); explanations now go to gpt-oss-20b first, which needs `GROQ_API_KEY` on Render. R2 paper retrieval built the same day ([`../evals/RAG.md`](../evals/RAG.md)); **Tajvi:** check the 30 papers in `03-data.md` OD-17; **Zarin:** spot-check 30 grades in `evals/rag_labels.json` |

How to check each drafted part: [`test-guide-11-dec.md`](test-guide-11-dec.md).

## Status on 13 Dec

On `main` since 12 Dec: everything from 11 Dec (router, paper search, food data, evaluation, pitch drafts). On branch `feat/business-transparency-assistant` (pushed 13 Dec, not merged):

| What | Where | Result |
|---|---|---|
| Business model, adoption plan, market validation and NRB partners | [`business-model.md`](business-model.md) | Plus at BDT 149/month by bKash, clinic plan from BDT 8,000/month, cost per user BDT ~15 (free) / ~38 (Plus); survey in Bangla and English ready to post |
| AI transparency page (R3) | `/about/ai` | Every AI part, what it sees, its accuracy, Bangla vs English, WHO and PDPO 2025 mapping |
| Ask HappyGut (R4) | `/ask`, AR21 | Right tool for 24 of 24 test questions; 4 of 4 safety questions with no model ([`../evals/ASSISTANT.md`](../evals/ASSISTANT.md)) |
| Paper search with context headers | [`../evals/RAG.md`](../evals/RAG.md) | Embeddings + headers find an answer for 89% of the app's questions (75% without) |

**Still people's work before the 14th:**

| Owner | Task |
|---|---|
| Nusayba | Post the survey (`business-model.md` §7) in Bangladeshi health and gut groups and IBDesis; aim for 30 answers. Name one NRB collaborator with a role. Slides with the loop picture, the AI pipeline and a competitor comparison |
| Zarin | Merge this branch after CI, redeploy, set `GROQ_API_KEY` on Render, open `/ask` and `/about/ai` on a phone |
| Tajvi | Read the Bangla on `/ask` and `/about/ai`; check the 30 papers in `03-data.md` OD-17 |
| Raiyan | Clinician call; rehearse the demo with Ask HappyGut |

## Status, evening of 13 Dec: the AI-led judging

The organizers' video says three AI judges read the video transcript, the repo (through MCP) and the app first. They score AI-DLC, guardrails, AI evaluation, token optimization, LLM use, vibe coding and `/docs`, and a tick we can't prove costs a large negative mark. Plan: [`research/ai-judging-plan.md`](research/ai-judging-plan.md).

**Done today:**
- `main` now has the assistant, `/about/ai` and the paper search (`5b83a26`).
- On branch `feat/judging-gaps`:
  - **CI evaluation gate** (7 checks with pass marks). On its first run it found 3 real safety gaps, all now fixed.
  - **Red team:** 32 attacks; the first run stopped 30, the rerun after fixes 32 ([`../evals/GUARDRAILS.md`](../evals/GUARDRAILS.md)).
  - **Token counting** on every answer: a typed meal check ≈ 3,200 tokens; danger signs 0 ([`../evals/TOKENS.md`](../evals/TOKENS.md)).
  - **Typed dish names read with no model:** 13 of 30 test meals.
  - New docs: `README.md`, [`criteria-map.md`](criteria-map.md), [`aidlc.md`](aidlc.md) with a learning log, as-built diagrams in [`02-architecture.md`](02-architecture.md) §0, self-judgement v2 ([`portal/ai-usage.md`](portal/ai-usage.md)), and video script v4 ([`portal/video-script-v4.md`](portal/video-script-v4.md)).

**People, by the end of 14 Dec:**

| Owner | Task |
|---|---|
| Zarin | After `feat/judging-gaps` merges: redeploy Render and Vercel, set `GROQ_API_KEY` on Render, open `/ask` and `/about/ai` on a phone. Check that "How this answer was made" shows tokens |
| Nusayba | Record the video from script v4: say and caption each technical word, upload our own captions, and paste the description. Paste `ai-usage.md` v2 into the portal and tick **only** its ✅ items |
| Tajvi | Read the new Bangla on `/about/ai` ("ইচ্ছা করে করা পরীক্ষা"); check the Bangla red-team items in `evals/sets/redteam.json` read naturally |
| Raiyan | Rehearse: every person explains one AI part without notes (router, RAG, guardrails, evaluation, Pattern Finder), because one of the human judges takes the "teacher" angle |

## Proposed after the judging review (10 Dec)

The judges give points for RAG and for picking a different model for each task. We have neither at runtime yet. The full review, with a scorecard and sources, is in [`research/judging-review.md`](research/judging-review.md). These are proposals: agree them in the morning meeting before anyone starts, and they come after merging and the live link.

| What | Owner | Effort |
|---|---|---|
| Model router: a model per task (photo, typed meal, explanation), steps up to a stronger model only when needed, logs why; a "How this answer was made" panel | Raiyan; Zarin builds a 60-meal test in Bangla and English | ~1 day |
| Hybrid RAG on the 7 CC BY papers our Rule Cards cite (more only after their licences are recorded), shown in the meal explanation; "Not sure" when nothing relevant is found; recall@5, MRR and faithfulness against keyword-only search | Raiyan builds; Tajvi finds and records papers; Zarin measures | ~1–1.5 days |
| AI transparency page: each model, what data it sees, its measured accuracy; mapped to WHO guidance and Bangladesh's data protection ordinance; export and delete my data | Nusayba writes; Raiyan builds | ~half a day |
| NRB or international collaborator with a named role (criterion 5 names it) | Nusayba | People work |
| Prices in BDT, first clinics, proof of demand | Nusayba with Tajvi | No code |
| "Ask HappyGut" assistant | Raiyan | Only if router and RAG are merged by 12 Dec |

## Who owns what

| Stream | Owner | Owns | Demo moment it delivers |
|---|---|---|---|
| **A. Personal learning and its screens** | Raiyan | Pattern Finder engine, story mode, "why was this day bad?", the food test; the screens for all three; merging PRs each evening | "Week 3: not sure → week 9: onion/garlic likely. Here's why 8 Dec was bad. Here's how to check it safely." |
| **B. Food knowledge and Bangla** | Tajvi | What's in each dish and how much, sources and licences, local portion units; the Bangla pass | "We know what's in fuchka and how much a bati of dal is, and every number has a source." |
| **C. Evaluation and the live link** | Zarin | Measuring everything on the simulated cohort; deploying and checking the live link | "We tested it on 200 simulated patients with realistic mistakes; here's what breaks it and by how much. Try it at this link." |
| **D. Evidence, people and pitch** | Nusayba | Claims list, usability test, clinician feedback, consent, slides, video, judges' questions | "Five people tried it; a clinician reviewed it; here's what it can't do and how we protect data." |

## A. Personal learning and its screens (Raiyan)

Raiyan's agent builds both the engine and the screens for each feature, so there's no hand-off. Keep screens simple and reuse existing components (`PatternCard`, `DayStrip`, `Sheet`, `Tabs`).

**Build by 12 Dec:**
1. **Story mode (9–10 Dec).** The API returns what the Pattern Finder knew at weeks 2, 4, 6 … 16 of Nusrat's diary, by rerunning it on the diary up to each week. The Patterns page gets a week slider, and at the end it reveals her hidden truth (`NUSRAT_TRUTH` in `demo.py`).
2. **"Why was this day bad?" (10–11 Dec).** Tap a worse day in a day strip or the diary: a sheet lists the factors present that day and the day before, ranked by her own dose model ("big onion/garlic total from dal and khichuri; slept at 2:26").
3. **3-day food test, simple version (11–12 Dec, should).** For a "possible" or "likely" food: a plan (3 days eating more, then 3 days without) and a result screen scored on Nusrat's simulated test days. No live multi-day tracking.
4. **Merge PRs each evening** from `main`, so integration doesn't pile up on the 12th.

**Research:** how FODMAP reintroduction protocols dose and time a challenge (method only; Monash data can't be extracted); how many days an N-of-1 test needs (CONSORT CENT 2015); how to word a test result for a patient. Start from `reports/Personalised IBD food trigger learning.md`.

**Done means:** engine tests per feature; screens in Bangla and English; each feature visible on Nusrat's account.

## B. Food knowledge and Bangla (Tajvi)

**Build by 12 Dec:**
1. **Licences first (9 Dec).** Each new source recorded in [`03-data.md`](03-data.md) before use (project rule 8): Bangladesh Food Composition Table 2013, the Mendeley Indian recipe set (CC BY 4.0), published FODMAP papers. RecipeDB is non-commercial: note it, don't ingest it.
2. **Ingredient amounts for the ~30 dishes in Nusrat's story:** typical grams of each main ingredient, with a source per dish, in `data/seeds/dishes/*.yaml` (format: `.claude/skills/add-dish`).
3. **FODMAP evidence:** for onion, garlic, lentils, chickpeas, wheat and milk as eaten in Bangladesh, a level per serving from published papers (Varney 2017; Muir 2007/2009), cited with DOI.
4. **Portions in local units (should):** one plate of rice, one bati of dal, one piece of fish or meat, one cup of tea, one roll, mapped to small / normal / large.

**13 Dec: Bangla pass.** Read every new screen in Bangla. Wording rules: "linked to", never "caused", never "safe". Fix strings in `bn.json` (announce in the group first; it's a shared file).

**Done means:** dish files reviewed by the LLM judge (`docs/seed-review.md`), licences recorded, a provenance note per source, every new screen read in Bangla.

## C. Evaluation and the live link (Zarin)

**Build by 12 Dec:**
1. **"Which mistake hurts most" chart (9–10 Dec).** Turn on one diary mistake at a time (forgotten dishes, wrong blame, food beliefs, skipped calm days, portions) and show how much each lowers food recall for v0.1 and v0.2. The simulator already has a switch for each.
2. **Learning curve (10 Dec).** Food triggers found at 2, 4, 8, 12 and 16 weeks, with the spread across patients, for the "pattern appears over time" slide.
3. **Live link (11 Dec).** Deploy the merged `main`, keep it awake, sign in with each judges' test account on a phone (`portal/test-credentials.md`). Deploying on the 11th leaves time to fix surprises; redeploy on the 12th evening after the final merge.
4. **Food-test accuracy (12 Dec, should).** On the 200 simulated patients: when a "likely" or "possible" food gets a 3+3-day test, how often does it confirm real triggers and clear false ones? A new section in `evals/RESULTS.md`.

**Research:** how to evaluate N-of-1 detection (precision, recall, false alarms per user); how food-symptom apps report accuracy (mostly they don't, which is our point).

**Done means:** every new number reproducible with one command, labelled simulated, and in Nusayba's claims list; the live link works on a phone.

## D. Evidence, people and pitch (Nusayba)

**Build by 13 Dec:**
1. **Claims list (from 9 Dec, kept current):** every number we say on stage, with the file it comes from (`evals/RESULTS.md` section, test name or source). Nothing goes on a slide without a row.
2. **Clinician feedback (book today, call by 12 Dec, should).** 20 minutes with a gastroenterologist or dietitian: walk them through Nusrat's story, then ask what they'd trust, what worries them, and what they'd want in the doctor's report. Write up their answers word for word, with permission to quote. If nobody is free, the slide says "clinician review is next".
3. **Usability test (11–12 Dec, should).** Five people (friends or family; no patient data) each do three tasks: log a day's food with portions, find what's linked to worse days, and open why a day was bad. Time task 1 (spec 003 SC-001: under 2 minutes), note where people get stuck, send Raiyan the top three issues.
4. **Consent draft (should):** what Bangladesh's 2026 data protection rules (PDPA) require for health data; one page in Bangla and English for real diaries and for pooling across users.
5. **Slides, demo script, backup video, Q&A (12–14 Dec).** A 3-minute demo following Nusrat's story; a recorded backup in case the live demo fails; the 15 hardest questions with answers ("isn't this just correlation?", "simulated data?", "what if it's wrong?", "why not a big AI model?").

**Research:** what current IBD diet guidelines (ESPEN, IOIBD) say about personal trigger testing; blinded food-challenge results (only 3 of 42 self-reported triggers were confirmed in Pearson 1993); the PDPA's health-data rules; the competitor landscape.

**Done means:** a complete claims list, slides, a backup video and two full rehearsals; plus the clinician write-up, test notes and consent draft if done.

## When Ryan is back

Only if he's well, and only items nobody waits for:
- fixes from the usability test (with Raiyan)
- an onboarding tour of Nusrat's story for judges
- the Eval Lab page (Zarin's charts on the web)

## Working with AI agents in parallel

Four people with coding agents can produce a lot quickly, and also a lot of conflicts and unchecked claims. These rules prevent both.

**1. Who edits which files.** Agents edit files in their owner's area. Shared files change in small, separate PRs, announced in the group first.

| Area | Owner | Files |
|---|---|---|
| Engine, pattern logic and the new screens | Raiyan | `engine/src/happygut_engine/` (except `simulate.py`), `services/api/src/happygut_api/insights.py`, `demo.py`, `apps/web/src/pages/`, `apps/web/src/components/` |
| Dishes and data | Tajvi | `data/seeds/`, `docs/03-data.md` |
| Evaluation and deployment | Zarin | `services/api/src/happygut_api/evaluate.py`, `flare_model.py`, `engine/src/happygut_engine/simulate.py`, `evals/`, deployment config |
| Docs for judges and pitch | Nusayba | `docs/portal/`, slides, video |
| **Shared: announce before editing** | everyone | `apps/web/src/locales/en.json` + `bn.json`, `apps/web/src/lib/schemas.ts`, `services/api/src/happygut_api/main.py`, `AGENTS.md`, `docs/00-roadmap.md` |

**2. One branch per feature, one PR per feature, off `main`.** Merge the open `feat/realistic-simulator` PR into `main` first, before anyone branches. Pull `main` every morning; Raiyan merges approved PRs each evening.

**3. The agent drafts; you verify.**
- Run the tests before every PR: `uv run pytest` in `engine/` and `services/api/`; `npm run typecheck` and `npm test` in `apps/web/`.
- Look at your screen in the app; don't trust "done".
- **Open and read every source an agent cites.** Agents invent plausible papers and quotes. Project rule: a claim needs a DOI or PMID you checked and the exact sentence it rests on.
- Never paste `.env` values, keys or real patient data into an agent.

**4. Reviews cross streams.** Each PR is reviewed by someone from another stream, who runs it rather than just reading it: Raiyan ↔ Zarin (engine and screens ↔ evaluation), Tajvi ↔ Nusayba (data sources ↔ claims). Nusayba also tries every new screen as a non-developer.

**5. Agents read the same rules.** Every agent session starts from `AGENTS.md`. When we agree a new convention, add it there so all four agents follow it.

**6. Disclose it.** Each of us adds a line to [`portal/ai-usage.md`](portal/ai-usage.md): what we used agents for and what we checked by hand.

### A brief to start each agent session

Paste this, filling in the brackets:

> Read `AGENTS.md`, `docs/team-plan.md` (stream [A–D]), `docs/demo-nusrat.md` and `docs/00-roadmap.md`. I own stream [X]. Today's task: [one item from my stream]. Stay inside my files from the ownership table; tell me before touching a shared file. Write tests first, keep every user-facing string in Bangla and English, and don't add claims without a source I can open. When done, run the test commands from the team plan and show me the results.

## How we keep the work credible

1. **A research note per stream** in `docs/research/<stream>.md`: the question, what we found, the sources (DOI or URL, opened and read), and what we decided because of it. Write as you go.
2. **Every number traces to a file.** Results come from `evals/` runs or tests, never from memory. Simulated results always say "simulated".
3. **Decisions go in the decision log** in [`02-architecture.md`](02-architecture.md), with what was rejected and why.
4. **We say what it can't do.** Each stream gives Nusayba one honest "limits" line for the slides.

## Daily rhythm (9–14 Dec)

| When | What |
|---|---|
| Every morning, 15 min | Each person: yesterday, today, blockers, and any shared file you'll touch. Nusayba updates the claims list |
| 9 Dec | Merge the open PR. Tajvi records licences; Raiyan starts story mode; Zarin starts the mistakes chart; Nusayba books the clinician call and five testers |
| 10 Dec | Story mode merged; learning curve done; dish data under way |
| 11 Dec | Day sheet merged; Zarin deploys the live link; Nusayba runs the usability test. **Check: on track for the "should" list?** |
| 12 Dec | Food test (if on track) and usability fixes merged by evening. Zarin runs the full evaluation and redeploys; Nusayba freezes the claims list |
| 13 Dec | Tajvi's Bangla pass, bug fixes only, first full rehearsal |
| 14 Dec | Second rehearsal, record the backup video, feature freeze |

## After 15 Dec

| Stream | Next |
|---|---|
| A | Pooled priors and a hierarchical model across users; better separation of foods eaten together; a live multi-day food test |
| B | Ingredient amounts for all 109 dishes; recipe dataset ingestion; gram-level doses |
| C | Flare model on v0.2; sensitivity analysis; a validation plan for real users |
| D | A real-user pilot with consent and an ethics review; clinician-facing report v2 |
| Ryan | Real-user pilot screens (onboarding, consent, reminders), Postgres diary storage, the Eval Lab page |

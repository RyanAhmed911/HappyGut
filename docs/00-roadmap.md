# HappyGut Roadmap: from plan to finals

> Living document. Tick steps off as they finish. Dates are targets. **Fixed dates (AIBC Participants Guide):** team preliminary submission closes **20 Nov 2026**, selection announced **25 Nov**, finals **26 Dec**. We submit a day early, on **19 Nov**.

## Planning and design steps

| Step | Window | Output | Status |
|---|---|---|---|
| **1. Strategy & scope** | Sep 24–27 | [`01-strategy.md`](01-strategy.md): stress test, positioning, hero flow, scope tiers, KPIs, rubric map | 🟡 Draft, awaiting team review |
| **2. Architecture & stack** | Oct 21 | [`02-architecture.md`](02-architecture.md): system, hero-flow sequence, verdict engine, repo layout, decisions | ✅ v1.0 |
| **3. Data & knowledge design** | Sep 29–Oct 3 | [`03-data.md`](03-data.md): sources and licences, scrapers/parsers, Food KG schema, guideline corpus, synthetic cohort spec, data lifecycle, privacy | ✅ Drafted (§1–10) |
| **4. UX & Bangla design** | Sep 29–Oct 3 | `04-ux.md` + Figma: hero-flow screens, verdict card, check-in, Bangla copy, low-bandwidth rules | ⏳ |
| **5. Evaluation & safety plan** | Oct 1–4 | `05-evaluation.md`: test sets, metrics, red-flag suite, bias slices | ⏳ |

## Build plan (Nov 7 → Nov 19)
Scope = tiers A and B in [`portal/submission-scope.md`](portal/submission-scope.md). Architecture: [`02-architecture.md`](02-architecture.md). Rules: [`../.specify/memory/constitution.md`](../.specify/memory/constitution.md). Scope changes of 2026-11-07 (Bangla + English only, nightly diary, sleep, stress, Flare Pattern Finder, remission / flare periods): [`01-strategy.md`](01-strategy.md) §12.

| Day | Step | Spec | Done means | Status |
|---|---|---|---|---|
| Oct 21 | **0. Foundation** | — | Accounts ready, dev setup on Windows ([`setup.md`](setup.md)); skeleton, constitution, AGENTS.md, skills, specs 001–002 pushed | ✅ Accounts created (2026-11-07); keys go in `.env` on Windows |
| Nov 7–9 | **1. Knowledge layer** | [001](../specs/001-knowledge-layer/spec.md) | Demo dishes + stricture Rule Cards approved first, then the rest; loader (T013) puts them in Neo4j + pgvector; foodgraph MCP | 🟡 109 dishes (61 on 2026-11-15, 48 fast-food, snack, drink and fruit dishes on 2026-11-19) and 25 Rule Cards approved by the LLM judge ( every Rule Card has an exact retrieved quote); 50 spellings added. Graph, schema, MCP and GPU jobs G2/G3 done. Open: loader to Neo4j / Supabase, guideline corpus, rerun G3 for the new spellings |
| Nov 9–11 | **2. Hero flow** | [002](../specs/002-meal-check/spec.md) | Photo/text (Bangla or English) → Bangla verdict card with citations, end to end on a phone | 🟡 Backend and PWA built and working in demo mode (typed meals; photos need the Gemini key). Photo checks confirmed working with the team's keys (2026-11-15); sign-in with three test accounts. Next: deployment |
| Nov 11–14 | **3. Personal layer** | [003](../specs/003-personal-layer/spec.md) | Nightly diary (foods, reactions, stool, HBI/SCCAI, sleep, stress, doses), stressful periods, simulated cohort + demo persona, Flare Pattern Finder, remission / flare timeline and tabs, flare-risk v0, "My Gut" | 🟡 Built and working in demo mode on the simulated persona: nightly diary, sleep, stress, stressful periods, Flare Pattern Finder, remission / flare periods, flare-risk v0, doctor's report. Open: Postgres storage for the diary, web push, simulated cohort (200 patients) |
| Nov 14–15 | **4. Proof** | 004 | Eval sets, red-flag suite, trigger / pattern recovery on the simulated cohort, LightGBM + SHAP outlook (B), RAG ablation, Eval Lab | 🟡 Measured on 2026-11-17 ([`../evals/RESULTS.md`](../evals/RESULTS.md)): Pattern Finder on 200 simulated patients, red-flag suite by language, verdict rules, dish names. LightGBM flare-risk v1 trained and evaluated (2026-11-18, [`../evals/FLARE_MODEL.md`](../evals/FLARE_MODEL.md)). Open: photo accuracy, dietitian-labelled verdict set, RAG ablation |
| Nov 16–17 | **5. Ship** | — | Deployed URL, demo account, /docs, clinician PDF, Figma prototype | ⏳ |
| Nov 18 | **6. Video** | — | 180s video on YouTube + Facebook, 1-page summary | 🟡 Script: [`portal/video-script.md`](portal/video-script.md); summary draft: [`portal/one-page-summary.md`](portal/one-page-summary.md). Recording is open |
| Nov 19 | **7. Reconcile & submit** | — | Checklist in `portal/submission-scope.md` §4 done; submitted a day early | ⏳ |

## Finals build plan (Dec 8 → Dec 14): personal food-trigger learning

Selected for the finals; the team's demo day is **15 Dec 2026**. Who owns what (four people this week; Ryan is ill), what's cut, research briefs and how we keep the work credible: [`team-plan.md`](team-plan.md). Goal: show on stage how one person's pattern gets recognised from a messy diary, with measured proof. Research behind it: `reports/Personalised IBD food trigger learning.md` (outside this repo). No new features after **14 Dec**.

| Day | Step | Done means | Status |
|---|---|---|---|
| Dec 8 | **F1. Realistic simulator + hard-mode exam** | The simulator can make real diary mistakes (portions, triggers that build up over the day, forgotten dishes, wrong blame, food beliefs, skipped calm days, plain food after bad days, daily habits); `evals/RESULTS.md` §1b measures the Pattern Finder on them | ✅ v0.1 finds 14% of food triggers in hard mode (0 of 26 onion/garlic) against 70% on perfect diaries: the "before" |
| Dec 8 | **F2. Pattern Finder v0.2** | Day totals (level × portion), a per-person Bayesian dose model that weighs foods and habits together, ticks are not proof; measured against v0.1 on the same patients (§1c) and on 200 new ones | ✅ 14% → 39% of food triggers, false food alerts 17 → 15; 38% on patients it wasn't tuned on (decision AR16, spec 003 FR-014a–015a) |
| Dec 8 | **F3. App on v0.2 + portions** | The app runs v0.2; portion picker in the diary, photo portion kept; pattern cards explain "day's total" findings; About page shows the before/after chart; Bangla and English | ✅ Engine, API and web tests pass |
| Dec 8 | **F4. Nusrat demo diary** | Nusrat's 4 months are realistic and show each feature against a known truth ([`demo-nusrat.md`](demo-nusrat.md)) | ✅ |
| Dec 9 | **F4b. Patterns page redesign** | A radial Personal Gut Graph (inner ring likely, middle possible, outer not linked; foods left, habits right; tap a dot to open its card); a summary of her hunches against her diary and "what you can do next"; each card shows a day strip, the last times it happened with what followed, and which dishes it came from; "not linked" folds away. Research: [`research/patterns-page.md`](research/patterns-page.md) | ✅ A linear chart was tried first; the team preferred the radial overview, so it came back with the cards made more useful |
| Dec 9 | **F4c. Whole-site UX review** | Every page walked as Nusrat on desktop and phone, in Bangla and English; each change backed by research ([`research/site-ux-review.md`](research/site-ux-review.md)): diary asks about "that day" on past days and offers her usual foods as one-tap chips; the verdict says what it recognised instead of "Confidence 100%"; Today shows one flare outlook with the ML model folded into "Second opinion"; Food guide grouped by verdict with a "From your diary" filter; questions for the doctor's visit on the report; two-tap delete and a confirmed Restore; My Gut compares remission and flare in one table; Meal history filters by verdict | ✅ API, web and typecheck pass. Open decision: 69 of 109 dishes are "likely trigger" for Nusrat (over-restriction risk) |
| Dec 9–10 | **F5. Story mode** (Raiyan) | Scrub through Nusrat's 4 months: what the app knew at week 2, 4, 8, 12, then reveal the hidden truth | ✅ My patterns → "Watch these appear, week by week" (`/patterns/story`): the same Pattern Finder rerun on the diary up to every second week, a slider with play, "new" marks, then the hidden truth for simulated patients. Nusrat: late nights likely from week 8, onion/garlic week 10, fat week 14; exam weeks not found |
| Dec 10–11 | **F6. "Why was this day bad?"** (Raiyan) | Tap a bad day: the likely reasons from her own model (big onion/garlic total, slept at 2 am) | ✅ From Today (a recent worse day), the diary (a past worse day, or right after saving) and "Why?" on pattern cards: each linked factor's share of the day's rise from her dose model, with the dishes and bedtimes behind it, and the part the diary doesn't explain. 8 Dec: onion/garlic from a large red lentil dal and chotpoti, kacchi the day before, bed at 1:58 |
| Dec 11–12 | **F7. 3-day food test**, simple version if on track (Raiyan; Zarin measures it) | Suggest "more of X for 3 days, then none for 3", with a result screen; simulated first to show it confirms real triggers | ✅ `/patterns/test`: a plan from her own dishes (rising amounts, other suspects kept low, day 4 not scored), "Before you start" rules, not offered in a flare or for stricture foods; simulated test days for the demo patients. On 200 untuned simulated patients it confirms 63% of real triggers and clears 70% of false diary links (5% wrongly confirmed): [`research/food-test.md`](research/food-test.md), [`../evals/FOOD_TEST.md`](../evals/FOOD_TEST.md). Zarin: rerun and extend |
| Dec 9–12 | **F7b. Food data** (Tajvi) | Licences recorded, ingredient amounts and sources for the demo dishes, portions in local units; Bangla pass on 13 Dec | ⏳ |
| Dec 9–12 | **F7d. Evaluation and live link** (Zarin) | "Which mistake hurts most", learning curve, live link deployed on 11 Dec, food-test accuracy if on track | 🟡 Food-test accuracy measured with F7 ([`../evals/FOOD_TEST.md`](../evals/FOOD_TEST.md)); mistakes chart, learning curve and live link not in the repo yet (10 Dec) |
| Dec 9–14 | **F7c. Evidence, people and pitch** (Nusayba) | Claims list, usability test, clinician feedback call, consent draft, slides, demo script, backup video, Q&A | ⏳ |
| Dec 10–12 | **F7e. AI additions from the judging review** (proposed; the team agrees scope first) | A model router that picks a model per task and logs why; a small licensed hybrid RAG on the 7 CC BY papers our Rule Cards cite, with recall@5, MRR and faithfulness; an AI transparency page; an NRB collaborator with a named role. Review and sources: [`research/judging-review.md`](research/judging-review.md) | ⏳ Proposed 10 Dec. Comes after merging F1–F7 into `main` and the live link |
| Dec 13 | **F8. Polish** | Bangla check of every new screen; final evaluation run; slides numbers | ⏳ |
| Dec 14 | **F9. Rehearse, freeze** | Demo rehearsed twice; no new features | ⏳ |
| After Dec 15 | Roadmap | Recipe datasets for more dishes (licences in `03-data.md` first), the pooled model across users (priors from many people), Postgres storage for the diary, real-user pilot with consent | — |

**Cut order if behind:** smolagents → CrewAI → DSPy → embedding fine-tune → research MCP → dietitian agent → LightGBM outlook (keep the Bayesian Pattern Finder) → per-period patterns (keep the period timeline). Never cut: hero flow, nightly diary, evals, video.

## Role mapping (mandatory, see [`portal/guide-checklist.md`](portal/guide-checklist.md))

The team works across everything, but the portal needs named owners. This mapping gives each role the workstream it naturally leads.

| Official role | Name | Leads |
|---|---|---|
| Team Leader / Coordinator | Ryan Ahmed | Roadmap, scope decisions, clinical-advisor outreach, integration |
| Business Analyst / Data Scientist | Al-Saihan Tajvi, Zarin Tasnim | KPIs, synthetic cohort, Trigger Discovery + Flare models, eval harness, business model |
| UI/UX / Frontend Developer | Ryan Ahmed, Raiyan Rahman | PWA, Bangla UI/voice, verdict card, accessibility, Figma |
| Backend / Data Engineer | Ryan Ahmed, Raiyan Rahman | APIs, Neo4j + pgvector, scrapers/parsers, agents, MCP servers, n8n, deployment |
| Presentation / Communication Lead | Nusayba Mahfuza Zaman | Storyboard, video, 1-page summary, user interviews, portal documentation |

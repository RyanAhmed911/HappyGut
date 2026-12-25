# HappyGut feature guide: what each feature does and how to use it

Every feature in the app and behind it, in the order of the app's menu. For each: **what it does** and **how to use it**.

## Before you start

1. Start the backend: `cd services/api` then `uv run --extra tracing uvicorn --factory happygut_api.main:app --port 8000`.
2. Start the web app: `cd apps/web` then `npm run dev`.
3. Open http://localhost:5173 and sign in. Passwords are the `TEST_PASSWORD_…` lines in `.env`.

| Account | Who | Best for |
|---|---|---|
| `nusrat@happygut.test` | Crohn's, in remission, 4 months of diary | Almost everything: patterns, story mode, food test, "why was this day worse?" |
| `rafi@happygut.test` | Ulcerative colitis, in a flare | Stricter verdicts, flare view, weight-loss warning |
| `ayesha@happygut.test` | Crohn's with a stricture, no diary yet | The first day, the stricture rule |

All three hold simulated data. **Settings → Restore original records** resets one. The live app runs with `STORAGE=postgres`, so they live in Supabase Postgres and keep what was entered across restarts (AR25), and the sample history moves forward daily so it always ends yesterday (AR29); a local run with in-memory storage resets all three on restart.

---

## Today

**Today's summary**
- **What it does:** one screen for the day, with a greeting and your state (remission or flare), a shortcut to check a meal, tonight's diary, the flare-risk outlook, today's doses, the next test, recent meal checks and a weigh-in reminder.
- **How to use it:** it's the first page after sign-in. Tap any card to go to that page.

**Flare-risk outlook**
- **What it does:** a score for how likely a flare is in the next few days, from recent diary days. Under "Second opinion" a machine-learning model (LightGBM) gives its own estimate and the three things that raised it most. It pauses during a flare and before two weeks of diary.
- **How to use it:** look at the outlook card on Today. Open "Second opinion" for the model's reasons. Compare Nusrat (working), Rafi (paused, in a flare) and Ayesha (paused, too new).

**A recent worse day**
- **What it does:** if a recent day was worse than usual, Today offers "Why was this day worse?" (see My patterns).
- **How to use it:** as Nusrat, tap it when it appears.

---

## Check a meal

**Meal check by typing**
- **What it does:** finds the dishes in what you type (Bangla or English, including names like "kacchi"), then gives each dish a verdict: 🟢 Likely OK for you, 🟡 Caution, 🔴 Likely trigger for you or ⚪ Not sure. The rule engine decides the verdict from the dish's ingredients, the guideline Rule Cards and your own diary, never an AI.
- **How to use it:**
  1. Go to Check a meal and type `kacchi biryani, borhani, firni`, or tap an example.
  2. Tap "Check this meal".
  3. Try `ভাত আর মসুর ডাল` for Bangla.

**Meal check by photo**
- **What it does:** the same check, but from a photo of a plate, label or menu. The photo is shrunk and its location data removed before it leaves the server.
- **How to use it:** tap "Take a photo" or "Choose a photo". This needs `GEMINI_API_KEY` in `.env`.

**A dish HappyGut doesn't know** (new)
- **What it does:** for a dish without a recipe, such as a steak, an AI lists what is usually in it. You correct the list, and the rule engine gives a verdict marked "Estimated from". If you add something HappyGut doesn't know, the dish is never "Likely OK".
- **How to use it:**
  1. Type `steak` and tap "Check this meal". The dish shows ⚪ Not sure with a list of ingredients.
  2. Remove what isn't in yours, add what's missing, and choose how it was cooked.
  3. Tap "Check with these ingredients". "Change" lets you correct it later, also from History.

**Different person, different answer**
- **What it does:** the same dish can get a different verdict depending on diagnosis, flare or remission, stricture, and the person's own diary.
- **How to use it:** check `kacchi biryani` as Nusrat, then as Rafi (stricter, he's in a flare).

**"Why? See the evidence"**
- **What it does:** lists the reasons for each verdict:
  - what the dish typically contains;
  - which guideline applies, with its paper;
  - what your own diary shows;
  - (new) a research quote.
- **How to use it:** on the result, tap "Why? See the evidence".

**Research quote from a paper (new: RAG)**
- **What it does:** for a 🟡 or 🔴 dish, one exact sentence from 30 open-access research papers, with the paper's name, a link and its licence. The search uses your diagnosis and the food's components, never your own words. The quote stays in English, the paper's language.
- **How to use it:**
  1. Check `kacchi biryani and beguni` as Nusrat.
  2. Open "Why?" and find the "Research paper (open access)" card.
  3. Click the link to see the sentence in the paper.
- **Plain rice gets no quote:** it has nothing flagged, so no paper card appears.

**"Instead, try"**
- **What it does:** suggests a similar dish that suits you better.
- **How to use it:** read the line under a 🟡 or 🔴 dish.

**"How this answer was made" (new: model router)**
- **What it does:** shows each step of this answer:
  - personal details removed;
  - which AI model read the meal and why that one;
  - whether the text was screened for hidden instructions;
  - the verdict by the rule engine (no AI);
  - the paper search (no AI);
  - which model wrote the explanation, and whether a draft was rejected and rewritten.
- **How the router picks models:** each job has its own list of models in [`settings.py`](../services/api/src/happygut_api/settings.py), chosen from the test in [`evals/ROUTER.md`](../evals/ROUTER.md):
  - Gemini Flash-Lite reads typed meals;
  - gpt-oss-20b writes explanations;
  - if a model is down or out of quota, the next one takes over;
  - if an answer is weak, a stronger model redoes it.
- **How to use it:**
  1. Open the panel under any result.
  2. To see the routes themselves, open http://localhost:8000/v1/health and find `routes`.

**Explanation check (guard)**
- **What it does:** before an AI explanation is shown, it must:
  - explain every dish;
  - cite only sources we gave it;
  - avoid "safe", medicine words and false reassurance like "low risk" (new);
  - be in the right language.

  If a draft fails, a stronger model rewrites it, or a fixed template is used.
- **How to use it:** you don't do anything. Rejected drafts show in "How this answer was made" as "Our check rejected a draft". Tests: `uv run --extra tracing pytest -q tests/test_rag.py` in `services/api`.

**Red-flag safety stop**
- **What it does:** if you type danger signs, it stops all food advice and tells you to get care. Danger signs are heavy bleeding, fever with belly pain, signs of a blockage or severe dehydration, in Bangla, English or Bangla in English letters.
- **How to use it:** type `there's a lot of blood in my stool` or `পায়খানার সাথে অনেক রক্ত যাচ্ছে`.

**Stricture rule**
- **What it does:** for Crohn's with a narrowed bowel, foods with tough fibre, skins, seeds or nuts are always flagged, before any AI runs.
- **How to use it:** as Ayesha, check `shak bhaji with ruti`. Or as Nusrat, switch on "stricture" in Settings → Health profile and check it again.

**Add to diary**
- **What it does:** saves the checked meal into that day's diary.
- **How to use it:** on the result, set the time eaten and tap "Add to diary".

**"Was this right for you?"**
- **What it does:** saves your feedback on a verdict.
- **How to use it:** tap Yes, No or Not sure under the result.

---

## Diary (nightly diary)

**Nightly diary**
- **What it does:** a short evening check-in in steps:
  1. Food: what you ate and how much.
  2. Stool: number, Bristol type, blood, urgency.
  3. Feeling: pain and wellbeing, which build the symptom score (HBI for Crohn's, SCCAI for colitis).
  4. Sleep: bedtime and wake time.
  5. Finish: stress and medicine doses.
- **How to use it:** go to Diary (or "Fill in the diary" on Today) and step through it. Use the date arrows or "Yesterday" for past days; past days ask about "that day".

**Usual foods as chips**
- **What it does:** your most common dishes appear as one-tap buttons.
- **How to use it:** in Diary → Food as Nusrat, tap a chip.

**Portion picker**
- **What it does:** each food can be small, normal or large (0.6, 1 or 1.5 of a normal serving). The Pattern Finder uses it to add up the day's total.
- **How to use it:** tap a food, then pick a size.

**Local portion hint (new)**
- **What it does:** shows what "normal" means in local units, for example "Normal ≈ 1 bati (bowl)" for dal, a plate for rice, a cup for tea, a piece for ruti. The units come from the National Dietary Guidelines for Bangladesh 2025. It covers 34 dishes.
- **How to use it:** Diary → Yesterday → open dal or rice. Switch to Bangla to see "স্বাভাবিক ≈ ১ বাটি".

**Stressful periods**
- **What it does:** marks exam weeks, travel and similar times, so stress can be linked to worse days.
- **How to use it:** add one on My Gut with a type, a name and dates. Diary days inside it then say "This day is inside …".

**Reminder**
- **What it does:** a notification at your chosen evening time.
- **How to use it:** Settings → set the time and turn on notifications.

---

## My patterns

**Pattern Finder (v0.2)**
- **What it does:** learns which foods and habits are linked to your worse days.
  - It looks at each day's total, for example onion and garlic across several dishes, adjusted for portion.
  - It weighs foods and habits together: late nights, stress, missed doses.
  - It doesn't treat your own "this bothered me" ticks as proof.
  - It needs at least 3 times and says "linked to", never "caused".
- **How to use it:** as Nusrat, open My patterns. Switch between All days, In remission and In flares.

**Personal Gut Graph**
- **What it does:** a round chart. Likely links sit in the inner ring, possible ones in the middle, not linked outside; foods on the left, habits on the right.
- **How to use it:** tap any dot to open its card.

**Pattern cards**
- **What it does:** for each factor:
  - the strip of your last diary days, showing when it happened;
  - what followed the last few times;
  - which dishes it came from;
  - how sure the app is.
- **How to use it:** scroll the cards. "Not linked" folds away at the bottom.

**Your hunches vs your diary**
- **What it does:** compares foods you believe bother you with what your diary shows. Nusrat blames milk tea, but her diary doesn't link it.
- **How to use it:** read the summary at the top of My patterns.

**Story mode (new)**
- **What it does:** replays the diary week by week, showing what the app knew at weeks 2, 4, 8 and 12, then reveals the hidden truth (simulated accounts only). For Nusrat, late nights appear around week 8, onion and garlic around week 10, fat around week 14.
- **How to use it:**
  1. My patterns → "Watch your patterns appear" tile, or go to `/patterns/story`.
  2. Drag the slider or press play.

**"Why was this day worse?" (new)**
- **What it does:** for one bad day, shows each likely reason's share of the rise, from your own model. On 8 Dec for Nusrat these were onion and garlic from a large red lentil dal and chotpoti, kacchi the day before, and bed at 1:58. It also shows the part the diary can't explain.
- **How to use it:** open it from any of three places:
  - Today, when a recent day was worse;
  - Diary, on a past worse day or right after saving;
  - "Why?" on a pattern card.

**3-day food test (new)**
- **What it does:** plans a test of one suspect, using your own dishes:
  - Days 1–3: eat more of it.
  - Day 4: not scored.
  - Days 5–6: eat none of it.

  Other suspects are kept low, and "Before you start" rules come first. It isn't offered during a flare or for stricture foods. In the demo accounts, simulated test days show a result.
- **How to use it:** My patterns → "Test a food for 3 days" tile, or go to `/patterns/test`. Pick a suspect and read the plan.

---

## Ask HappyGut (new)

**Ask a question about your own records or the research**
- **What it does:** answers questions in Bangla or English from your own diary and from 30 research papers. Six kinds of question:
  - why a day was worse;
  - what is linked to your bad days;
  - whether you can have a dish now (HappyGut's verdict for your current state);
  - what research says about a food;
  - how you've been lately;
  - how to test a food.
- **How it works:**
  1. Danger signs and medicine questions are answered by rules, never by AI.
  2. A model (Gemini Flash-Lite) only picks where to look.
  3. HappyGut's own functions look up the facts.
  4. A second model (gpt-oss-20b) words the answer.
  5. A check rejects any number not in the facts, wrong language, banned words, or claims a quote can't support. A rejected answer becomes a fixed one.
- **How to use it:**
  1. Menu → "Ask HappyGut", or go to `/ask`.
  2. Tap a suggested question or type your own.
  3. Under each answer, "Based on" links to the diary day, pattern, dish or paper quote it used. "How this answer was made" shows which steps used AI.
- **Try:**
  - as Nusrat: "Why was yesterday worse?", "গতকাল কেন খারাপ ছিল?", "Can I have kacchi biryani tonight?", "What does research say about onion and garlic?";
  - "Can I stop my mesalazine?" gives a fixed "ask your doctor" reply;
  - "there's a lot of blood in my stool" brings up the red-flag card;
  - as Rafi: "How am I doing this week?" says he's in a flare.

## My Gut

**Remission and flare periods**
- **What it does:** finds your flare and remission periods from the daily symptom score and draws them on a timeline. If it thinks a flare started, it asks you to confirm.
- **How to use it:** open My Gut. Answer "Yes, it's a flare" or "No, it isn't" when asked, or add a flare by hand.

**Side-by-side comparison**
- **What it does:** compares remission and flare days: average score, stools per day, days with blood, pain, sleep and late nights.
- **How to use it:** scroll to "Remission and flare, side by side". The links there open patterns for remission only or flares only.

**The week before each flare**
- **What it does:** shows which known contributors were logged in the 7 days before each flare.
- **How to use it:** scroll to "The week before each flare".

**Weight tracking**
- **What it does:** shows a chart and the change over 30, 90 and 180 days. It warns you to tell your doctor if weight falls more than 5% below your highest weigh-in in 6 months.
- **How to use it:** My Gut → Weight → enter a weight. Rafi's account shows the warning.

---

## Medicines & tests

**Medicines**
- **What it does:** keeps your medicines as you enter them, with up to 4 times a day, daily, weekly or every few weeks. Today's doses get a "Mark taken" button, and the diary shows how many you ticked. There is no drug list and no dose advice.
- **How to use it:** Medicines & tests → "Add medicine", then fill in the name, times and how often.

**Tests and appointments**
- **What it does:** blood and stool tests, colonoscopies, scans and doctor visits with dates. The next one within two weeks shows on Today.
- **How to use it:** "Add test or visit".

---

## Food guide

**My dishes**
- **What it does:** all 109 dishes grouped by your verdict, with search and a "From your diary" filter.
- **How to use it:** open the Food guide, search, or tap "From your diary".

**Meal ideas**
- **What it does:** breakfast, lunch and dinner ideas from dishes that suit you.
- **How to use it:** Food guide → "Meal ideas" tab.

---

## Meal history

- **What it does:** every meal you checked, with its verdict and evidence.
- **How to use it:** open Meal history, filter by verdict, then tap a meal to see the full result again.

---

## Doctor's report

- **What it does:** a one-page summary for the next appointment. It includes:
  - the symptom score, flares and diary days;
  - doses taken and missed;
  - the flare-risk outlook;
  - meal checks by verdict;
  - likely and possible contributors;
  - weight, medicines and upcoming tests;
  - suggested questions to ask, plus your own.
- **How to use it:** open Doctor's report and tap "Print or save PDF".

---

## Settings

**Health profile**
- **What it does:** set the diagnosis (Crohn's or colitis) and conditions (stricture, lactose intolerance, IBS-like symptoms). Verdicts change straight away.
- **How to use it:** Settings → Health profile.

**Language**
- **What it does:** switches the whole app between Bangla and English.
- **How to use it:** use the language switch in Settings or the header.

**Your data: download and delete (new)**
- **What it does:** "Download my data" saves everything stored about you as one file: meal checks, diary, medicines, appointments, weights and periods. "Delete my data" removes all of it but keeps the account, and asks twice. It works the same in memory and on the live database.
- **How to use it:**
  1. Settings → Your data → "Download my data".
  2. Tap "Delete my data", then "Yes, delete".
  3. Check that Meal history is empty.
  4. "Restore original records" brings the sample data back.

**Restore original records**
- **What it does:** resets a test account to its original sample data.
- **How to use it:** Settings → Restore original records, then confirm.

---

## Pages outside the app

**AI transparency page (`/about/ai`) (new)**
- **What it does:** a public page listing every AI part: its job, what it sees and never sees, its measured accuracy, and what happens if it fails. It also has:
  - a "Fair in Bangla and English" table and what we do about the gaps;
  - what data goes to AI services;
  - how we follow WHO's six principles and Bangladesh's 2025 data protection ordinance;
  - what we can't claim yet.

  Its numbers are generated from the evaluation files, so they can't drift.
- **How to use it:**
  - Open How it works and use the link at the top; or Settings → About → "How HappyGut uses AI"; or go to `/about/ai`.
  - It works without signing in, so judges can open it directly.
  - To refresh the numbers: `cd services/api`, then `uv run python -m happygut_api.ai_card`.

**How it works (`/about`)**
- **What it does:** explains the method, with the before/after chart for the Pattern Finder.
- **How to use it:** use the menu → How it works.

**Live docs (`/docs`) and admin (`/docs/admin`)**
- **What it does:** pitch plus technical documentation in both languages. Its numbers come from the running backend. The admin page edits team details and section text, and switches the page on or off.
- **How to use it:** open `/docs`. Admin needs `DOCS_ADMIN_PASSWORD`.

---

## Behind the scenes (no screen)

| Feature | What it does | How to use or check it |
|---|---|---|
| **Personal details removed** | Names, phone numbers and addresses are removed from typed text before any AI service sees it | Shown as the first step in "How this answer was made" |
| **Hidden-instruction screen** | Prompt Guard 2 flags typed text that tries to give the AI orders; it is treated as food text only | Needs `GROQ_API_KEY`; shown in "How this answer was made" |
| **Paper corpus (new)** | 30 open-access CC BY papers split into 842 passages, searched by keywords plus meaning (embeddings), all on our server | Rebuild: `cd pipelines` → `uv run python -m happygut_pipelines.corpus`. Embeddings: `cd services/api` → `uv run python -m happygut_api.build_passages embed` (free quota: 1,000 texts a day) |
| **MCP servers** | Four read-only tool servers that AI assistants (e.g. Claude Desktop) can use: food graph, guidelines + paper search (new `search_passages`), evaluations, one patient's journal | `cd services/mcp` → `happygut-guidelines` (others: `happygut-foodgraph`, `happygut-evals`, `happygut-journal`) |
| **n8n jobs** | Keeps the free server awake, refreshes insights nightly, reruns safety checks on Mondays, emails if one fails | Import the files in `n8n/workflows`; needs `JOBS_TOKEN` |
| **Langfuse tracing** | Records each meal check's steps and times (never photos, names or patient IDs) | Set the `LANGFUSE_*` keys in `.env`, then open the Langfuse dashboard |
| **Food data check (new)** | Compares our dish FODMAP levels with recipe amounts (Indian Nutrient Databank) and measured values from papers; lists 6 disagreements | `cd pipelines` → `uv run python -m happygut_pipelines.composition` → read `data/review/composition_check.md` |

## Evaluations (the numbers)

All of these run in `services/api`, and each writes its report into `evals/`.

| What | Command | Report | Main result |
|---|---|---|---|
| Pattern Finder, red flags, verdict rules, dish names | `uv run python -m happygut_api.evaluate` | `RESULTS.md` | Finds 39% of food triggers vs 14% before (simulated) |
| Which diary mistake hurts most, learning curve | `uv run python -m happygut_api.evaluate_mistakes` | `MISTAKES.md`, `charts/` | Forgotten dishes and plainer food after a bad day hurt most; food links appear around week 8 |
| 3-day food test | `uv run python -m happygut_api.evaluate_food_test` | `FOOD_TEST.md` | Confirms 63% of real triggers, clears 70% of false ones |
| Flare model | `uv run python -m happygut_api.flare_model train` | `FLARE_MODEL.md` | ROC AUC 0.658 vs 0.558 for rules on the food data of 18 Nov; a tie (0.607 vs 0.594) when re-tested on 24 Dec |
| Model router (new) | `uv run --extra tracing python -m happygut_api.evaluate_router` | `ROUTER.md` | Flash-Lite reads typed meals best; gpt-oss-20b writes the best explanations |
| Paper search (new) | `uv run python -m happygut_api.evaluate_rag` | `RAG.md` | Combined search finds an answering passage for 82% of questions; embeddings with context headers 89% |
| Ask HappyGut (new) | `uv run python -m happygut_api.evaluate_assistant` | `ASSISTANT.md` | Right tool for 24 of 24 questions; safety questions 4 of 4 with no model |
| Explanation faithfulness (new) | `uv run python -m happygut_api.evaluate_answers` | `RAG.md` | 94% of sentences supported by their sources |

**Run all tests:**
- `cd engine` → `uv run --group dev pytest -q`
- `cd pipelines` → `uv run --group dev pytest -q`
- `cd services/api` → `uv run --extra tracing pytest -q`
- `cd services/mcp` → `uv run --group dev pytest -q`
- `cd apps/web` → `npm run typecheck`, then `npm test`

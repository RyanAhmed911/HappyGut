# How to check the parts drafted on 11 Dec

On 11 Dec Raiyan's coding agent drafted parts of streams B (Tajvi), C (Zarin) and D (Nusayba), because no teammate commits had reached the repo yet ([`team-plan.md`](team-plan.md), "Status on 11 Dec"). The tests below pass on Raiyan's machine. **They don't replace your own check**: run each step, open every source, and read the Bangla yourself. When something is wrong, fix it or tell Raiyan before the merge on 12 Dec.

The work is on branch `feat/ai-router`. Until it is merged, test it on Raiyan's machine or check out that branch.

## Before you start

Start the API and the web app as in [`setup.md`](setup.md) §2b:

```bash
cd services/api
uv run --extra tracing uvicorn --factory happygut_api.main:app --port 8000
# second terminal
cd apps/web
npm run dev
```

Open http://localhost:5173 and sign in as Nusrat (the password is the `TEST_PASSWORD_NUSRAT` line in `.env`; accounts in [`portal/test-credentials.md`](portal/test-credentials.md)).

Run the whole test suite once. Each line should end in "passed":

```bash
cd engine && uv run --group dev pytest -q && cd ..
cd pipelines && uv run --group dev pytest -q && cd ..
cd services/api && uv run --extra tracing pytest -q && cd ../..
cd apps/web && npm run typecheck && npm test && cd ../..
```

## B. Food knowledge and Bangla (Tajvi)

| What | How to test it | Passes when |
|---|---|---|
| Portion hint in the diary | Diary → **Yesterday** → open a dish such as red lentil dal or rice. Switch the language to Bangla and look again | Under the small / normal / large chips: "Normal ≈ 1 bati (bowl)" and "স্বাভাবিক ≈ ১ বাটি". Rice shows a plate, tea a cup, ruti a piece. A dish with no unit shows no hint |
| Units match the guidelines | Open `data/seeds/composition/portions.yaml`. Check 3 units against the National Dietary Guidelines for Bangladesh 2025 (OD-16 in `03-data.md`) | Each amount (100 g cooked rice, 100 ml thin dal, a 40 g piece, a 150 ml cup) is printed in the guideline |
| New dish names | Check page → type `rice`, then `ভাত`, then `soft khichuri` | Each finds the right dish (plain rice, plain rice, patla khichuri) |
| FODMAP values | Open `data/seeds/composition/fodmap_reference.yaml`. For each food, open the DOI and find the quoted sentence | The number and the quote are in the paper. Delete any value whose quote you can't find |
| Ingredient amounts | Open `data/seeds/composition/recipe_amounts.yaml`. Pick 3 dishes and find their INDB codes in the INDB recipe file (OD-10) | Amounts match the recipe divided by its servings; the match note (close / approximate) is fair |
| Composition check | `cd pipelines && uv run python -m happygut_pipelines.composition` | Prints "25 dishes, 6 disagreements". Read `data/review/composition_check.md` and say for each of the 6 whether our level or the estimate looks right. **Don't change dish levels before the 15th** (decision DA7 in `03-data.md`) |
| Licences | Read OD-1, OD-4 and OD-10 to OD-16 in `03-data.md`, and open each licence link | Each licence says what the row says (CC BY, free access only, or not ingested) |
| Bangla pass | Switch to Bangla. Walk My patterns (the two tiles at the top), story mode, the food test, "Why was this day worse?", and the "How this answer was made" panel on a meal check | Every sentence reads naturally. List awkward ones by screen for 13 Dec |

## C. Evaluation and the live link (Zarin)

| What | How to test it | Passes when |
|---|---|---|
| Mistake tests | `cd engine && uv run --group dev pytest -q tests/test_simulate_realism.py` and `cd services/api && uv run --extra tracing pytest -q tests/test_evaluate_mistakes.py` | 11 and 5 passed |
| Rerun the evaluation | `cd services/api && uv run python -m happygut_api.evaluate_mistakes --workers 8` (about 11 minutes on 14 cores; `--patients 40` for a quick look) | With 200 patients, `evals/MISTAKES.md` comes out the same as now: clean diary 54% of food triggers, all mistakes together 39%, forgotten dishes and plainer food after a bad day 44% each. The run is deterministic, so any change means the code changed |
| Charts | Open `evals/charts/mistakes.png` and `learning_curve.png`, and the `.bn` versions | Numbers match `MISTAKES.md`; "simulated" is on the chart; the Bangla labels read well; hovering a dot in the SVG shows its value |
| Learning curve | Read §2 of `MISTAKES.md` | Food triggers found: 0% at week 2, 1% at 4, 16% at 8, 31% at 12, 33% at 16. Use this to explain why story mode shows nothing in the first weeks |
| Live link | Open https://happygut-web.vercel.app on a phone and https://happygut-api.onrender.com/v1/health | Today both are up but run the 8 Dec `main`: no story mode, food test or router. After the merge on 12 Dec, redeploy and check that `/v1/health` lists `routes`, then sign in with every judges' account |
| Groq key on Render | Render dashboard → the API's environment | `GROQ_API_KEY` is set. Without it explanations skip gpt-oss-20b and use Google models, which failed our citation check more often (`evals/ROUTER.md` §2) |

## D. Evidence, people and pitch (Nusayba)

| What | How to test it | Passes when |
|---|---|---|
| Claims list | Open [`portal/claims.md`](portal/claims.md). For each row, open the file in the "Where" column, or run the command in the "Check" column | The number on the page matches the number in the file. Strike any claim you can't reproduce |
| Sources | For every paper in [`research/pitch-evidence.md`](research/pitch-evidence.md) and [`portal/hard-questions.md`](portal/hard-questions.md), open the PMID or DOI | The paper says what we quote. Pearson 1983 is 4 of 23 patients confirmed, not "3 of 42 (1993)" |
| Demo script | Read [`portal/demo-script-finals.md`](portal/demo-script-finals.md) aloud with the app open as Nusrat, with a timer | Every screen it names exists, every number is read from the screen, and it fits 3 minutes |
| Hard questions | Ask a teammate the 15 questions without showing the answers | Each answer is short, true, and uses none of the words in claims.md "Words we never use on stage" |
| Consent draft | Read [`portal/consent-draft.md`](portal/consent-draft.md) in both languages. Check the law table against the gazette text of the Personal Data Protection Ordinance 2025, if you can find it | Both languages say the same thing. Open points: export and delete aren't in Settings yet; the 30-day deletion is our own proposal |
| People tests | [`research/people-tests.md`](research/people-tests.md) | Book the clinician call and 5 usability sessions; use the kit as written |

## Raiyan's router (for whoever reviews the merge)

| What | How to test it | Passes when |
|---|---|---|
| Router tests | `cd services/api && uv run --extra tracing pytest -q tests/test_router.py tests/test_evaluate_router.py` | 24 passed |
| Routes are live | http://localhost:8000/v1/health | `routes.explain` starts with `openai/gpt-oss-20b`; typed meals start with `gemini-flash-lite-latest` |
| The panel | Check page → type "dal bhat and begun bhaja" → open "How this answer was made" on the result. Repeat in Bangla | It names the model that read the meal, says the verdict came from the rule engine (no AI), and names the model that wrote the explanation. The verdict appears first; the explanation can take about 10 seconds |
| Benchmark | Read [`../evals/ROUTER.md`](../evals/ROUTER.md) | Don't quote the "name matching 100%" row: names it missed in this set were added on 11 Dec |

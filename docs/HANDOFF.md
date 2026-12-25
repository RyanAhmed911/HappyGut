# HappyGut: handoff

**Start here** if you are a coding agent or a person picking this project up. It says what is true now, which documents to trust, how to run things, and what is left. Checked against the code and the live site on **25 Dec 2026**, on `main` at `479c614`.

When something here changes, change this file in the same pull request.

## 1. The project in five lines

- HappyGut helps people with Crohn's disease or ulcerative colitis in Bangladesh decide whether a meal is likely to bother **them**, in Bangla and English.
- AI models read the meal and word the explanation. A tested rule engine, with no AI in it, decides the verdict.
- A nightly diary feeds the Pattern Finder, which learns which foods and habits are linked to this person's worse days.
- It is a competition entry (AIBC 2026). Every patient in it is simulated.
- Congress Day is **26 Dec 2026**. Until it is over, only fix things that are broken.

## 2. What to read, in order

| Step | File | Why |
|---|---|---|
| 1 | [`AGENTS.md`](../AGENTS.md) | The rules. They apply to code, app text and documents |
| 2 | [`.specify/memory/constitution.md`](../.specify/memory/constitution.md) | The same rules in full. It wins if two documents disagree |
| 3 | This file | Current state, commands, traps, open work |
| 4 | [`how-it-works.md`](how-it-works.md) | The whole system explained from start to finish, with one worked example |
| 5 | [`02-architecture.md`](02-architecture.md) | "As built", then the decision log (AR1 to AR30). Read the log before changing a design |

Then only what the task needs:

| Task | Read |
|---|---|
| Any number you are about to quote | [`portal/claims.md`](portal/claims.md) |
| A bug or an improvement | [`improvement-plan.md`](improvement-plan.md) |
| A feature's intended behaviour | [`feature-guide.md`](feature-guide.md), then `specs/` |
| A dish, a Rule Card, a prompt, an evaluation | The matching skill in `.claude/skills/` (plain Markdown, readable by any agent) |
| The live demo | [`portal/finals-day-checklist.md`](portal/finals-day-checklist.md), [`portal/demo-script-finals.md`](portal/demo-script-finals.md) |

### Documents that describe the past

Useful as history. Don't take today's state from them.

| File | Written | Note |
|---|---|---|
| [`TEAM-HANDOVER.md`](../TEAM-HANDOVER.md) | 18 Nov | Good for working habits, wording rules and roles. Its to-do list is finished or overtaken |
| [`WHATS-NEW.md`](../WHATS-NEW.md) | 18–20 Nov | Setup steps for Langfuse, n8n and the MCP servers still apply |
| [`setup.md`](setup.md) | Oct–Nov | Account steps still apply. Hugging Face hosting was dropped |
| `portal/submission-text.md`, `ai-usage.md`, `data-lifecycle.md`, `provenance.md`, `one-page-summary.md`, `submission-scope.md` | Locked 14 Dec | What we submitted. **Leave the wording and numbers as they are** |

## 3. State on 25 Dec 2026

| Part | State |
|---|---|
| `main` | Has everything, including pull request 59 (dishes without a recipe, and the audit fixes). All checks passed; no pull request was open |
| Web app | Live on Vercel: https://happygut-web.vercel.app |
| API | Live on Render: https://happygut-api.onrender.com. Records are kept in Supabase Postgres |
| Live check | 16 of 16 quick checks passed on 25 Dec. The full version, which calls the models, was not run that day |
| Sample accounts | Dates move forward by themselves every day. Seen working on the live database: histories end 24 Dec, Nusrat's exams start 28 Dec |
| Keep-alive job | Runs every 6 hours on GitHub, so the free databases don't pause. Last runs passed |
| Android app | A separate Expo repository, not published. It uses the same live API. It has no "dish without a recipe" step |

**Nusrat's live screens differ slightly from the documents.** On 25 Dec she had 109 logged days (documents say 110) and a flare risk of 56, "raised" (a fresh account three days before exams shows 67, "high"). **Settings → Restore original records** should bring back the documented numbers. It also deletes whatever people entered in that account, so a person decides when.

## 4. Run it

You need Git, Node.js 22 and [uv](https://docs.astral.sh/uv/). uv installs Python 3.11 by itself. No database or AI key is needed: without them the app uses memory, matches known dish names and explains with fixed templates.

**1. Create `.env` at the repo root.** `.env.example` was removed from the repo, so type it in:

```
DEMO_MODE=true
TEST_PASSWORD_NUSRAT=choose-one
TEST_PASSWORD_RAFI=choose-one
TEST_PASSWORD_AYESHA=choose-one
GEMINI_API_KEY=
GROQ_API_KEY=
```

The two keys are optional (photos and AI-written text). To run the live check, the passwords must be the ones on Render; ask the team leader.

**2. Backend**, terminal 1:

```bash
cd services/api
uv run --extra pii --extra ml --extra tracing uvicorn --factory happygut_api.main:app --port 8000
```

**3. Web app**, terminal 2, then open http://localhost:5173:

```bash
cd apps/web
npm ci
npm run dev
```

**Other settings**, only when needed. Every name and default is in [`settings.py`](../services/api/src/happygut_api/settings.py).

| Names | For |
|---|---|
| `STORAGE`, `SUPABASE_DB_URL`, `SUPABASE_URL` | `STORAGE=postgres` saves to the database. **That is the live one**, so leave it out locally |
| `SESSION_SECRET` | Keeps people signed in across restarts |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Tracing |
| `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` | The food graph for the MCP server and its check. The app doesn't need it |
| `JOBS_TOKEN` | n8n jobs |
| `CORS_ORIGINS`, `DOCS_ADMIN_PASSWORD` | Set on Render |
| `INGREDIENT_ESTIMATES`, `SAMPLE_DATES_MOVE`, `RAG`, `ROUTER` | Off switches; all on by default |

## 5. Check your work

Run the part you changed; CI runs all of it on every pull request.

| Part | In folder | Command |
|---|---|---|
| Engine | `engine` | `uv run --group dev pytest -q` |
| Dishes, Rule Cards, search | `pipelines` | `uv run python -m happygut_pipelines.seeds`, then `uv run --group dev pytest -q` |
| API | `services/api` | `uv run --group dev --extra pii pytest -q` |
| MCP servers | `services/mcp` | `uv run --group dev pytest -q` |
| Web app | `apps/web` | `npm run typecheck`, `npm test`, `npm run build` |
| Evaluation gate | `services/api` | `uv run --extra pii python -m happygut_api.eval_gate` |
| Prompt gate | `services/api` | `uv run python -m happygut_api.prompt_gate` |
| Live site | `services/api` | `uv run python -m happygut_api.live_check` (`--quick` calls no models) |

## 6. Things that trip people up

- **Merging to `main` deploys to the live site.** Treat a merge as a release.
- **A prompt file can't be edited in place.** Its fingerprint is pinned. Add a new version (skill `new-prompt-version`).
- **Line endings.** The flare model and the prompts must keep LF. `.gitattributes` handles this in a normal clone; copying files by zip or `git archive` on Windows can break them, and then the API stops on the first flare-risk request.
- **Langfuse keys in `.env` without `--extra tracing`** stop the API at start-up.
- **`flare_model train` overwrites the shipped model** and its report. Don't run it to "check" a number.
- **Two copies of every sentence.** App text lives in `en.json` and `bn.json`; a test fails if they differ, or if either says "safe" or "caused".
- **Schema changes need the team's yes** and a migration file. There is one Supabase project, and it is the live one.
- **Free model quotas are shared** with judges. Don't loop evaluations against the real models around the finals.

## 7. Numbers to be careful with

- **Flare model.** The published result (ROC AUC 0.658 against 0.558 for the rules) holds only on the food data of 18 Nov. On 24 Dec the same model scored **0.607 against 0.594**, a tie. Call it "an experimental second opinion" and don't say it beats the rules. The app's own pages and the submitted texts still show the old figure. Details: [`../evals/FLARE_MODEL.md`](../evals/FLARE_MODEL.md).
- **Emergency check.** 70 of 70 is on phrases we wrote; **29 of 36** is on messages it had never seen. Give both.
- **Pattern Finder.** 39% of hidden food triggers, on simulated patients with realistic diary mistakes. Always say "simulated".

## 8. What is left

**For people, before the finals** (steps in the [checklist](portal/finals-day-checklist.md))

- Walk through the demo on a real phone, in Bangla and English, with one photo.
- Decide when to restore the three sample accounts.
- Call the support line shown in the self-harm message, to confirm its number and hours (Kaan Pete Roi, 09612-119911).
- Decide whether to correct the flare figure inside the app.

**After the finals**

- Parts B and C of [`improvement-plan.md`](improvement-plan.md), which has the evidence and size of each item. Good first ones: slow My Story (B1.1), a 3-day food test that can be started and tracked (B2.1), browser tests (B1.9).
- Retrain the flare model on the current dishes with fairer simulated flares, then update every place that shows the figure.
- Still never done: photo accuracy, review by a clinician, anything on real patients, sign-up for real users.
- Android app: add the "dish without a recipe" step, then make a new installable file.

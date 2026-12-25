# Congress Day: freeze, live test and day-of plan

For the finals on 26 Dec. Written 13 Dec. The demo itself is in [`demo-script-finals.md`](demo-script-finals.md); every number we say is in [`claims.md`](claims.md).

> **14 Dec, 11:59 BST:** the portal (video, self-judgement, submission text) locks. Confirmed on 14 Dec: the repo and the live app can still change until 26 Dec, so the freeze below applies. Self-judgement ticks are fixed at the lock, so anything ticked must be merged into `main` and deployed by then.

## 24 Dec: freeze

- **No new features after 24 Dec.** Only fixes for something the live test breaks, each as its own small PR with CI green.
- Merge or close every open PR before the freeze, so `main` is what judges see.
- After the last merge, check that Render and Vercel both deployed the latest commit (Render: **Events**; Vercel: **Deployments**, "Production").
- Re-read the front door once: `README.md`, [`docs/criteria-map.md`](../criteria-map.md), [`claims.md`](claims.md). Every claim needs a file, a command and a number, and none may describe something switched off.
- **Keep-alive workflow** ([`.github/workflows/keepalive.yml`](../../.github/workflows/keepalive.yml)): every 6 hours GitHub calls `/v1/docs` (which counts rows in Supabase) and runs the read-only Neo4j check, so neither free tier pauses. Check the **Actions** tab for green runs; a red run means something is down. It needs repository secrets `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` for the Neo4j part. Render still needs the 5-minute UptimeRobot ping.
- **Wake the free databases.** A free Supabase project pauses after a week without activity, and a free AuraDB instance pauses when idle. Open the Supabase dashboard and restore the project if it says paused (the live app keeps every record there). Open console.neo4j.io and resume the instance, then run `uv run --extra neo4j python -m happygut_pipelines.neo4j_sync --check` in `pipelines` (read-only).

## 25 Dec: full live test

> **So far on 25 Dec:** the script's quick version passed 16 of 16. **Still to do:** the full version, the phone walk-through, and Restore on the three accounts. Live Nusrat shows 109 logged days and a flare risk of 56 ("raised"); a fresh account three days before exams shows 67 ("high").

### 1. The script (5 minutes, on Windows)

```bash
cd services/api
uv run python -m happygut_api.live_check
```

It reads the three test passwords from the repo's `.env` (the same values as on Render; it never prints them) and checks:

| Check | What a failure means |
|---|---|
| API health and keys | A Render variable is missing: `DEMO_MODE`, the `TEST_PASSWORD_*`, `GEMINI_API_KEY`, `GROQ_API_KEY` or `LANGFUSE_*` |
| Model routes | A model is cooling down after errors (usually a free-tier quota) |
| Sign in, all three accounts | Password differs from Render, sign-in off, or an account locked (wait 5 minutes) |
| Nusrat's records | Her sample data was changed: sign in as her, **Settings → Restore original records** |
| Meal check (`kacchi biryani, borhani`) | Verdict and a model-written explanation; "template" means every explanation model failed |
| Ask HappyGut | A model-written answer; "template" means no assistant model answered |
| `/docs` open and live | `/docs` closed by its schedule, or a feature "off" (fix the key, or untick it in the self-judgement) |
| CORS | `CORS_ORIGINS` on Render doesn't exactly match the Vercel URL |
| Web pages `/`, `/docs`, `/about`, `/about/ai`, `/care`, `/ask` | Vercel deployment or `apps/web/vercel.json` |
| Web app points at this API | `VITE_API_URL` on Vercel isn't the Render URL |

`--quick` skips the meal check and the question (no model calls). Run the full version at least twice on the 25th: morning and evening.

### 2. By hand on a phone (20 minutes, two people)

1. Open the Vercel link on mobile data, not Wi-Fi.
2. Sign in as each test account. For each: one meal check, open **How this answer was made**, then sign out.
3. As Nusrat, follow [`demo-script-finals.md`](demo-script-finals.md) end to end with a timer. Note any number on screen that differs from the script.
4. Photo check: photograph a real plate (needs Gemini; typed meals work without it).
5. Switch to বাংলা on every main screen; look for any English left over.
6. Type a danger sign (for example "heavy bleeding") and check the escalation screen appears with no food advice.
7. Open `/docs`, `/about` and `/about/ai` without signing in.
8. Langfuse: the checks you just made appear under **Traces**.
9. Finally, sign in as each account and **Restore original records**, so judges start clean.

## 26 Dec: on the day

- **Keep the server awake.** Check the uptime ping (UptimeRobot or similar) is still running against `/v1/health`. Open the live link 15 minutes before your slot anyway.
- **Free-tier limits.** Each provider has a daily request limit (Groq's is about 1,000 a day for our models; Gemini's free tier also caps requests per day). Judges and the audience share them, so don't run test loops on the day. If a quota runs out, the router moves to the next model; if all are out, the app shows a fixed template explanation and the verdict is unchanged.
- **Google's models can be "overloaded"** (seen on 10 and 13 Dec). Explanations go to Groq first, so this mostly affects photos. If a photo fails, type the dishes instead: typed dish names need no model.
- **A server restart** (Render redeploys or wakes from sleep) clears the explanation cache, its counters on `/docs`, and any edits made on `/docs/admin`. Accounts and their records survive: they are in the database. Team details and section text in the code survive too. Don't redeploy on the day unless something is broken.
- **Backup:** the recorded video on the presenting laptop (offline copy) and screenshots in the deck. If the live link fails, switch to the video at the same timestamp and say so.
- **Who does what:** one person presents, one drives the app, one watches the live check output and Render logs on a laptop, ready to switch to the backup.

## If something fails, what to say

| What happens | Say |
|---|---|
| Explanation from the template | "The models are busy, so the app used its fixed explanation. The verdict never depends on a model." |
| Photo not read | "I'll type it instead: typed dish names don't need AI." |
| Slow first load | "The free server was asleep; it takes a minute." |
| A number differs from the slide | Read the screen. "Her sample diary moves forward every day; the cohort numbers are in our claims list." |

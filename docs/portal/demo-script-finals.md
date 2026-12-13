# Finals demo script: Nusrat's story in 3 minutes

For Congress Day, 26 Dec. Owner: Nusayba (presenter); Raiyan drives the app. Drafted 11 Dec. Every number below is in [`claims.md`](claims.md); re-read the on-screen numbers on the live link on 14 Dec, because Nusrat's screens are generated at server start.

**Setup:** live link open on a phone, mirrored, signed in as `nusrat@happygut.test`, language English (switch to Bangla once, at 2:10). Backup: the recorded video (same script) and screenshots in the slide deck.

| Time | Screen | Say (about this many words) |
|---|---|---|
| 0:00–0:20 | Slide: one photo of a Bangladeshi lunch | "In a survey of 255 British South Asians with IBD, 89% avoided foods to prevent a flare, and almost 60% sometimes didn't eat what their family ate. People guess their triggers, and guesses are often wrong. HappyGut learns them from your own diary." |
| 0:20–0:45 | **Check a meal** → type `kacchi biryani, borhani` | "Meet Nusrat: simulated, Crohn's disease, in remission. She types her lunch. Her verdict comes from a tested rule engine, not from AI, with the reasons and sources (read the label on screen; it depends on her diary). Open 'How this answer was made': one model read the text and another wrote the explanation. Every citation was checked, and the verdict used no AI." |
| 0:45–1:15 | **My patterns** → tile "Watch your patterns appear" → play the weeks | "Her diary is messy: forgotten dishes, a food she wrongly blames. Early on: nothing. Around week 10: onion and garlic, adding up across dal and curry, appear as likely (read the week on screen). At the end we reveal what we built into her: the app found it, and it ignored the milk tea she blamed 31 times." |
| 1:15–1:40 | Back → a dark day in the strip → "Why was this day worse?" | "Tap a bad day: a big onion/garlic total from dal and khichuri, and a late night at 2 am. The reasons are her own, ranked by her own model." |
| 1:40–2:10 | Tile "Test a food for 3 days" → onion/garlic | "A diary can't tell foods eaten together apart. So the app plans a check: three days with more, using her own dishes, and three without. Day 4 isn't counted. Here her simulated test confirms the link. Across 200 simulated patients, this test confirmed 63% of real triggers and cleared 70% of false ones." |
| 2:10–2:25 | Switch to বাংলা; diary → a dal row shows "স্বাভাবিক ≈ ১ বাটি" | "Everything is in Bangla, with Bangladeshi dishes and local portions: a bati of dal, a piece of fish." |
| 2:25–2:50 | Slide: the two charts (mistakes, learning curve) | "We tested this on 200 simulated patients with realistic mistakes. With every mistake on, it finds 39% of food triggers, up from 14% for our first version. Forgotten dishes and plainer food after a bad day hurt most. Food links take about two to three months; habits show up in one." |
| 2:50–3:00 | Slide: limits + next | "It's simulated, it's not a diagnosis, and a clinician review and a consented pilot come next. Thank you." |

## If something fails

- **Model busy or out of quota:** the router falls back to another model, or the explanation comes from a fixed template. Say: "the backup model answered; you can see it in the panel".
- **Live link down:** switch to the recorded video at the same timestamp.
- **Before the day:** run the live test in [`finals-day-checklist.md`](finals-day-checklist.md) (`uv run python -m happygut_api.live_check`).
- **Numbers differ from the script:** read the screen, not the script. The claims list has the cohort numbers; Nusrat's screens can shift if the server restarts with new code.

## Recording the backup video (14 Dec)

Record the phone screen while following this script, with the voice-over. Keep one take under 3:00. Upload it unlisted, put the link in `docs/portal/guide-checklist.md`, and keep a copy offline on the presenting laptop.

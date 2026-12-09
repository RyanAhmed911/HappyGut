# The 3-day food test: how it works and how well (roadmap F7)

A diary finds foods *linked* to worse days, but foods come together (onion and garlic are in most curries), so a diary link is a pattern, not proof. The food test is the next step: a short, planned check of one link, with the person's own dishes. This note records how it is designed, where the design comes from, and what it scores on simulated patients.

## The plan

| Days | What | Why |
|---|---|---|
| 1–3 "more" | Her usual meals, with dishes that carry the food. For a link from the **day's total** (onion and garlic adding up), the amount rises: one of her high days (80th percentile of her daily totals), a higher day (90th), then the most she ate in one day in her diary. For a link from **one strong dish** (a rich kacchi), one such dish a day | Reintroduction in the low-FODMAP diet tests one food over 3 days with a rising serve ([Monash FODMAP, Step 2: reintroduction](https://monashfodmap.com/documents/208/Monash_FODMAP_Resource_-_Step_2_Reintroduction.pdf); [practical tips](https://www.monashfodmap.com/blog/practical-tips-fodmap-reintroduction)). We never go past what she already eats |
| 4–6 "without" | Her usual meals, with dishes low in the food | Monash advises a 2–3 day break after a challenge; ours is the comparison phase |
| Day 4 | Not scored | Symptoms from day 3's food can still show the next day (the Pattern Finder's food window is the same day and the next) |
| All six days | Her **other** linked foods kept low | Otherwise the "more" days also carry another suspect and the test confirms the wrong food. Found the hard way: without this, a fibre test "confirmed" fibre because the fibre dishes also had onion |

The plan comes only from dishes in her own diary, rotated so the days differ.

**When it is not offered:** during a flare; for insoluble fibre and skins/seeds/nuts when she has a stricture (Constitution rule 4); with under 2 weeks of diary; for foods the diary doesn't link. The screen opens with "Before you start": ask the doctor or dietitian first, start after calm days and not during exams or travel, keep sleep and medicines as usual, stop if much worse, red-flag symptoms mean seeking care now, fill in the diary each day. It never says "safe", and it never touches medicines.

## How the result is read

The mean symptom index of days 1–3 is compared with days 5–6. The spread is her own: what her dose model (foods and habits together) leaves unexplained on non-flare days, as a robust standard deviation (median absolute deviation, floor 0.7 points). With a flat prior, P(true difference > 1 index point) decides:

- **Linked** if P ≥ 0.8,
- **Not linked** if P ≤ 0.3,
- **Unclear: repeat once** in between.

One point is the smallest difference we count. The cut-offs were chosen on simulated patients 0–199 (`--first 0`) and reported on patients 200–399, which they were not tuned on.

This is an N-of-1 comparison. If it's ever reported as a study, CENT 2015, the CONSORT extension for N-of-1 trials, is the reporting guide (Vohra et al., BMJ 2015;350:h1738, [PubMed 25976398](https://www.pubmed.gov/25976398/); [explanation and elaboration, BMJ 2015;350:h1793](https://www.bmj.com/content/350/bmj.h1793)). Our version is deliberately simple: one 3+3 block, not blinded, no repeated blocks, so it is a planned check, not a trial.

## How well it works (simulated)

`cd services/api; uv run python -m happygut_api.evaluate_food_test`: [`evals/FOOD_TEST.md`](../../evals/FOOD_TEST.md). For every food Pattern Finder v0.2 calls likely or possible after 120 days of a realistic ("hard mode") diary, the plan is built from the patient's logged dishes, six test days are simulated with the patient's hidden truth after two calm days, and the test is scored.

| Food flagged by the diary | Tests | Linked | Unclear | Not linked |
|---|---|---|---|---|
| Really a trigger | 112 | 71 (63%) | 37 (33%) | 4 (4%) |
| Not a trigger (a false link from the diary) | 237 | 13 (5%) | 59 (25%) | 165 (70%) |

So the test clears most of the diary's false food links (165 of 237) while wrongly clearing 4 real triggers in 112. The flip side: a third of real triggers come out "unclear" after one round, which is why the screen says "repeat once".

**Limits:** everything here is simulated; the simulated test person keeps to the plan, sleeps normally and logs every day; real symptom scores are noisier and real eating drifts. A live multi-day test flow (tracking the six days in the app) is after 15 Dec; for now the screen shows the plan and, for the simulated demo patients, their simulated test days.

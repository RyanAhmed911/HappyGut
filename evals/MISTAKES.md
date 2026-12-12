# HappyGut evaluation: diary mistakes and the learning curve

*200 simulated patients (patients 0-199), 120 days each, run 2026-12-11 with `uv run python -m happygut_api.evaluate_mistakes`. Simulated data only; no language model is involved. The run is deterministic.*

## 1. Which diary mistake hurts most

The same patients as hard mode (RESULTS.md section 1b): 173 hidden food triggers, each firing when the day's total dose of a food component passes a personal threshold. Each row switches on one mistake and nothing else; the last row is hard mode with every mistake on. "Found" means the Pattern Finder calls the food a likely contributor after 120 days. A false food link is a food called likely with no hidden effect behind it.

| Diary | v0.1 food triggers found | v0.2 food triggers found | v0.2, 95% interval | v0.2 false food links (patients) |
|---|---|---|---|---|
| No mistakes | 45 (26%) | 93 (54%) | 46%-62% | 12 (12) |
| Portion size logged wrong (30% of foods) | 45 (26%) | 79 (46%) | 38%-53% | 12 (12) |
| Forgotten dishes (12% of foods) | 36 (21%) | 76 (44%) | 36%-51% | 11 (11) |
| Wrong food blamed (30% of bad days) | 41 (24%) | 84 (49%) | 41%-56% | 18 (17) |
| A dish believed to be bad (40% of people) | 39 (22%) | 98 (57%) | 49%-65% | 15 (13) |
| Calm days skipped (10%) | 35 (20%) | 81 (47%) | 39%-55% | 13 (13) |
| Plain food after a bad day (40% of meals) | 32 (18%) | 76 (44%) | 36%-52% | 11 (11) |
| All of them (hard mode) | 24 (14%) | 67 (39%) | 32%-46% | 15 (15) |

- **Ranked by v0.2 food triggers found** (fewest first): forgotten dishes (12% of foods): 93 → 76 food triggers found; plain food after a bad day (40% of meals): 93 → 76 food triggers found; portion size logged wrong (30% of foods): 93 → 79 food triggers found; calm days skipped (10%): 93 → 81 food triggers found; wrong food blamed (30% of bad days): 93 → 84 food triggers found; a dish believed to be bad (40% of people): 93 → 98 food triggers found.
- **Wrong blame and food beliefs barely move v0.2** (84 and 98 against 93), because it ignores "bothered me" ticks and lets symptom scores decide; they cost v0.1 more (45 → 41 and 39). Mistakes that hide what was eaten (forgotten dishes, wrong portions, plainer food after bad days) cost both.
- Every row has small, normal and large portions, as in life; only the listed mistake changes. "Portion size logged wrong" is not part of hard mode, so the last row doesn't include it.
- Differences of a few triggers between rows are within the noise: compare the intervals.
- The interval is a 95% bootstrap interval over patients (2,000 resamples): the spread you would expect from a different set of 200 simulated patients, not an interval for real people.

## 2. Learning curve: how fast patterns appear

Hard mode (every mistake on), Pattern Finder v0.2 (the version the app uses), the diary cut at each week.

| Weeks of diary | Food triggers found | 95% interval | Patients with a food trigger who had one found | All contributors found (food and habits) | 95% interval | False food links |
|---|---|---|---|---|---|---|
| 2 | 0 of 173 (0%) | 0%-0% | 0 of 135 | 34 of 400 (8%) | 6%-12% | 0 |
| 4 | 1 of 173 (1%) | 0%-2% | 1 of 135 | 104 of 400 (26%) | 22%-31% | 1 |
| 8 | 28 of 173 (16%) | 11%-22% | 28 of 135 | 153 of 400 (38%) | 33%-43% | 5 |
| 12 | 53 of 173 (31%) | 24%-37% | 50 of 135 | 187 of 400 (47%) | 42%-52% | 18 |
| 16 | 57 of 173 (33%) | 26%-40% | 53 of 135 | 204 of 400 (51%) | 47%-56% | 18 |

Habits (late nights, stress, exam weeks) are found sooner than foods: they happen on many days and are logged without error, while a food trigger needs enough high-dose days, logged correctly, before the model is 95% sure.

## What this does and doesn't show

- It shows which logging mistakes the method is sensitive to, on data where the answer is known, so the app can ask about the right things (for example, prompting for forgotten side dishes).
- The mistake rates are our assumptions, not measured rates from real diaries.
- Nothing here is evidence about real patients.

Charts: `evals/charts/mistakes.svg`, `evals/charts/learning_curve.svg`.

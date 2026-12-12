# Evaluation: diary mistakes, learning curve and how to judge N-of-1 detection (stream C)

Team plan stream C (Zarin's area), done on 11 Dec. Questions:
- Which diary mistake hurts the Pattern Finder most?
- How fast do patterns appear?
- How should a per-person trigger finder be evaluated, and how do food-symptom apps report accuracy?

## What we built

- **`services/api/src/happygut_api/evaluate_mistakes.py`** writes `evals/MISTAKES.md`, `evals/mistakes.json` and the slide charts in `evals/charts/` (SVG and PNG, English and Bangla).
  - It uses the same 200 hard-mode patients as `evals/RESULTS.md` §1b–1c: food triggers fire on the day's total dose.
  - It switches on one diary mistake at a time, scores Pattern Finder v0.1 and v0.2 after 120 days, and cuts the full hard-mode diary at 2, 4, 8, 12 and 16 weeks.
  - Run time: about 11 minutes on 14 cores; deterministic.
- **New simulator switch:** `portion_misreport_rate` in `engine/src/happygut_engine/simulate.py`, for a food logged as a different portion size than was eaten.
  - It has its own random generator, so the days lived stay identical and only the log changes (test: `test_wrong_portions_change_the_log_not_what_was_eaten`).
  - Off by default, so every earlier result is unchanged.
- **Baseline: "no mistakes" still has small, normal and large portions**, because varying portions are real life, not a logging error. A first version used all-normal portions as the baseline. It found *fewer* triggers than the "portions vary" row (dose contrast helps), which made the chart confusing.

## Results (simulated; full tables in `evals/MISTAKES.md`)

| Diary | v0.2 food triggers found (of 173) |
|---|---|
| No mistakes | 93 (54%; 95% interval 46–62%) |
| Forgotten dishes, 12% | 76 |
| Plainer food after a bad day, 40% | 76 |
| Portion logged wrong, 30% | 79 |
| Calm days skipped, 10% | 81 |
| Wrong food blamed, 30% of bad days | 84 |
| Dish believed bad, 40% of people | 98 |
| All of them (hard mode) | 67 (39%), matching RESULTS.md §1c |

- **What hurts:** mistakes that hide what was actually eaten (forgotten dishes, wrong portions, plainer food after bad days) cost both versions. Wrong blame and beliefs cost v0.1 (45 → 41 and 39) but barely move v0.2, which ignores "bothered me" ticks.
- **Product consequence:** prompt for forgotten side dishes and portions, not for more ticks.
- **Learning curve (hard mode, v0.2):** food triggers found at 2, 4, 8, 12 and 16 weeks were 0%, 1%, 16%, 31% and 33%. Food and habits together were 8%, 26%, 38%, 47% and 51%.
- **Intervals:** 95% bootstrap over patients (2,000 resamples). It's the spread between different sets of 200 simulated patients, not an interval for real people.

## How to evaluate per-person detection: what we found

- **Report per-person errors, not only pooled recall.** Each person is tested on many candidate foods (13 components), so some false links are expected by chance. We report false food links and *the number of patients with at least one*, as in N-of-1 simulation work that reports type I error on null scenarios. Kaizer et al. simulated 1,000 patients with 5 candidate triggers and report that about 90 days found risk factors with odds ratio > 5 at ≥ 80% power. That is a medRxiv preprint, not peer reviewed: [10.1101/2020.04.28.20082339](https://medrxiv.org/content/10.1101/2020.04.28.20082339v1).
- **Use simulation with known truth, and model carry-over.** Percha et al., *JMIR* 2019 (e12641), show stochastic time-series simulation for designing N-of-1 studies with carryover and wash-in ([jmir.org/2019/4/e12641](https://www.jmir.org/2019/4/e12641)). Our simulator does the same in spirit: effects carry into the next day, and the food test skips day 4.
- **Reporting guide if it becomes a study:** CENT 2015, the CONSORT extension for N-of-1 trials (Vohra et al., *BMJ* 2015;350:h1738), which extends 14 CONSORT items to 25 items in total.
- **Tune on one set, report on another.** The food test's cut-offs were chosen on patients 0–199 and reported on 200–399. Pattern Finder v0.2 was chosen on the first 80 hard-mode patients and checked on patients 300–499 (RESULTS.md §1c).

## How food-symptom apps report accuracy

We searched for published accuracy of trigger detection in consumer food-symptom or IBD apps (11 Dec) and found none.
- **Store listings make claims without numbers.** mySymptoms says it helps "identify trigger foods". Some IBS apps list "trigger detection".
- **The one peer-reviewed review we found** compares IBD apps by feature, not by detection accuracy: Burton & Perler, "Mobile health technologies in inflammatory bowel disease: a narrative review", *BMC Gastroenterol* 2025, DOI 10.1186/s12876-025-04189-z.
- **What we can say:** "we found no published accuracy figures for app-based trigger detection; we publish ours, on simulated patients, with the code". That is a statement about our search, not a proof that none exist.

## Live link check (11 Dec)

- **Web:** https://happygut-web.vercel.app returns 200.
- **API:** https://happygut-api.onrender.com/v1/health returns 200 with `engine-v0.2`.
- **Not deployed yet:** the API is running the 8 Dec `main`. Story mode, "why was this day worse", the food test and the model router are on branches.
- **To deploy:** merge into `main`, then redeploy Render and Vercel. Set the Groq key on Render for the router. Then sign in with each judges' test account on a phone.

## Limits (one line for the slides)

Every number is from simulated patients whose mistake rates are our assumptions. The results show which mistakes the method is sensitive to, not how it performs on real diaries.

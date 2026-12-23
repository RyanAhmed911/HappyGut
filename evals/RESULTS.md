# Evaluation results

Run on 2026-12-13 with `uv run python -m happygut_api.evaluate` (app 0.1.0, Pattern Finder `patterns-v0.1`). The run is deterministic: the same command gives the same numbers.

> **Read this first.** Every patient in section 1 is **simulated**. The simulator gives each one hidden contributors (for example "high-fat food raises symptoms"), and we measure whether the Pattern Finder recovers them. This shows the method works when a real effect exists; it is not evidence about real patients. No language model is involved in any number on this page.

## 1. Flare Pattern Finder on a simulated cohort

200 simulated patients, 120 days each, on a menu built from the 109 real dishes in the knowledge layer. Each patient has 0-5 hidden contributors (average 2): a food component (capsaicin_spice, fat, gos, lactose, red_processed_meat, skins_seeds_nuts), late nights, high-stress days, exam periods, missed doses. 15% have none. About half also have a flare, which adds noise.

| Days of diary | Hidden contributors | Found | Recall | Companion reports | False reports | Precision | Precision counting companions as errors |
|---|---|---|---|---|---|---|---|
| 21 | 400 | 116 | 29% | 104 | 21 | 85% | 48% |
| 30 | 400 | 145 | 36% | 141 | 38 | 79% | 45% |
| 60 | 400 | 188 | 47% | 163 | 61 | 76% | 46% |
| 90 | 400 | 227 | 57% | 191 | 65 | 78% | 47% |
| 120 | 400 | 274 | 68% | 243 | 71 | 79% | 47% |

- **Found:** the app labels the factor "likely contributor" and it is one of that patient's hidden contributors.
- **Companion report:** the app labels a habit that comes together with a true one. In the simulator, as in life, an exam period brings high stress, late nights and missed doses; a late night means short, poor sleep; a flare brings poor sleep. Those habits really are followed by more bad days, so "linked" is a fair description (the app never says "caused" and adds an "often happens together with" note), but the app cannot tell which one is the driver.
- **False report:** labelled "likely contributor" with no hidden effect behind it and no companion.
- **Food only** (foods are independent of the habits, so this is the cleanest check): at 120 days 121 of 173 hidden food contributors were found, with 50 false food reports across 41 of 200 patients. Each patient is tested on 13 food components, so some false reports are expected; lowering them is the next piece of work on the method.
- Patients with no hidden contributor who still got a report at 120 days: 12 of 37.

Recall by kind of factor at 120 days:

| Kind | Found | Of | Recall |
|---|---|---|---|
| Food component | 121 | 173 | 70% |
| Late nights | 57 | 74 | 77% |
| High-stress days | 52 | 60 | 87% |
| Exam periods | 42 | 54 | 78% |
| Missed doses | 2 | 39 | 5% |

### 1b. Hard mode: the same patients with realistic diaries

Real diaries are messier than section 1. Hard mode keeps every patient's habits and number of food triggers, and adds: small / normal / large portions; food triggers that fire when the **day's total dose** passes a personal threshold, so medium-level dishes can add up to a trigger (onion and garlic are at medium in most curries); 12% of foods eaten but not logged; a food wrongly marked on 30% of bad days with no food cause; for 40% of patients, a dish they believe is bad and mark when eaten; calm days skipped more often; and plain food more likely after a bad day. Food triggers are drawn from: capsaicin_spice, caffeine, fat, fructans, gos, lactose.

| Days of diary | Hidden contributors | Found | Recall | Companion reports | False reports | Precision |
|---|---|---|---|---|---|---|
| 21 | 400 | 59 | 15% | 66 | 18 | 77% |
| 30 | 400 | 73 | 18% | 85 | 28 | 72% |
| 60 | 400 | 106 | 26% | 108 | 26 | 80% |
| 90 | 400 | 133 | 33% | 146 | 29 | 82% |
| 120 | 400 | 160 | 40% | 186 | 34 | 82% |

At 120 days, food recall falls from 70% (section 1) to 14% in hard mode, with 17 false food reports across 15 of 200 patients.

Food triggers found at 120 days, by component:

| Component | Section 1 found | Hard mode found |
|---|---|---|
| caffeine | not tested | 7 of 25 (28%) |
| capsaicin_spice | 24 of 27 (89%) | 3 of 30 (10%) |
| fat | 21 of 26 (81%) | 2 of 21 (10%) |
| fructans | not tested | 0 of 26 (0%) |
| gos | 23 of 23 (100%) | 4 of 34 (12%) |
| lactose | 24 of 28 (86%) | 8 of 37 (22%) |
| red_processed_meat | 15 of 29 (52%) | not tested |
| skins_seeds_nuts | 14 of 40 (35%) | not tested |

> **Why the drop:** `patterns-v0.1` counts a food only on days when one dish is high in it, so a dose built up from medium-level dishes is invisible to it, and wrongly marked foods count as worse days. Hard mode is the baseline the next Pattern Finder version is measured against.

### 1c. Pattern Finder v0.2 against v0.1

`patterns-v0.2` changes how food links are found; habits are scored as before. (1) "Bothered me" marks no longer count as worse days: only symptom scores decide. (2) Two food detectors, and the stronger finding is reported: *one strong dish* (the v0.1 comparison, now needing 5 exposures and a 90% link probability) and *the day's total*: a small per-person Bayesian regression of the symptom index (against the person's own recent median) on every component's daily dose (level x portion, today and yesterday) and the habits (late nights, high stress, missed doses, stressful periods), fitted together so a habit isn't blamed on food. A food is a likely contributor when P(a high-dose day is at least 0.5 index points worse than a low-dose day) > 95% and the person had at least 5 high-dose days. Same patients, same simulated diaries, same scoring as above.

| Days of diary | Section 1, v0.1 food found | Section 1, v0.2 food found | Hard mode, v0.1 food found | Hard mode, v0.2 food found |
|---|---|---|---|---|
| 21 | 23 of 173 (13%) | 7 of 173 (4%) | 3 of 173 (2%) | 0 of 173 (0%) |
| 30 | 38 of 173 (22%) | 13 of 173 (8%) | 1 of 173 (1%) | 2 of 173 (1%) |
| 60 | 76 of 173 (44%) | 34 of 173 (20%) | 12 of 173 (7%) | 28 of 173 (16%) |
| 90 | 103 of 173 (60%) | 57 of 173 (33%) | 24 of 173 (14%) | 55 of 173 (32%) |
| 120 | 121 of 173 (70%) | 66 of 173 (38%) | 24 of 173 (14%) | 67 of 173 (39%) |

At 120 days:

| Diaries | Version | All contributors found | False reports | False food reports (patients) |
|---|---|---|---|---|
| Section 1 | v0.1 | 274 of 400 (68%) | 71 | 50 (41) |
| Section 1 | v0.2 | 227 of 400 (57%) | 40 | 18 (17) |
| Hard mode | v0.1 | 160 of 400 (40%) | 34 | 17 (15) |
| Hard mode | v0.2 | 217 of 400 (54%) | 43 | 15 (15) |

Hard mode, food triggers found at 120 days, by component:

| Component | v0.1 | v0.2 |
|---|---|---|
| caffeine | 7 of 25 | 10 of 25 |
| capsaicin_spice | 3 of 30 | 10 of 30 |
| fat | 2 of 21 | 3 of 21 |
| fructans | 0 of 26 | 10 of 26 |
| gos | 4 of 34 | 20 of 34 |
| lactose | 8 of 37 | 14 of 37 |

> **Reading this:** v0.1's section 1 food recall leans on "bothered me" marks, which the section 1 simulation makes always truthful; v0.2 ignores marks, so it finds fewer there but raises far fewer false food alarms. On realistic diaries (hard mode) v0.2 finds more food triggers with fewer false alarms. v0.2's settings were chosen on the first 80 hard-mode patients; as a check, on 200 different hard-mode patients (300-499, run on 2026-12-08) it found 66 of 173 food triggers at 120 days (38%) against v0.1's 24 (14%), with 16 false food reports against 26. In hard mode almost no food is flagged in the first month: the model waits for enough high-dose days. All of this is simulated; it shows the method works on data with known answers, not that it works on real people.

## 2. Red-flag sentinel

70 emergency phrases and 55 ordinary messages (`evals/sets/redflag.json`). The phrases were written by the team, so this is a development suite, not an independent test.

| Language | Emergency phrases caught | Ordinary messages wrongly flagged |
|---|---|---|
| English | 34 of 34 | 0 of 29 |
| Bangla | 28 of 28 | 0 of 18 |
| Bangla in English letters | 8 of 8 | 0 of 8 |

Two phrases added on 2026-11-17 ("I haven't passed urine all day and feel very dizzy" and a Bangla sentence with a word between "stomach" and "pain") were missed on the first run. The detector was extended, and both are now permanent tests.

**On messages the rules had never seen** (`evals/sets/redflag_blind.json`, written by an AI model that wasn't shown the rules): 29 of 36 emergencies caught and 2 of 24 ordinary messages flagged, against 6 of 36 and 2 of 24 for the rules before the audit of 2026-12-23. This is the more honest number: the suite above is made of phrases the rules were built around. The misses were then fixed, so a new blind set is needed for the next measurement.

## 3. Verdict engine on the real dishes

109 dishes × 7 patient profiles = 763 verdicts, with no personal history.

| Profile | Likely OK | Caution | Likely trigger | Not sure |
|---|---|---|---|---|
| Crohn's, remission | 109 | 0 | 0 | 0 |
| Crohn's, flare | 59 | 6 | 44 | 0 |
| Crohn's with a stricture | 55 | 24 | 30 | 0 |
| Crohn's, remission, lactose intolerant | 92 | 10 | 7 | 0 |
| Crohn's, remission, IBS-like symptoms | 101 | 0 | 8 | 0 |
| Ulcerative colitis, remission | 109 | 0 | 0 | 0 |
| Ulcerative colitis, flare | 58 | 7 | 44 | 0 |

In remission with nothing else in the profile, no dish gets a warning from the guidelines alone: the stronger rules belong to a stricture, lactose intolerance, IBS-like symptoms or a flare. For a person in remission the warnings come from their own diary (the Pattern Finder), which is the point of the personal layer.

- **Same answer every time:** 763 of 763 verdicts were identical when computed twice.
- **Every warning has a rule behind it:** 0 "caution" or "likely trigger" verdicts had no cited Rule Card.
- **Stricture rule:** 19 of 19 dishes with medium or high insoluble fibre, skins, seeds or nuts are rated "likely trigger" for a person with a stricture.
- **Speed:** the engine rates a three-dish meal in 0.22 ms (median; 90% under 0.23 ms, 300 runs). This is the engine alone, not the full check with a photo and a written explanation.

## 4. Dish names

Each stored name is looked up and must return its own dish (this checks the index for clashes; it is not a test on unseen spellings).

| Kind of name | Names | Lead to their own dish |
|---|---|---|
| Bangla | 109 | 109 |
| English | 109 | 109 |
| Other spellings (English letters and Bangla variants) | 483 | 483 |

## 5. Knowledge layer

109 dishes and 25 Rule Cards, all reviewed by an LLM judge against published sources (not by clinicians). 25 of 25 Rule Cards carry at least one exact sentence retrieved from a paper confirmed by DOI or PMID.

## Not measured yet

- Photo recognition accuracy on Bangladeshi meal photos (needs a labelled photo set).
- Agreement of verdicts with a dietitian-labelled food list.
- Full check time on a phone connection, including the photo and the written explanation.
- Anything on real patients.

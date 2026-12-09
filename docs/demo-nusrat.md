# Demo guide: Nusrat's simulated diary (Pattern Finder v0.2)

Nusrat is a **simulated** patient (Crohn's disease, in remission). Her 4-month diary is generated at every server start by `happygut_engine.simulate` from settings in `services/api/src/happygut_api/demo.py` (`_config("cd_remission")`, seed `NUSRAT_SEED = 20`). We decide what is really true for her; the app never sees it. That lets anyone check that the app finds the right things.

## What is really true for her (hidden from the app)

| Hidden truth | How it works in the simulation |
|---|---|
| **Fat in one rich dish** upsets her | A dish high in fat (kacchi, rezala, fried food) raises her symptoms that day and a little the next |
| **Onion and garlic add up** | No single curry or dal is high in onion/garlic (fructans), but when the day's total reaches 5 (level × portion over every dish), symptoms rise. About 1 day in 3 |
| **Late nights** | Raise symptoms |
| **Exam weeks** | A small rise (smaller than the others) |
| **Milk does nothing** | But she *believes* milk tea upsets her: she drinks it most mornings and ticks "bothered me" on about half of her mildly worse days |

She also behaves like a real person:
- She eats small, normal and large portions.
- She forgets to log some dishes (38 over 4 months).
- On a few bad days she blames a random food.
- She eats plainer food after a bad day.
- She skips logging on some calm days (110 of 120 days logged).
- She has two flares, in mid-September and early November.

## What to check in the app

Start the servers (`docs/setup.md`), open http://localhost:5173 and sign in as `nusrat@happygut.test`.

| Where | What you should see | Which feature it shows |
|---|---|---|
| **Diary** (any past day) | Each food has **Small / Normal / Large**, and many days mix all three. Milk tea most mornings, often with a "bothered me" tick | Portions; a daily habit; a food belief |
| **My patterns → Likely contributors** | **Onion/garlic (fructans)**: "On days you had a lot of it overall, a worse day followed 25 out of 38 times. On low days: 9 out of 41." Bars read **High-amount days / Low-amount days** | The **day's total** detector: several medium dishes adding up. v0.1 called this *not linked*; it only saw 4 days with a "high" onion dish |
| | **Fat**: 12 of 17 days with a fatty dish were followed by a worse day, against 34 of 93 other days | The **one strong dish** detector |
| | **Late nights** and **poor sleep** | Habits, weighed together with food |
| **My patterns → Possible** | **Red meat**, marked "often happens together with fat" | Foods eaten together (kacchi has both); the app doesn't pretend to separate them |
| **My patterns → Not linked so far** | **Lactose**, even though she ticked milk tea **31 times** | "Bothered me" ticks are not proof; scores decide |
| Open the onion/garlic card | **Your last 110 diary days**: daily score as columns (dark = worse day), red marks under the days with a lot of onion/garlic; the marks cluster under the dark columns. **The last times**: e.g. "8 Dec · Red lentil dal (Large), Chotpoti (Small) · Worse that day". **Mostly from**: panta bhat, red lentil dal, khichuri. Then "Found from the day's total…" | Day-level evidence: what she ate, how much, and what followed |
| Open the late-nights card | The last times with bedtime and hours slept ("Bed at 2:26 am · 5.8 h sleep · Worse that day") | The same for habits |
| **My patterns → top card** | "What your diary says so far": onion/garlic, fat, late nights, poor sleep as likely. **Your hunches vs your diary**: milk tea "marked 31 of 91 times · No link found in your diary so far"; kacchi biryani "Linked in your diary: High-fat meals, High-fructan foods…" | Her own guesses checked against her diary |
| **Personal Gut Graph** | Inner ring = likely, middle = possible, outer = no link so far; foods left, habits right. Tap a dot: its card opens below | The overview |
| **What you can do next** | Keep logging, show the doctor's report, talk to a dietitian before cutting foods | The next step, and no push to over-restrict |
| **Patterns → ⓘ How it works** | Steps 2 and 3 describe day totals, portions and the combined model | |
| **Check a meal** (type `kacchi biryani`, then `masoor dal`, then `dudh cha`) | Kacchi 🔴 (fat). Masoor dal 🔴 (onion/garlic from her own history). Milk tea 🟢, despite her belief | Her learned links reach the meal verdict |
| **Check a meal → verdict** | Under the verdict: "We recognised what's in this meal", not a percentage | Honest confidence: it is about what's on the plate, not the chance of symptoms |
| **Diary → today** | "Your usual foods: tap to add": milk tea, soft rice-lentil porridge, white bread with her usual times. A past day asks "What did you eat that day?" | Less typing; nothing is added without a tap |
| **Today → flare outlook** | One score with its points ("+21 pts"); the ML model is folded under "Second opinion" | One outlook first, the model on request |
| **Food guide** | Grouped by verdict, six dishes each with "Show all"; the "From your diary" filter lists dishes whose verdict uses her diary | Her learned links in every dish |
| **Doctor's report → Questions for this visit** | Built from her record: linked foods and habits, blood days, missed doses, flares, a diet question; unticked ones don't print | Helps her talk to the doctor; no medicine advice |
| **My Gut → Remission and flare, side by side** | One table: e.g. stools per day 1.4 against 3.2, days with blood 3 against 9 | Periods kept apart, compared at a glance |
| **My patterns → Watch these appear, week by week** | Week 2: not enough diary. Week 8: late nights likely. Week 10: onion/garlic likely. Week 14: fat likely. Press play, then **Reveal the hidden truth**: fat, onion/garlic and late nights found; exam weeks not found; poor sleep and short sleep "come together with the real ones"; lentils, skins/seeds and fibre are false links; milk tea "doesn't, and the app didn't link it" | Story mode: the pattern appears over time, and the app is checked against the truth |
| **Today → "8 Dec was worse than usual"** (also the diary for 8 Dec, and "Why?" on pattern cards) | Score 6 against her usual 2. Onion/garlic about 36% (large red lentil dal, chotpoti; chicken curry the day before), red meat and fat from the kacchi the day before, late night (bed at 1:58) | Why was this day bad, from her own model |
| **My patterns → What you can do next → Plan a test** | Onion/garlic: days 1–3 with more (panta bhat, bhortas, momo), days 4–6 without, fat and the other suspects kept low, day 4 not counted. **Her test days (simulated)**: 2, 4, 5, then 2, 0, 1: **Linked**, 3.2 points higher | The food test, and the answer to "isn't this just correlation?" |
| **About → Realistic diaries: food triggers found** | Grey bars (previous version) against green bars (current version) for 21–120 days of diary | The before/after proof on 200 simulated patients |

## What the app gets wrong, and why that's fine to say

- **The Food guide leans cautious for her:** 69 of 109 dishes are "likely trigger". If a judge asks, say the verdict is graded and explained per dish, and the app sends her to a dietitian before cutting foods; showing how strong each diary link is comes next.
- **Exam weeks show as "not linked".** Their effect is small, and late nights during exams take part of the credit. With more diary weeks or a marked exam period it can still appear.
- **Some "possible" foods are not real triggers:** lentils and beans (GOS), skins/seeds, fibre. "Possible" means "watch this", not a finding. A "possible" from the day-total detector can only make a dish 🟡, never 🔴.
- It needed most of the 4 months to be sure about onion/garlic. That's the honest pace of learning from a diary, and why the 3-day food test exists.
- **The food test is simulated for her.** Her test days come from the same simulation with her hidden truth; a live six-day tracking flow is after 15 Dec. On 200 simulated patients one round confirms 63% of real triggers and leaves a third "unclear" (`evals/FOOD_TEST.md`).

## Same diary, old version

Running v0.1 on the same records: onion/garlic **not linked** (4 high days only), fat only **possible**, and her 31 milk-tea ticks counted as worse days, so two in three "other days" looked bad and every comparison was blurred.

## Changing the story

Edit `NUSRAT_TRUTH`, `NUSRAT_BELIEF`, `FRUCTANS_DAY_DOSE`, `NUSRAT_SEED` and `_config` in `demo.py`, restart the API, and check `services/api/tests/test_personal_api.py` still passes. A different seed gives a different but equally simulated 4 months; not every seed shows every feature this clearly (seed 20 was chosen because it does, with both the real and the test dish lists).

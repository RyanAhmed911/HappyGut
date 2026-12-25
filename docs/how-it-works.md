# How HappyGut works, from start to finish

Read this in order: each part builds on the one before. Technical words are explained when they first appear, and there is a glossary at the end. Everything here was checked against the code on 24 Dec 2026.

**Contents**

1. [The one idea](#1-the-one-idea)
2. [The whole system on one page](#2-the-whole-system-on-one-page)
3. [What happens when someone checks a meal](#3-what-happens-when-someone-checks-a-meal)
4. [The rule engine: how a verdict is decided](#4-the-rule-engine-how-a-verdict-is-decided)
5. [The diary: how answers become a score](#5-the-diary-how-answers-become-a-score)
6. [The Pattern Finder: how it learns one person's triggers](#6-the-pattern-finder-how-it-learns-one-persons-triggers)
7. [A full example: Nusrat and kacchi biryani](#7-a-full-example-nusrat-and-kacchi-biryani)
8. [The food test: checking a link on purpose](#8-the-food-test-checking-a-link-on-purpose)
9. [Flares: detecting them and estimating the risk](#9-flares-detecting-them-and-estimating-the-risk)
10. [The language models: reading and explaining](#10-the-language-models-reading-and-explaining)
11. [Research quotes (RAG)](#11-research-quotes-rag)
12. [Ask HappyGut](#12-ask-happygut)
13. [Dishes we don't know](#13-dishes-we-dont-know)
14. [Safety and privacy](#14-safety-and-privacy)
15. [How we tested it, and what we can't claim](#15-how-we-tested-it-and-what-we-cant-claim)
16. [Short answers for judges](#16-short-answers-for-judges)
17. [Glossary](#17-glossary)

---

## 1. The one idea

**AI reads and writes. Our own rules decide.**

A language model (like Gemini) is good at reading a photo or a sentence, and at writing a clear explanation. It is not good at giving the same medical answer every time. So we never let it decide whether a food suits someone. A rule engine, which is ordinary code with no AI, makes every verdict. The same input always gives the same answer.

---

## 2. The whole system on one page

```
MEAL CHECK
 text or photo
   → emergency check (rules)          danger sign? stop and point to care
   → remove personal details
   → language model reads the food
   → match it to our dishes
   → RULE ENGINE decides              ← uses what the diary has taught us
   → language model explains
   → guard checks the explanation
   → save and show

DIARY
 nightly answers
   → symptom score
   → Pattern Finder ("onion and garlic are linked to your worse days")
        → goes into the rule engine for the next meal check
   → flare detection and flare outlook
```

**There are three different kinds of "model".** Judges may mix them up, so keep them apart:

| Model | What kind | What it learned from | What it does |
|---|---|---|---|
| Pattern Finder | Statistics (Bayesian) | One person's own diary; fitted again when the diary changes | Finds that person's likely triggers |
| Flare model | Machine learning (LightGBM decision trees) | 200 simulated patients, trained once by us | Estimates the chance of a flare in 3 days |
| Gemini, gpt-oss, Gemma | Large language models | Already trained by Google and OpenAI; we did not train them | Read meals and write explanations |

**What it is built with:** a React app on Vercel, a Python server (FastAPI) on Render, a Postgres database on Supabase, and LangGraph, which runs the meal check as a fixed series of steps.

---

## 3. What happens when someone checks a meal

The steps are in `services/api/src/happygut_api/flow.py`.

1. **Emergency check.** Rules look for danger signs such as heavy bleeding. If one is found, everything stops, and no AI ever sees the message.
2. **Remove personal details.** Phone numbers, ID numbers, emails and names are replaced with labels such as `<PHONE>`. Photos lose their location data.
3. **Read the food.** If every item typed is exactly a dish name we know, no AI is used. Otherwise Gemini returns a structured list: dish name, portion and how sure it is.
4. **Match to our dishes.** The name is compared with our 109 dishes and their other spellings. A similar spelling isn't enough: it must also be the same food.
5. **Decide.** The rule engine gives each dish a verdict (part 4).
6. **Explain.** A language model writes the reason, using only the facts we give it (part 10).
7. **Guard.** Code checks the explanation. A bad one is rejected.
8. **Save.** The result is stored with the version of the engine, model and prompt used.

The app shows the dishes first, then the verdict, then the explanation, so the person isn't left waiting.

---

## 4. The rule engine: how a verdict is decided

The code is `engine/src/happygut_engine/verdict.py`.

### What a dish looks like to the engine
A dish is not just a name. It is a list of **13 components** that matter for the gut: fat, tough fibre, lactose, two groups of hard-to-digest sugars (fructans, mostly from onion, garlic and wheat, and GOS, mostly from lentils), sweeteners, excess fructose, chilli, alcohol, caffeine, skins/seeds/nuts, red or processed meat, and emulsifiers.

Each one has a level, and each level has a weight:

| Level | Weight |
|---|---|
| None | 0 |
| Low | 0.4 |
| Medium | 0.7 |
| High | 1.0 |

### Two scores for each component

**Guideline score: what published advice says.** It comes from 25 rule cards, each with its source.

```
guideline = severity (1 to 3) × weight × 1.3 if in a flare ÷ 3
```

**Personal score: what this person's diary says.** `p` is the Pattern Finder's probability that this component makes their days worse.

```
personal = (p − 0.5) ÷ 0.5 × weight
```

Why subtract 0.5? Because p = 0.5 means "no evidence either way", so it should add no risk. p = 1 means certain, so it adds full risk.

### Putting it together

```
risk of a component = the larger of the two scores
risk of a dish      = its worst component
verdict of a meal   = its worst dish
```

| Risk | Verdict |
|---|---|
| Below 0.35 | Likely OK |
| 0.35 to 0.65 | Caution |
| Above 0.65 | Likely trigger |

### Special cases
- **Strict rule:** for someone with a narrowed bowel (a stricture), tough fibre, skins, seeds and nuts always mean risk 1.0. Nothing in the diary can lower that.
- **Tolerated foods:** if the diary shows the person handles a component well (p of 0.2 or less, with enough days), its guideline score is multiplied by 0.6. Strict rules are never softened.
- **Little evidence:** with fewer than 3 days of evidence, the personal score is halved.
- **Not sure:** confidence is the lowest of three things: how sure the reading was, how well the name matched, and how much of the dish we know. Below 0.5, the app says "Not sure" instead of guessing.
- **Alternative:** the app suggests the lowest-risk "Likely OK" dish from that dish's own list of swaps.

---

## 5. The diary: how answers become a score

Each night the person answers short questions. The answers become a published symptom score, where higher is worse:

- **Crohn's disease: HBI.** General wellbeing (0–4) + stomach pain (0–3) + number of loose stools.
- **Colitis: SCCAI.** Stools by day and by night, urgency, blood and wellbeing.

Some items need a doctor's examination. We count those as 0 and say so in the app.

This number is the base for everything that follows. The app also stores what was eaten, portions, sleep, stress and missed doses.

---

## 6. The Pattern Finder: how it learns one person's triggers

The code is `patterns.py` and `dose_model.py` in `engine/src/happygut_engine/`.

### First: what is a "worse day"?
A day is worse if its score is at least **2 points above that person's own median over their last 14 logged days**. We compare people with themselves, because a score of 4 may be a good day for one person and a bad day for another.

### Why there are two detectors
Foods can cause trouble in two ways: one rich dish can do it, or small amounts can add up over the day. Each detector is good at one of these.

### Detector A: one strong dish
**Question:** after days with a dish high in fat, do worse days come more often than after other days?

1. Count the worse days that follow high-fat days (same day or the next), and those that follow the other days.
2. With few days, a simple percentage can mislead: 2 out of 3 is 67%, but it could be luck. So each rate is stored as a **Beta distribution**, a curve showing every plausible rate and how likely each is. More days make the curve narrower.
3. Draw 20,000 random pairs from the two curves and count how often the first rate is more than **10 percentage points** higher. That share is `p`.
4. It says "likely" only if p is above 0.90 with at least 5 such days.

The random draws always use the same starting number (a seed), so the result repeats exactly.

### Detector B: the day's total
**Question:** when this person eats more of something over the whole day, how many points does their score rise?

First, every day gets a dose for each component:

```
dose = level (1, 2 or 3) × portion (0.6 small, 1 normal, 1.5 large), added over all dishes
```

Then one equation is fitted to the whole diary:

```
score today − own usual score =
      effect × dose today          (for every component)
    + effect × dose yesterday      (for every component)
    + late nights + high stress + missed doses + stressful period
    + noise
```

This is **linear regression**: it finds the effect sizes that best match the diary. Two things make ours suited to this job:

- **Everything is fitted together.** If someone sleeps badly and eats fast food in exam week, looking only at food would blame the food. Fitting them together shares the blame fairly.
- **It is a ridge (Bayesian) regression.** Every effect starts at zero, and the data has to pull it away. With little data, effects stay small, so the app can't make big claims from a few days.

In matrix form:

```
effects     β = (XᵀX + 5I)⁻¹ Xᵀy
uncertainty   = σ² (XᵀX + 5I)⁻¹
```

`X` is the table of doses and habits, `y` is how far each score was from usual, `5` is the strength of the pull towards zero, and `σ²` is the size of the noise. The uncertainty lets us say "95% sure", not just "about 2 points".

It says "likely" only if it is more than 95% sure that the effect is larger than half a point. It needs at least 15 usable days.

### Choosing between them
The stronger finding is shown. Habits (sleep, stress, missed doses) use Detector A's method with a 0.80 limit.

### Two more design choices
- **"This bothered me" ticks are ignored.** People often blame the wrong food, so only the scores count.
- **Overlap warning.** If two things mostly happen on the same days, such as short sleep and late nights, the app says so.

### Features built on the same model
- **"Why was this day worse?"** splits one bad day into each factor's share from the equation, and shows the part it can't explain.
- **Story mode** runs the finder again week by week, using only what was known at that time.

---

## 7. A full example: Nusrat and kacchi biryani

Nusrat is one of our simulated test accounts, with 110 diary days. When we made her diary we hid two food triggers in it: **fat from one rich dish**, and **onion and garlic adding up over the day**. The app isn't told this. Here is what it found:

**Onion and garlic (found by Detector B).** Her score is about **4.5 points worse** on her high days than on her low days, give or take 1.2.

**Fat (found by Detector A).** Worse days followed **12 of 17** high-fat days, but only **34 of 93** other days. That gives **p = 0.90**. Detector B missed this one, because her fat trigger depends on one rich dish and not on the day's total. That is why we need both.

Now she types "kacchi biryani", which is high in fat (weight 1.0):

```
personal  = (0.90 − 0.5) ÷ 0.5 × 1.0 = 0.80
guideline = 1 × 1.0 × 1.0 ÷ 3        = 0.33
risk      = the larger one           = 0.80   → above 0.65 → Likely trigger
```

The reason shown is "personal", because her own diary decided it.

**The same dish for other people:**

| Person | Verdict | Why |
|---|---|---|
| Nusrat (Crohn's, no flare) | Likely trigger, 0.80 | Her own diary |
| Rafi (colitis, in a flare) | Likely trigger, 0.87 | Guideline for rich food in a flare: 2 × 1.0 × 1.3 ÷ 3 |
| Ayesha (Crohn's with a stricture) | Likely trigger, 1.0 | Strict rule |

To show **different** verdicts in a demo, use **shak bhaji**: Likely OK for Nusrat and Rafi, Likely trigger for Ayesha.

---

## 8. The food test: checking a link on purpose

A diary only shows what happens together. It can't prove a cause. The food test is the next step (`food_test.py`):

- **Days 1–3:** more of the suspect food, rising each day but never above what the person already eats.
- **Day 4:** without the food, but not counted, because effects can carry over.
- **Days 5–6:** without the food.

The two averages are compared, using how much this person's score normally jumps around:

```
P(the real difference is more than 1 point)
   0.8 or more  → linked
   0.3 or less  → not linked
   in between   → unclear, try again
```

It isn't offered in a flare, or for foods covered by the stricture rule.

On simulated patients it confirmed 63% of real triggers and cleared 70% of false links. It wrongly confirmed 5%.

---

## 9. Flares: detecting them and estimating the risk

### Is this a flare now?
The app proposes a flare when the score is 5 or more on at least 3 of 4 days in a row. It ends after 7 calm logged days. The person can accept or reject it, and their answer wins. In a confirmed flare, the rule engine uses the 1.3 multiplier.

### Main outlook: a points score (rules)
It runs from 0 to 100, and every point has a visible reason:

| Reason | Points |
|---|---|
| Scores rising above the person's usual | up to 32 |
| Their own triggers in the last 3 days | up to 40 |
| A stressful period coming, if linked for them | 10 |
| Missed doses | up to 12 |
| Already in a flare | 30 |

30 or more is "raised", and 60 or more is "high".

### Second opinion: the flare model (LightGBM)
The code is `services/api/src/happygut_api/flare_model.py`.

**Question it answers:** will a flare start in the next 3 days? It is only asked when the person is not already in one.

**How it works.** A decision tree is a series of yes/no questions: "Has the score risen by more than 2? Is an exam coming?" One small tree is weak. **Gradient boosting** builds many, each correcting the mistakes of the ones before it. Ours has **94 trees**. Their outputs are added up and turned into a probability.

**What it looks at:** 24 facts from the diary, such as today's score, the 3-day average, how fast it is rising, late nights, stress, missed doses, high-fat days and days since the last flare. It never sees future days.

**How it was trained:**

| Group | Patients | Used for |
|---|---|---|
| Training | 100 | Learning |
| Validation | 50 | Choosing the number of trees |
| Test | 50 | Checking the result |

Each simulated patient has 120 days. Patients are split, not days. If one person's days were in both training and testing, the model could simply remember that person and look better than it is.

**How it explains itself.** SHAP values split each prediction into exact contributions per fact. The app shows the top three that raise the risk.

**How to read its output.** On average, a flare starts within 3 days on only about 2% of days. So 5.4% already counts as "high" and 2.5% as "raised".

### How good is the flare model? Read this before quoting numbers
**AUC** measures ranking: 0.5 is guessing, and 1.0 is perfect.

| Tested on | Flare model | Points score |
|---|---|---|
| Food data from 18 Nov (used for training) | 0.658 | 0.558 |
| Food data on 24 Dec, with the dishes added since | 0.607 | 0.594 |

On today's data the two are basically tied. Training it again only gave 0.617. Other limits:

- It learned only from simulated patients with tidy diaries.
- Its most important fact is "days since the last flare". Part of that is a side effect of our simulator, which scripts at most one flare per patient.
- Most of its alerts are wrong. When it flagged the riskiest 10% of days, about 1 flag in 16 was right.

**So call it "an experimental second opinion". Don't say it beats the rules.**

---

## 10. The language models: reading and explaining

### Which model does what

| Job | First choice | If it fails or answers badly |
|---|---|---|
| Read a photo or typed meal | Gemini Flash-Lite | Other Gemini, Gemma or gpt-oss models |
| Write the explanation | gpt-oss-20b | gpt-oss-120b, Gemini Flash, Gemma |

We chose them by testing. For explanations, 12 of 12 drafts from gpt-oss-20b passed our checks, against 1 of 12 from Flash-Lite.

### The router
The router (`router.py`) sends each job to its model:
- **If a model fails** (free limit reached, too slow), the next one is tried, and the failed one is skipped for a while.
- **If a model answers badly**, a stronger one is tried.

### How we stop made-up explanations
1. **It only gets an evidence packet:** the dish's components, the rule cards that apply, the person's own diary facts and one research quote. Each has an ID.
2. **It must cite those IDs.**
3. **The guard checks the text** (`guard.py`). It rejects unknown citations, "safe", "caused", medicine words, false comfort, its own verdict, or the wrong language.
4. **A rejected draft goes to a stronger model.** If that fails too, a fixed template is used.

The verdict on screen always comes from the rule engine, so a bad explanation can't change it.

---

## 11. Research quotes (RAG)

RAG (retrieval-augmented generation) means finding real text first, then letting the model use it.

1. We split 30 free-to-reuse papers into 842 passages.
2. **Keyword search (BM25)** finds passages with the same words, and rare words count more.
3. **Meaning search (embeddings)** turns each passage into 768 numbers. Passages with similar meaning have similar numbers, so "dairy" can match "lactose".
4. **The two lists are merged:** each passage gets 1 ÷ (60 + its position) from each list, added up. Passages high in both lists win.
5. Code picks the best sentence. **Quotes are copied from the paper, never written by AI.**

The search uses the diagnosis and the food component, never the person's own words.

In our test, a useful passage was in the top 5 for **82%** of questions, against 73% with keywords alone. We also built a graph version (Graph RAG). It scored 79%, so we didn't use it.

---

## 12. Ask HappyGut

People can ask questions such as "Why was Tuesday bad?"

1. The emergency check runs first. Medicine questions get a fixed "ask your doctor" reply.
2. A model picks one of six read-only tools, such as the diary day, patterns, or papers.
3. **Our code runs the tool and gets the facts.** The model can't choose whose records are read.
4. A second model writes the answer from those facts.
5. A check rejects any answer with a number that isn't in the facts.

It picked the right tool for 24 of 24 test questions.

---

## 13. Dishes we don't know

If someone types "steak" and we have no recipe:

1. A model suggests the usual ingredients.
2. **The person checks and corrects the list.**
3. Our table of 120 ingredients gives each one its levels. The highest level wins, deep-frying means high fat, and two medium sources of fat count as high.
4. The normal rule engine decides.

It is careful on purpose. If any ingredient is unknown, it never says "Likely OK". If one level more would make the dish a trigger, it says "Caution".

We tested it by pretending our own dishes were unknown: 0 of 133 likely triggers were shown as "Likely OK". It was stricter than our reviewed verdict 28% of the time.

*Live since 24 Dec. The Android app doesn't have it yet.*

---

## 14. Safety and privacy

- **Emergency check:** rules in English, Bangla, and Bangla written in English letters. It caught 29 of 36 emergency messages it had never seen, so call it a safety net, not a guarantee.
- **Wording:** the app never says "safe" or "caused", and never advises on medicine doses.
- **Privacy:** personal details are removed on our server before any language model sees the text. The verdict and the pattern learning don't use a cloud AI at all.
- **Database:** row-level security keeps each person's records separate. People can export or delete their data.
- **Limits:** 60 AI requests an hour per visitor, but never for danger signs.

---

## 15. How we tested it, and what we can't claim

**Why simulated patients?** No public dataset has daily diaries of food, sleep and stress for people with IBD. With simulated patients we choose the hidden triggers ourselves, so we can check whether the app finds them.

For the Pattern Finder we made the diaries messy on purpose: forgotten dishes, wrong blame, different portions and skipped days.

| What we tested | Result |
|---|---|
| Same input gives the same verdict | 763 of 763 |
| Hidden food triggers found, messy diaries, 120 days | 39% (first version: 14%) |
| False food links | 15 across 200 patients |
| Typed meals read correctly | 30 of 30 English, 29 of 30 Bangla |

Food links take time: almost none appear in the first month, and most need two to three months.

**What we can't claim**
- Nothing has been tested on real patients.
- No doctor has validated it. An AI judge reviewed our dishes and rules against published papers.
- We haven't measured how accurate photo reading is.
- Dish levels are for a typical recipe, not the exact plate.

Every number and its source is in [portal/claims.md](portal/claims.md). The flare model row there still shows the November result.

---

## 16. Short answers for judges

**"Explain it in 30 seconds."**
Language models only read the food and write the explanation. A fixed rule engine decides, using published guidance and what a Bayesian model has learned from that person's own diary. A small machine learning model adds an experimental flare estimate. It was tested on simulated patients, so the next step is a real pilot.

**"Why not just ask ChatGPT?"**
It can give a different answer each time, it doesn't know your diary, and it can't show which rule it used. Ours gives the same answer every time, uses your own history and shows its sources.

**"Isn't this just correlation?"**
Yes, and the app says "linked to", never "caused". That's why we built the food test, which checks one link on purpose.

**"Why Bayesian statistics?"**
One person gives very little data. Bayesian methods show how unsure we are and don't make big claims from a few days.

**"Why not a neural network for triggers?"**
One person has about 100 diary days. That is far too few for a neural network, and nobody could see why it blamed a food.

**"Only 39% of triggers found?"**
Those were messy diaries on purpose, with forgotten and wrongly blamed foods. We chose to miss some triggers over blaming foods wrongly, because a false link can make someone stop eating something healthy.

More questions are in [portal/hard-questions.md](portal/hard-questions.md).

---

## 17. Glossary

| Word | Meaning |
|---|---|
| **AUC** | How well a model ranks risky days above calm ones. 0.5 is guessing, 1.0 is perfect |
| **Bayesian** | Statistics that start from a cautious belief and update it with data, keeping track of how unsure we are |
| **Beta distribution** | A curve showing how likely each possible rate is, given what we counted |
| **BM25** | A standard way to rank texts by matching words |
| **Embedding** | A list of numbers that stands for the meaning of a text |
| **Flare** | A period when IBD symptoms are active |
| **Gradient boosting** | Many small decision trees, each correcting the ones before |
| **HBI / SCCAI** | Published symptom scores for Crohn's disease / ulcerative colitis |
| **LangGraph** | A tool for running an AI process as fixed steps |
| **LightGBM** | A fast version of gradient boosting |
| **Median** | The middle value; a few extreme days don't move it much |
| **RAG** | Finding real source text first, then letting a model use it |
| **Regression** | Finding how much each factor changes a result |
| **Ridge** | A pull towards zero that stops small data from giving big effects |
| **SHAP** | A method that splits a prediction into each input's exact share |
| **Stricture** | A narrowed part of the bowel, where tough fibre can cause a blockage |

# Evidence for the pitch: the problem, people's food beliefs, data law, competitors (stream D)

Team plan stream D research, done on 11 Dec. Each source was opened (abstract or full text) on that day. "Abstract only" means we could not read the full paper; quote nothing beyond the abstract.

## 1. People with IBD restrict food on their own beliefs

- **Crooks B, Misra R, Arebi N, Kok K, Brookes MJ, McLaughlin J, Limdi JK.** "The dietary practices and beliefs of British South Asian people living with inflammatory bowel disease: a multicenter study from the United Kingdom." *Intest Res* 2022. DOI 10.5217/ir.2020.00079, PMC8831772 (open access, CC BY-NC). Abstract:
  - 255 British South Asians with IBD; "63% felt diet had previously triggered disease relapse".
  - "Eighty-nine percent avoided certain dietary items in the belief that this would prevent relapse."
  - "Almost 60% of participants avoided eating the same menu as their family, or eating out, at least sometimes".
  - The most avoided were spicy and fatty foods, carbonated drinks, milk products, alcohol, coffee and red meat.
  - **The closest published population to ours**: South Asian food, though living in the UK, not Bangladesh.
- **Same group, older-onset IBD** (*Eur J Gastroenterol Hepatol* 2021, DOI 10.1097/meg.0000000000002130; abstract only). 137 people: 43% believed diet could trigger relapse and 68% avoided foods.

## 2. People's own food blame is often wrong

- **Pearson DJ, Rix KJ, Bentley SJ.** "Food allergy: how much in the mind? A clinical and psychiatric study of suspected food hypersensitivity." *Lancet* 1983. DOI 10.1016/s0140-6736(83)92707-1, PMID 6134048 (abstract only).
  - 23 patients who attributed symptoms to food allergy were tested with exclusion diets and provocation tests; "Hypersensitivity to ingested substances was confirmed in 4".
  - Allergy clinic, not IBD.
  - **Correction:** the team plan said "3 of 42, Pearson 1993". We found no such paper; use **4 of 23 (1983)**.
- **Why it matters for us:** this is the reason "bothered me" ticks don't count as proof in Pattern Finder v0.2, and the reason for the food test. In our simulation, Nusrat ticks milk tea 31 times with no real effect, and the app doesn't link it.

## 3. Guidelines on diet in IBD

- **ESPEN guideline on Clinical Nutrition in IBD**, 2023 update: Bischoff SC et al., *Clin Nutr* 2023, DOI 10.1016/j.clnu.2022.12.004, PMID 36739756. Our Rule Cards cite guideline sentences retrieved and checked one by one (`data/seeds/rule_cards/`). Quote only those, not summaries.
- **ECCO consensus on dietary management of IBD** (2025). Found, but not read in full; don't quote it until someone reads it.
- **Our position on stage:** "Guidelines don't support blanket exclusion diets. Our app finds personal links, and suggests checking one with a clinician before cutting anything." Check that sentence against a Rule Card before using it.

## 4. Bangladesh's data protection law

- **Personal Data Protection Ordinance, 2025.** Approved by the council of advisers on 9 October 2025; gazette notifications reported on 9 November 2025 ([Prothom Alo](https://en.prothomalo.com/bangladesh/government/teeopu4dfv)).
- **What [The Daily Star](https://www.thedailystar.net/tech-startup/news/bangladeshs-personal-data-protection-ordinance-2025-key-takeaways-4015401) reports (21 Oct 2025):**
  - Health is sensitive personal data, and "Processing such data requires explicit consent and heightened security measures".
  - Consent must be "specific, freely given, and clearly communicated" and can be withdrawn at any time.
  - Transfer abroad is allowed only if the receiving country or organisation "guarantees equivalent protection standards".
  - Penalties go up to seven years or BDT 20 lakh.
  - Some sections take effect 18 months after the gazette.
- **Prothom Alo:** rights to "access, correct, delete, and restrict automated decisions".
- **Not verified:** the gazette text itself, because the mirrors we found blocked downloads. Reports of a 2026 Act or amendment are also unconfirmed.
- **Used in:** [`../portal/consent-draft.md`](../portal/consent-draft.md).

## 5. Competitors

- **Burton AM, Perler BK.** "Mobile health technologies in inflammatory bowel disease: a narrative review." *BMC Gastroenterol* 2025, DOI 10.1186/s12876-025-04189-z, PMC12363004 (CC BY-NC-ND). It reviews the most studied and popular IBD apps by what they do (symptom and food tracking, messaging clinicians, nutritionists, mental health, education). Read the full text before naming apps on a slide.
- **App stores:** food-symptom diaries (mySymptoms and several IBS trackers) promise to "identify trigger foods" without published accuracy. We found no app with Bangladeshi dishes or Bangla.
- **Our three differences, each checkable:**
  - Bangladeshi dishes in Bangla.
  - Personal links tested on a simulated cohort with published numbers and code.
  - A planned food test instead of an open-ended diary.

## 6. Still to do (people work, not research)

- Prices in BDT, first clinics and proof of demand (Nusayba with Tajvi).
- An NRB or international collaborator with a named role (judging criterion 5).
- Clinician call and usability test: kit in [`people-tests.md`](people-tests.md).

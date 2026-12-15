# HappyGut business model, adoption and market validation (Bangladesh first)

Written 12 Dec 2026 for the finals (judging criteria 3 and 5). Every number has a source at the end; numbers marked *estimate* are our own arithmetic from stated assumptions. Prices in BDT; we use about **BDT 122 per USD** (check the day's rate before quoting).

## 1. In one paragraph

HappyGut can't stay free: every meal check calls paid AI models, and health data should not run on free tiers that may use requests to improve the provider's products. We run it as **freemium with a monthly subscription paid by bKash**, with safety features free for everyone, plus **clinic plans** that give a hospital's IBD patients the paid tier and give doctors a pre-visit report. At **BDT 149 a month**, less than a quarter of one gastroenterologist visit, a paying user costs us about BDT 40 to serve, so each subscriber covers their own cost several times over. We start with gastroenterologists in Dhaka, then the Bangladeshi diaspora in the UK, where the same food and the same disease meet.

## 2. Why it can't be free: what one user costs us

**Today** the prototype runs on free tiers (Google AI Studio, Groq, Render, Vercel, Supabase). That works for a demo, not for patients:
- **Limits.** The free embedding quota is 1,000 texts a day (we hit it on 11 Dec); free models are overloaded at peak times (Gemma 4 took up to 90 s per call on 11 Dec).
- **Privacy.** On free tiers, providers may use requests to improve their products. We already remove names before any AI call, but paid tiers are the right home for health data.
- **Reliability.** A free server sleeps after 15 idle minutes and takes about a minute to wake; a free Supabase project pauses after a week without activity. Records are kept in Postgres, so nothing is lost, but a paid tier removes the wait.

**Cost per meal check on paid tiers** *(estimate)*:

| Step | Model | Tokens (assumed) | Price per 1M tokens | Cost |
|---|---|---|---|---|
| Read the meal | Gemini Flash-Lite | 2,000 in, 300 out | $0.25 in, $1.50 out | $0.00095 |
| Write the explanation | gpt-oss-20b on Groq | 3,000 in, 1,200 out (with reasoning) | $0.075 in, $0.30 out | $0.00059 |
| Paper search, verdict, red flags | none (runs on our server) | — | — | $0 |
| **Typed meal check** | | | | **≈ $0.0016 (BDT 0.19)** |
| Photo adds about 1,100 image tokens | | | | ≈ +$0.0003 |

**Cost per user per month** *(estimate)*:

| | Free user | Plus user |
|---|---|---|
| Meal checks | 1 a day, typed: 30 × $0.0016 = $0.05 | 3 a day, some photos: 90 × $0.0018 = $0.16 |
| "Ask HappyGut" questions | — | 40 × ~$0.002 = $0.08 |
| Diary, patterns, food test, report | $0 (no AI) | $0 (no AI) |
| Hosting share at 1,000 users (paid Render, Supabase Pro, Vercel Pro ≈ $70/month) | $0.07 | $0.07 |
| **Total** | **≈ $0.12 (BDT 15)** | **≈ $0.31 (BDT 38)** |

The expensive parts of HappyGut (the Pattern Finder, the food test, the verdict) run without any AI model, so costs stay low as people use it more.

## 3. Who pays, and how much

| Plan | Who | Price | What it includes |
|---|---|---|---|
| **Free, forever** | Anyone | BDT 0 | Red-flag safety stop, stricture rule, 1 typed meal check a day with its verdict and evidence, the nightly diary, medicines and test reminders, download/delete my data. **Safety is never behind a paywall** |
| **HappyGut Plus** | Patients, or a family member for them | **BDT 149 / month**, or **BDT 1,490 / year** (2 months free). 30-day free trial | Unlimited meal checks and photos, My patterns (Pattern Finder, story mode, "why was this day worse?"), the 3-day food test, flare outlook with the ML second opinion, the doctor's report, "Ask HappyGut" |
| **Plus for 2** (family) | A parent with a child with IBD, or a couple | BDT 249 / month | Two profiles, one payment |
| **Gift Plus from abroad** | Family members abroad paying for someone at home | £3.99 / $4.99 a month, paid by card | Plus for one person in Bangladesh. Bangladeshis abroad already send money home through bKash (Tk 20,000 crore through bKash alone in 2025) |
| **Diaspora Plus** | Bangladeshis in the UK, US, Middle East | £3.99 / $4.99 a month | Same as Plus, with local units and currency. International IBD diary apps charge about $9.99 a month and know no Bangladeshi dishes |
| **HappyGut Clinic** (main B2B plan) | Gastroenterology departments, private hospitals, IBD clinics | From **BDT 8,000 / month** for up to 50 patients (≈ BDT 160 a patient), then BDT 120 a patient | Plus for every enrolled patient, pre-visit reports before each appointment, flags for weight loss and red-flag days. Needs a clinician view of the reports (on the roadmap; today the patient prints or shows the report) |
| **Patient-support sponsorship** | Companies that make IBD medicines | Pays for Plus seats for a clinic's patients | Neutral dose reminders already in the app. **Rules:** no brand names or advertising in the app, the sponsor never sees personal data, the sponsorship is shown to the patient, and verdicts and advice never change |

**Why BDT 149 is the right level for Bangladesh:**
- **Against what people already pay:** one gastroenterologist visit in Dhaka costs BDT 500–1,000 (doctor directory listings); a month of mesalazine at 2.4 g a day costs roughly BDT 1,300–1,400 at about BDT 7–8 a 400 mg tablet. Plus is about a tenth of the medicine and a fraction of one visit.
- **Against local digital health:** online consultations start at BDT 99 per call, and health plans at BDT 99–199 a month, so BDT 149 is a familiar price.
- **Out-of-pocket reality:** households pay about 79% of health costs themselves (BIDS 2024), so price must stay low and the free tier must stay useful. That is why the clinic and sponsorship plans exist: so patients who can't pay still get Plus.

**How people pay:**
- **bKash subscription payment:** bKash auto-charges a fixed amount each cycle, with an SMS before every charge (bKash terms). bKash has about 82 million registered customers.
- **Also:** Nagad, cards, and Google Play billing for the Android app.
- **Clinics:** invoice and bank transfer.

## 4. Unit economics *(estimate)*

| | Plus (monthly) |
|---|---|
| Price | BDT 149 |
| Payment fee (assume ~2%) | ≈ BDT 3 |
| Cost to serve (§2) | ≈ BDT 38 |
| **Contribution per subscriber** | **≈ BDT 108 a month (~72%)** |
| Free users carried per subscriber at break-even | each free user costs ≈ BDT 15, so one subscriber pays for about 7 free users |

**Break-even example:** if fixed costs (people, clinical review, compliance) are BDT 2,00,000 a month, we need about **1,850 Plus subscribers**, or about 25 clinics at BDT 8,000, or a mix. Change the fixed costs and the formula is the same: fixed costs ÷ BDT 108.

## 5. The market

| Market | Size | Why it's ours |
|---|---|---|
| **People with IBD in Bangladesh** | GBD 2023: age-standardised IBD prevalence **54.83 per 100,000** in 2023, up from 40.70 in 1990. Applied to about 170 million people, that is roughly **90,000 people** *(estimate)*; about half the country uses the internet (BBS 2025) | In 2023 Bangladesh had the **highest age-standardised IBD burden (DALY rate 24.58 per 100,000) of 34 Asian countries**, and the highest for ulcerative colitis (GBD 2023). No app knows Bangladeshi food or speaks Bangla |
| **Bangladeshi diaspora** | 644,900 people of Bangladeshi ethnicity in England and Wales (Census 2021); more in the US, Canada and the Middle East | In East London, ulcerative colitis among Bangladeshis rose from about 2.4 to 8.2 per 100,000 a year (1981–89 vs 1997–2001). 63% of British South Asians with IBD felt food triggered a relapse, and 89% avoided foods (Crooks 2022) |
| **Next: irritable bowel syndrome** | Studies in Bangladesh find IBS common in students and in urban communities | The same diary, food knowledge and Pattern Finder apply; only the Rule Cards change |
| **Next: other South Asian cuisines** | India, Pakistan, Sri Lanka | Dishes and languages are data files; adding a cuisine is adding seeds, not code |

## 6. Adoption strategy

**Phase 1 (Jan–Mar 2027): doctors first, in Dhaka**
1. **Doctors recommend it.** IBD patients already see a gastroenterologist; a doctor saying "keep this diary and bring the report" beats any advert. We give 3–5 gastroenterology departments a free 3-month HappyGut Clinic pilot. Start with Bangladesh Medical University's gastroenterology and paediatric gastroenterology departments (which already hold World IBD Day events), then private hospitals with gastroenterology services (Evercare, Square, Labaid, United).
2. **What the doctor gets:** a one-page pre-visit report instead of a patient's vague memory; flags for weight loss and red-flag days. This saves time in a short visit.
3. **What the patient gets at the clinic:** a QR code on the prescription or appointment card that opens HappyGut with the clinic's Plus seat already active.

**Phase 2 (Apr–Jun 2027): patients bring patients**
4. **World IBD Day (19 May):** a joint campaign with the pilot hospitals, in Bangla.
5. **A Bangla patient community.** We found no Bangladeshi IBD patient group online; South Asian ones exist (IBDesis, the South Asian IBD Alliance) but don't list Bangladesh. We start a moderated Bangla Facebook group, "Crohn's & Colitis Bangladesh", with doctors as advisers, and join the South Asian IBD Alliance as its Bangladesh link.
6. **Where people buy medicine.** Mesalazine is sold through online pharmacies (Arogga, ePharma, MedEasy); a "track how food affects you" card with a QR in IBD medicine orders reaches patients at the right moment.
7. **Telemedicine partners.** DocTime, Sebaghar and LifePlus already run online consultations; HappyGut's report can be shared with any doctor.

**Phase 3 (from Jul 2027): diaspora and beyond**
8. **UK:** through Crohn's & Colitis UK's South Asian work, IBDesis, and the NHS study of Bangladeshi patients' experiences of IBD (its researchers are natural partners).
9. **Gift Plus:** families abroad paying for parents at home, using the remittance habit.
10. **IBS and other South Asian cuisines** once the IBD product is proven.

**What keeps people using it:**
- the nightly diary takes about 2 minutes, with usual foods as one-tap chips;
- a reminder at their chosen time;
- story mode shows that patterns need about 8 weeks (food links appeared around week 8 in our simulated learning curve), so people know why to keep going;
- it works as a light web app on cheap Android phones, in Bangla.

**Adoption KPIs:**

| KPI | Target, first pilot |
|---|---|
| Patients enrolled per pilot clinic in 3 months | 30 |
| Diary kept on 4+ days a week, at week 8 | 50% of enrolled patients |
| Free → Plus conversion (outside clinics) | 5% |
| Doctors who say the report saved time | 3 of 5 |
| Monthly cancellation of Plus | under 8% |

## 7. Market validation

**What we have (12 Dec):**
- **Published demand signals:**
  - 63% of British South Asians with IBD think food triggered a relapse, and 89% avoid foods to prevent one (Crooks 2022, n = 255).
  - People's own food blame is often wrong: food hypersensitivity was confirmed in 4 of 23 people who blamed food (Pearson 1983).
  - IBD diary apps abroad charge about $9.99 a month (mySymptoms, Crohn's Tracker) and none support Bangla or Bangladeshi food.
- **Burden data:** Bangladesh has the highest age-standardised IBD DALY rate in Asia (GBD 2023).
- **What we don't have yet:** our own survey answers, interviews or letters of interest. This section is the plan to get them, starting now.

**In the next 48 hours (before the 14th):**
1. **A 3-minute survey** (below) posted on Google Forms in Bangla and English. Channels:
   - Bangladeshi health and gut-health Facebook groups;
   - IBDesis;
   - university groups;
   - family WhatsApp groups (ask people to forward it to anyone with Crohn's, colitis or long-term stomach problems).

   **Target: 30+ answers.** Report the honest count on stage.
2. **The clinician call** (kit in `docs/research/people-tests.md`), ending with: "Would your department try it free for 3 months?" Record a yes as a letter of interest (template below).
3. **Five usability tests** with the kit already written.

**Survey (English; Bangla version below)**
1. Do you or someone in your family have Crohn's disease, ulcerative colitis, or long-term stomach or bowel problems? (Crohn's / Ulcerative colitis / IBS / Other long-term problem / No)
2. Has a doctor ever told you to avoid certain foods, or to find out which foods bother you? (Yes / No / Not sure)
3. Do you avoid any foods because you think they cause symptoms? Which ones? (free text)
4. How sure are you that those foods are the cause? (1 not sure – 5 very sure)
5. Have you ever kept a food or symptom diary? (Yes, on paper / Yes, in an app / No)
6. Would you use an app in Bangla that checks Bangladeshi food for you and learns which foods are linked to your bad days? (Definitely / Probably / Not sure / No)
7. Would a one-page report for your doctor help your visits? (Yes / Maybe / No)
8. At what monthly price would it be **too cheap** to trust? (BDT)
9. At what monthly price would it be **a bargain**? (BDT)
10. At what monthly price would it be **getting expensive**, but you'd still consider it? (BDT)
11. At what monthly price would it be **too expensive**? (BDT)
12. How would you pay? (bKash / Nagad / Card / Someone abroad would pay / I wouldn't pay)
13. May we contact you for a short test of the app? (Email or phone, optional)

Questions 8–11 are the Van Westendorp price-sensitivity questions; where the answers cross gives an acceptable price range to compare with BDT 149.

**Survey (বাংলা)**
1. আপনার বা আপনার পরিবারের কারও কি ক্রোনস রোগ, আলসারেটিভ কোলাইটিস, বা দীর্ঘদিনের পেট বা অন্ত্রের সমস্যা আছে? (ক্রোনস / আলসারেটিভ কোলাইটিস / আইবিএস / অন্য দীর্ঘমেয়াদি সমস্যা / না)
2. ডাক্তার কি কখনো কিছু খাবার এড়াতে বা কোন খাবারে সমস্যা হয় তা খুঁজে বের করতে বলেছেন? (হ্যাঁ / না / নিশ্চিত নই)
3. উপসর্গ হয় ভেবে আপনি কি কোনো খাবার এড়িয়ে চলেন? কোনগুলো? (লিখুন)
4. ওই খাবারগুলোই যে কারণ, সে বিষয়ে আপনি কতটা নিশ্চিত? (১ নিশ্চিত নই – ৫ খুব নিশ্চিত)
5. আপনি কি কখনো খাবার বা উপসর্গের ডায়েরি রেখেছেন? (হ্যাঁ, কাগজে / হ্যাঁ, অ্যাপে / না)
6. বাংলায় এমন একটি অ্যাপ, যা বাংলাদেশি খাবার যাচাই করে এবং কোন খাবার আপনার খারাপ দিনগুলোর সঙ্গে সম্পর্কিত তা শেখে, আপনি কি ব্যবহার করবেন? (অবশ্যই / সম্ভবত / নিশ্চিত নই / না)
7. ডাক্তারের জন্য এক পাতার একটি রিপোর্ট কি আপনার ডাক্তার দেখানোয় সাহায্য করবে? (হ্যাঁ / হয়তো / না)
8. মাসে কত টাকা হলে এত সস্তা মনে হবে যে ভরসা করবেন না? (টাকা)
9. মাসে কত টাকা হলে মনে হবে খুব ভালো দাম? (টাকা)
10. মাসে কত টাকা হলে দামি মনে হবে, তবু ভেবে দেখবেন? (টাকা)
11. মাসে কত টাকা হলে খুব বেশি দাম মনে হবে? (টাকা)
12. কীভাবে টাকা দেবেন? (বিকাশ / নগদ / কার্ড / বিদেশ থেকে কেউ দেবে / টাকা দেব না)
13. অ্যাপটি অল্প সময় পরীক্ষা করে দেখতে আমরা কি আপনার সঙ্গে যোগাযোগ করতে পারি? (ইমেইল বা ফোন, ঐচ্ছিক)

**Letter of interest (for a doctor or department; one paragraph)**
> "I have seen a demonstration of HappyGut, a Bangla and English app that helps people with inflammatory bowel disease keep a food and symptom diary and produces a pre-visit report. I would be interested in trying it with patients in [department, hospital] in a supervised pilot, subject to ethics approval. This letter expresses interest only and is not an endorsement or a commitment. — [Name, title, hospital, date]"

**After the finals: an 8-week pilot to prove the outcome**
- 30 patients at 1–2 pilot clinics, with consent and ethics approval (consent draft: `docs/portal/consent-draft.md`).
- **Measured:**
  - diary days kept;
  - food-related quality of life (FR-QoL-29) at the start and at week 8;
  - foods people stopped avoiding after a 3-day food test;
  - doctors' rating of the report;
  - free → paid conversion.

## 8. Scalability and global collaboration (criterion 5)

**Technically ready to grow:**
- **Stateless API in Docker on Render.**
  - The diary moves from memory to Postgres: the Supabase migrations are already tested in CI.
  - Web app on Vercel.
  - Knowledge as data files: a new cuisine or language is new seed files.
- **The costliest work runs without AI.** The Pattern Finder, verdicts, food test and paper search run on our own server; only reading a meal and writing the explanation call a model.
- **Load and quota spread.** The model router spreads load over two providers and skips models that are down.
- **Hosting cost grows slowly** *(estimate)*:

| Users | Hosting a month | AI a month (§2, 20% on Plus) | Total |
|---|---|---|---|
| 1,000 | ~$70 | ~$88 (800 free × $0.05 + 200 Plus × $0.24) | ~$160 (BDT ~19,500) |
| 10,000 | ~$300 (bigger database and server) | ~$880 | ~$1,180 |
| 100,000 | ~$1,500 | ~$8,800 | ~$10,300 |

- **Already open to other builders.** Four read-only MCP servers let other AI tools use our cited food knowledge and paper search; the API is documented at `/docs`.

**International standards to align with:**
- **HL7 FHIR R4, Bangladesh profile.** The Directorate General of Health Services publishes the *Bangladesh Core FHIR Implementation Guide* (FHIR R4 4.0.1) for the national Shareable Health Record. Systems exchanging data with it must pass its validation, including an ICD-11 check. Next step: export the doctor's report as a FHIR bundle using these profiles, with ICD-11 codes for Crohn's disease and ulcerative colitis.
- **WHO guidance.** *Ethics and governance of AI for health: guidance on large multi-modal models* (2024): transparency, human oversight, accountability, data protection. Our mapping goes on the AI transparency page.
- **Bangladesh's Personal Data Protection Ordinance 2025.**
  - **Health is sensitive data that needs explicit consent;** the consent screen is drafted.
  - **People have rights to access and delete their data;** "download my data" and "delete my data" are built.
  - **Have the gazette text checked before quoting it.**

**NRB and global collaboration: who to approach, with a defined role**

| Partner | Who they are | Role we'd ask for |
|---|---|---|
| **Bangladeshi gastroenterologist abroad** (through BMANA, the Bangladesh Medical Association of North America, founded 1981, with chapters across the US and Canada) | Physicians of Bangladeshi origin in North America | Clinical adviser: review the 3-day food test protocol and the Rule Cards; co-author the pilot protocol |
| **South Asian IBD Alliance** (southasianibd.org) | Patient–clinician collaboration with members in the USA, UK, Canada, India and Pakistan; **no Bangladesh member listed** | HappyGut as the Bangladesh link; share the Bangla materials; diaspora testers |
| **IBDesis** | Global online community for South Asians with Crohn's or colitis (UK-founded) | Diaspora user testing and the survey |
| **Researchers of the NHS study of Bangladeshi patients' IBD experiences** (HRA research summary) | UK researchers already studying our users | Advise on culturally specific questions; a joint diaspora pilot |
| **British Society of Gastroenterology – Bangladesh Gastroenterology Society** (existing endoscopy training programme) | An existing UK–Bangladesh gastroenterology link | A route to Bangladeshi gastroenterologists trained in the UK |

**What only the team can do:** name one collaborator with a written role before the 14th. Even "Dr X (city, country), clinical adviser, reviews our food test protocol" is enough for the criterion. Until then, say "we are approaching", never "we partner with".

## 9. Rules we keep while making money

- **Safety is free.** Red flags, the stricture rule and the verdict with its evidence are never paywalled.
- **Verdicts are never for sale.** No sponsor, clinic or partner can change a verdict, the evidence or the advice.
- **We never sell personal data.** Research use, if any, only with separate opt-in consent and only aggregated.
- **No medicine advertising** inside the app.
- **Simulated results stay labelled simulated** until the pilot reports real ones.

## Sources

- Jung H, Yoon J, Park J, et al. Global burden of inflammatory bowel disease in Asia, 1990–2023: a GBD 2023 study. *Saudi J Gastroenterol* 2026;32(5):401–414. DOI 10.4103/sjg.sjg_138_26, [PMC13630372](https://pmc.ncbi.nlm.nih.gov/articles/PMC13630372) (CC BY-NC-ND 4.0: cited, not copied). Bangladesh: ASDR 24.58 (95% UI 15.26–33.84), UC ASDR 19.72; ASPR 40.70 (1990) → 54.83 (2023), Table 1.
- Crooks B, Misra R, Arebi N, et al. *Intest Res* 2022. DOI 10.5217/ir.2020.00079, [PMC8831772](https://pmc.ncbi.nlm.nih.gov/articles/PMC8831772).
- Pearson DJ, Rix KJ, Bentley SJ. *Lancet* 1983. PMID 6134048.
- East London Bangladeshi UC incidence, 1981–89 vs 1997–2001: *Am J Gastroenterol* 2004, ["Incidence of inflammatory bowel disease is rising…"](https://journals.lww.com/ajg/Abstract/2004/09000/Incidence_of_Inflammatory_Bowel_Disease_is_Rising.24.aspx) (abstract).
- Census 2021, England and Wales, Bangladeshi ethnic group 644,900: [Ethnicity facts and figures](https://www.ethnicity-facts-figures.service.gov.uk/uk-population-by-ethnicity/national-and-regional-populations/population-of-england-and-wales/latest/).
- Internet use 48.9% of people aged 5+ (BBS, Sept 2025): [The Financial Express](https://thefinancialexpress.com.bd/home/mobile-internet-access-expand-despite-ownership-gender-gaps-bbs-survey); [DataReportal Digital 2025](https://datareportal.com/reports/digital-2025-bangladesh).
- Out-of-pocket share ~79% (BIDS, 2024): [The Daily Star](https://online-d11.thedailystar.net/business/economy/news/65-healthcare-needs-unmet-out-pocket-costs-soar-bids-4170346).
- bKash: [subscription payment terms](https://www.bkash.com/page/subscription-payment-terms-conditions); 82 million registered customers at end-2025: [Bonik Barta](https://en.bonikbarta.com/business/dt2VlJjSIXS99Mic); remittances via bKash in 2025: [The Daily Star](https://online91.thedailystar.net/business/organisation-news/news/bkash-receives-tk-20000cr-remittances-expatriates-2025-4093911).
- Gastroenterologist fees in Dhaka (BDT 500–1,000): doctor listings on [daktarachen.com](https://daktarachen.com/en/doctor/2803/dr-md-mohiuddin) (dates of listings not shown).
- Mesalazine prices (≈ BDT 7–8 per 400 mg tablet): [Medex](https://medex.com.bd/generics/4/mesalazine-5-aminosalicylic-acid/brand-names), [ePharma](https://epharma.com.bd/en/medicines/irritable-bowel-syndrome/colasa-400mg-tablet-1-strip-144860).
- Local digital health prices (BDT 99 consultations, BDT 99–199 plans): [doctorbrandify.com](https://doctorbrandify.com/top-5-online-doctor-consultation-dhaka/) (third-party; check before quoting).
- International IBD app prices: App Store listings for [mySymptoms](https://apps.apple.com/us/app/id405231632), [Crohn's Tracker](https://apps.apple.com/us/app/-/id1250276026), [Cara Care](https://apps.apple.com/us/app/cara-care-ibs-fodmap-tracker/id1133687886).
- Model prices: [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) (Flash-Lite $0.25 / $1.50 per 1M, one snapshot; check); Groq gpt-oss-20b $0.075 / $0.30 per 1M ([Groq pricing](https://groq.com/pricing); several trackers agree, the live page wasn't confirmed).
- [Bangladesh Core FHIR Implementation Guide](https://fhir.dghs.gov.bd/) (DGHS; FHIR R4; trial use).
- [WHO guidance on large multi-modal models](https://www.who.int/news/item/18-01-2024-who-releases-ai-ethics-and-governance-guidance-for-large-multi-modal-models) (2024).
- South Asian IBD communities: [IBDesis](https://www.crohnsandcolitis.org.uk/news-stories/blog-posts/ibdesis-blog), [South Asian IBD Alliance](https://southasianibd.org); [NHS study of Bangladeshi patients' IBD experiences](https://www.hra.nhs.uk/planning-and-improving-research/application-summaries/research-summaries/bangladeshi-patients-experiences-of-living-with-ibd/).
- BMANA: [directory listing](https://www.bangladeshcircle.com/bangladesh-business-directory/1998/bangladeshi-medical-association-north-america) (check the association's own site for current leadership).
- BSG–Bangladesh Gastroenterology Society endoscopy training: [Clin Exp Gastroenterol](https://www.tandfonline.com/doi/pdf/10.2147/CEG.S297667).

**Not used:** the EUAA 2024 report on gastroenterology in Bangladesh (treatment costs, specialist numbers) couldn't be downloaded on 12 Dec; read it before quoting any cost of biologics or colonoscopy.

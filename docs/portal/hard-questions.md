# The 19 hardest questions, with answers

For the finals Q&A (26 Dec). Owner: Nusayba; drafted 11 Dec. Each answer is short enough to say in about 20 seconds, then points to a row in [`claims.md`](claims.md) or a file a judge can open. If an answer needs a number, it uses only numbers from the claims list.

**1. Isn't this just correlation?**
Yes, and we say so. The app calls a food "linked to" or a "likely contributor", never a cause. That's why we built the 3-day food test: it checks one link on purpose, three days with more of the food and three without. On simulated patients it confirmed 63% of real triggers and cleared 70% of false links (C9).

**2. All your numbers are simulated. Why should we believe them?**
Because no public dataset has daily IBD diaries with known answers. Simulation is the only way to check that the method finds an effect that is really there. We made the simulated diaries messy on purpose: forgotten dishes, wrong blame, portions and more. We show exactly how much each mistake costs (C2–C6). It is not evidence about real patients; that needs the pilot we describe in Q15.

**3. What if the app is wrong and someone stops eating a healthy food?**
It never tells anyone to stop a food. Links say "discuss with your doctor or dietitian". The food test asks you to check with them first. The "What you can do next" card warns against cutting foods. False links do happen (15 across 200 simulated patients, C3), which is why the test exists.

**4. Why not just use a big AI model for everything?**
The verdict has to be the same every time and explainable, so a tested rule engine decides it (763 of 763 identical, S3). AI does what it's good at: reading a photo or typed meal and writing the explanation from sources we give it. A check rejects any draft that cites something we didn't give it.

**5. How do you know the AI's explanation isn't made up?**
Every explanation must cite only the sources we passed in. A guard rejects drafts with a missing or unknown citation, a banned word such as "safe", or its own verdict. A rejected draft goes to a stronger model; if that also fails, a fixed template is used. The "How this answer was made" panel shows each step.

**6. Is this a medical device? Has a clinician validated it?**
No to both. It's a self-management companion, and it says so. Our dish and rule knowledge was reviewed by an LLM judge against published papers, not by clinicians (S6). [If the clinician call happened: "Dr X reviewed the demo and said …", quote only with permission.] Otherwise: "Clinician review is our next step."

**7. Patients' health data going to cloud AI: what about privacy?**
We remove names, phone numbers and addresses inside our backend before any AI sees the text. The verdict and the pattern learning run on our own server, with no AI involved. Bangladesh's Personal Data Protection Ordinance 2025 treats health data as sensitive and needs explicit consent. Our consent draft follows that, including withdrawing consent and deleting your data (`docs/portal/consent-draft.md`).

**8. What happens if someone has a serious symptom?**
The red-flag check runs first, on every message, in English and Bangla. Heavy bleeding, fever with belly pain, signs of obstruction or severe dehydration stop all food advice and send the person to care. Unbearable stomach pain, chest pain, trouble breathing and thoughts of self-harm do the same on their own; self-harm gets its own message and a support line. On our own test suite it catches 70 of 70 phrases with no false alarms (S1), but we wrote that suite with the rules (S2). So on 23 December we had an AI model write 36 emergencies without seeing the rules: the version we had submitted caught 6, and the current one caught 29 on its first run. The 7 misses were then used to widen it. The check is a safety net, and it can miss things; the app never tells anyone they are fine.

**9. People don't log properly. Doesn't that break it?**
It does cost accuracy, and we measured how much. Forgotten dishes cost the most: 93 → 76 of 173 food triggers found (C5). Wrong blame barely matters, because the app ignores "bothered me" ticks and trusts symptom scores (C6). That tells us what to fix in the app: prompting for forgotten side dishes.

**10. How long before it's useful?**
Habits such as late nights show up within a month. Food links need about two to three months of diary (C7, C8): a food has to appear on enough high and low days. Meanwhile the meal check works from day one with guideline rules.

**11. Why Bangladeshi food? Couldn't you use an existing FODMAP app?**
Existing tables don't list kacchi, bhorta or panta bhat, and the Monash data is proprietary. We built 109 Bangladeshi dishes with Bangla names. For the demo dishes we added ingredient amounts and FODMAP figures from open sources, and portions in local units from the 2025 national guidelines (S7–S9).

**12. Your food data comes from Indian recipes. Is that good enough?**
It's the nearest open standard recipe, labelled "close" or "approximate" for each dish, and we say so. It already caught problems: our fish and chicken curries were rated low in onion/garlic, but the standard recipes put about 1–4 g of fructans in a serving, above the 0.3 g cut-off. Those are now on our review list (`data/review/composition_check.md`).

**13. What does the food test do that a diary doesn't?**
A diary sees foods eaten together, so it can't separate them. The test changes one food on purpose and holds the others steady. Day 4 isn't counted, because effects carry over. The score is read against your own day-to-day ups and downs. Its result is "linked", "unclear: repeat once" or "not linked", never a diagnosis.

**14. Who pays, and does it work offline / on cheap phones?**
It's a web app that works on a phone browser, and it's built entirely on free tiers. [Pricing in BDT, first clinics and proof of demand: Nusayba and Tajvi to fill in by 13 Dec.]

**15. What would you do next with real patients?**
A small consented pilot with a clinic: real diaries for 8–12 weeks, then the food test for any link it finds. We'd compare how often a test confirms a link, as on the simulated cohort, and measure whether the app is used. It needs ethics review and the consent in our draft. We'd also pool what's learnt across users, so new users get useful answers sooner.

**16. Do you use Graph RAG?**
We built it and measured it, and it didn't win, so the app doesn't use it. It walks from the dish to its food components, the Rule Cards, the papers they cite and those passages. Against our hybrid search it found an answering passage for 79% of the app's 56 questions versus 82%, though it got all 6 Bangla questions versus 5 (A11). We report the result rather than switch on something that isn't better.

**17. How do you keep AI costs down?**
Most of the work needs no model: the engine decides, and 13 of 30 typed meals were read with no model at all (A9). Each task uses the smallest model that passes our checks, with a stronger one only on a failed check. Explanations are cached: the same evidence reuses an approved explanation, 12–21% of the time on simulated patients (A12). Every answer shows its token count.

**18. How do you stop a bad prompt change reaching users?**
Two gates in CI. The evaluation gate fails the build if red flags, safety rules, the guard, verdicts, dish names, retrieval or the Pattern Finder drop below their marks, and CI proves it notices by breaking each layer on purpose (S12, S13). The prompt gate pins every prompt by its contents, so a new version can't merge without a recorded score above its pass mark (S14).

**19. What if I eat something that isn't in your 109 dishes?**
Try it with a steak. An AI lists what is usually in it, you correct the list, and our rule engine gives an estimate from a reviewed table of 120 ingredients. If anything is unknown to us, it never says "Likely OK". We tested it by treating our own 109 dishes as unknown: none of the 133 likely triggers came out as "Likely OK". It leans strict: 28% of verdicts were stricter than our reviewed ones (A17).

## If asked for a source on the spot

- "People blame the wrong food": of 23 patients who blamed food allergy, it was confirmed in 4 (Pearson, Rix & Bentley, *Lancet* 1983; E2). Allergy clinic, not IBD.
- "IBD patients restrict food a lot": 89% of 255 British South Asians with IBD avoided foods to prevent a relapse (Crooks et al., *Intest Res* 2022; E1).
- "Reporting standard for single-patient trials": CONSORT extension for N-of-1 trials, CENT 2015 (Vohra et al., *BMJ* 2015;350:h1738).

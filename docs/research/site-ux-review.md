# Whole-site UX review (9 Dec 2026)

A walk through every page as Nusrat (the demo account), on desktop (1440 px) and phone (390 px), in English and Bangla. Each finding below gives what we saw, what the research says, and what we changed. The Patterns page has its own note: [`patterns-page.md`](patterns-page.md).

## What we changed

| Page | Problem we saw | What the research says | Change |
|---|---|---|---|
| Diary | Looking at yesterday, it still asked "What did you eat **today**?" (also for stools, doses, warning signs, stress and the saved score). | Wrong wording makes people doubt which day they are logging, and a wrong-day entry teaches the Pattern Finder the wrong thing. | Earlier days now say "that day" and "the night before" in both languages. |
| Diary | Every food had to be searched and added by hand, even milk tea she drinks almost daily. | Manual food logging is the most burdensome part of a diary, and compliance falls after about a week ([paper food-journal study](https://cgi.luddy.indiana.edu/~cfchung/assets\papers\nm-paperjournal.pdf); [SnappyMeal, 2025](https://arxiv.org/pdf/2511.03907)). A forgotten habit is the "forgotten dish" mistake our simulator models. | **"Your usual foods: tap to add"**: foods logged on at least 4 of the last 14 diary days, most frequent first, with their usual time. Nothing is added without a tap. API: `usual.foods` on `GET /v1/diary/{day}`. |
| Meal verdict | "Likely trigger for you · Confidence: high · 100%". The number is how sure we are about *what is in the meal* (perception and dish match), but it reads as "100% sure this will hurt you". | Miscalibrated or near-certain confidence makes people over-trust the output, and users can't detect it ([miscalibrated AI confidence study, 2024](https://arxiv.org/html/2402.07632v4); [clinical decision-support study, 2025](https://arxiv.org/pdf/2501.16693)). | The line now says what the number means: "We recognised what's in this meal" / "We think we recognised…" / "We're not sure what's in this meal". No percentage. |
| Today | Two risk scores side by side (67/100 "High" and a machine-learning "High chance") and unexplained "+21" numbers. | Words alone are read very differently by different people; a number plus a label works best ([risk-communication review](https://pmc.ncbi.nlm.nih.gov/articles/PMC4045391)). Two competing scores add load without adding a decision. | One outlook first. The ML model is folded into **"Second opinion"** with its level, one tap to open (still shown open on My Gut). "+21" is now "+21 pts" with a tooltip, and "Your score" became "Your daily symptom score" so it isn't confused with the 67. |
| Food guide | One list of 109 dishes: 12,900 px tall on a phone, with no overview. | Long lists need progressive disclosure, counts and filters next to results ([NN/g on mobile faceted search](https://www.nngroup.com/articles/mobile-faceted-search/); [UXmatters](https://www.uxmatters.com/mt/archives/2020/05/designing-for-progressive-disclosure.php)). | Grouped by verdict with counts, six dishes per group and "Show all N". Searching or filtering still gives the flat list. New **"From your diary"** filter: dishes whose verdict uses her own diary. The phone page is now 2,900 px. |
| Doctor's report | A tidy summary, but nothing to help her *talk* to the doctor, and an empty left column. | Question prompt lists given just before a visit increase patient questions and satisfaction, and may reduce anxiety ([Cochrane CD004565](https://cochranelibrary.com/cdsr/doi/10.1002/14651858.CD004565.pub2/pdf/CDSR/CD004565/CD004565_abstract.pdf); [Sansoni et al. 2015](https://ro.uow.edu.au/ahsri/651)). | **"Questions for this visit"**, built from her record: linked foods, linked habits, days with blood, weight loss, missed doses, flares, plus a diet question and blank lines for her own. Unticked questions don't print. The questions ask the doctor; HappyGut still gives no medicine advice. |

## Second pass: the other pages

The first pass above went deep on five pages. This pass covers the rest: My Gut, Medicines & tests, Meal history, Settings, Check a meal (input side), About and Welcome.

| Page | Problem we saw | What the research says | Change |
|---|---|---|---|
| Medicines & tests, My Gut, Settings | Every bin icon deleted on one tap with no confirmation and no undo: medicines, tests, weigh-ins, stressful periods. "Restore original records" wiped the whole account on one tap. | Confirm before actions that destroy work and can't be undone, but don't overuse confirmations or people stop reading them; name the action specifically ([NN/g, confirmation dialogs](https://www.nngroup.com/articles/confirmation-dialog/); [NN/g, proximity of consequential options](https://www.nngroup.com/articles/proximity-consequential-options/)). | **Two-tap remove**: the first tap turns the bin into a red "Remove?", the second removes; it falls back after 4 s or when focus leaves. Restore now opens a warning that lists what will be lost, with "Yes, restore" and "Cancel" (focus starts on Cancel). |
| My Gut | "Remission and flare, side by side" was two tabs: to compare stools or pain you had to flip and remember. | Don't use tabs when people need to compare content; use a table or columns ([NN/g, tabs used right](https://www.nngroup.com/articles/tabs-used-right/); [NICE design system](https://design-system.nice.org.uk/components/tabs/)). | A real **side-by-side table**: one row per measure, remission and flare columns. "The week before each flare" now always shows. |
| My Gut | The chart was titled "HBI score over time". HBI is a clinic term, and Today already calls it "your daily symptom score". Nothing said that higher is worse. | Medical jargon lowers patient understanding; giving a lay definition next to the term improves comprehension ([NoteAid randomised trial](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6351990/)). | Title "Daily symptom score (HBI)", and the note under the chart says what HBI stands for and that higher means more symptoms. |
| My Gut (desktop) | The chart column ended early and left a large empty gap, while the right column ran long. | — | Rebalanced: chart, comparison, the week before each flare and periods on the left; weight and stressful periods on the right. |
| Meal history | 30 checks in one list, with long dish names cut off. | Filters with counts next to the results ([NN/g on mobile faceted search](https://www.nngroup.com/articles/mobile-faceted-search/)). | Verdict filter chips with counts; dish names wrap to two lines. |

## Other findings, not changed yet

Ordered by how much we think they matter for the demo and for real users.

1. **Food guide restriction risk.** For Nusrat, 69 of 109 dishes are "likely trigger" and 85 use her diary. A patient could read that as "avoid most food". Fear-driven over-restriction is a known harm in IBD (see the Patterns note). Options: show how strong each link is, and say "linked in your diary" separately from "general guidance". This needs a decision on the rules engine (stream A), not just UI.
2. **Portion-aware advice.** The Pattern Finder now knows dose (v0.2), but a verdict only says "instead, try X". "A smaller portion" is often the gentler and more realistic advice.
3. **Voice input on Check a meal and the diary.** In a small 2023 study of a Bangla gestational-diabetes app, a participant suggested voice input for people who can't read, are unused to apps or see poorly ([IUB 2023](https://ar.iub.edu.bd/handle/123456789/648)). A 2020 usability study of Bangladeshi health apps found "aesthetic and minimalist design" the most-violated heuristic ([BMC Med Inform Decis Mak 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC6998368)).
4. **A weekly look-back on Today.** "This week vs last week" (score, late nights, linked foods eaten) supports reflection, but we found no controlled evidence that it improves engagement ([MyWeekInSight](https://arxiv.org/pdf/2405.20508); [health-app users study](https://pmc.ncbi.nlm.nih.gov/articles/PMC4876999)). Nice to have, after the finals.
5. **Small polish.**
   - The Today chart has no y-axis label (it is the HBI score).
   - The stress answer shows as "2" in the diary summary, without its label.
   - The Bristol stool drawings are small on phones.
   - The "Settling" legend on the My Gut strip shows even when no settling days are in view.
6. **Phone navigation.** The bottom bar holds Today, Diary, Check, Patterns and My Gut. Medicines, Food guide, Meal history and Doctor's report are reachable on a phone only through the tiles at the bottom of Today. A "More" entry would make them findable from any page.
7. **Check a meal suggestions.** The four example chips are fixed examples. Once she has history, her own recent meals would be faster to re-check (recognition rather than recall).
8. **How it works (About) on phones.** 4,500 px long, and the Pattern Finder table is cramped at 390 px. A short contents list at the top, or stacking the table rows, would help judges reading on a phone.

IBD app studies keep naming the same core features: symptom tracking, medication adherence, a personal health summary and sharing with the clinician ([Digital Health 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10521297)). HappyGut already has all four; the changes above are about making them easier and more honest.

## Checks

- Screenshots before and after, desktop and phone, English and Bangla (not committed; scratchpad only).
- Tests:
  - API: 36 personal-layer tests, including the new `usual.foods` checks, plus a unit test for `usual_foods`.
  - Web: typecheck clean and 15 tests.
- Second pass, checked in the browser (English and Bangla, phone): the history filter shows 8 of 12 meals for "Likely trigger"; Restore's Cancel closes the warning without restoring; one tap on a bin only arms it.

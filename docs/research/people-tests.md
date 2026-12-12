# Usability test and clinician call: ready-to-run kit

Team plan stream D, items 2 and 3. Owner: Nusayba. Drafted 11 Dec so the sessions can run on 11–12 Dec without prep. These need real people, so nobody can run them for you; this page is the kit.

## A. Usability test (5 people, about 20 minutes each)

**Who:** friends or family, not patients. **No real health data:** everyone uses a test account (`portal/test-credentials.md`), on their own phone if possible.
**Why 5:** five users find most of a screen's usability problems in a first round (Nielsen); we want the top three to fix by 12 Dec, not statistics.

**Before:** read this aloud. "We're testing the app, not you. Please think aloud: say what you're looking for and what you expect. I can't help during the tasks. You can stop at any time." Ask permission to take notes; don't record faces.

| Task | Say to the tester | Success means | Measure |
|---|---|---|---|
| 1. Log a day | "You're Nusrat. Tonight, log what you ate today: dal and rice at lunch, a big plate of khichuri for dinner, and milk tea this morning. Say how much." | All three foods saved with the right portions | Time from opening the diary to saving the food step. **Target under 2 minutes** (spec 003 SC-001) |
| 2. Find what's linked | "Find out which foods seem to be linked to your worse days." | Names onion/garlic or fat from My patterns | Time; wrong turns |
| 3. Why a day was bad | "One day last week was bad. Find out why the app thinks it was." | Opens the "Why was this day worse?" sheet | Time; wrong turns |
| 4. (if time) Food test | "You want to check one of those foods on purpose. Find how." | Reaches the 3-day test plan | Time |

**Note for each task:** where they hesitated (screen and element), what they said, success yes/no, time. Don't explain anything until all tasks are done.

**After (2 minutes):** "What was hardest?" "What did you expect that wasn't there?" "Would you trust what it said about your food? Why or why not?" Then the System Usability Scale (10 questions, 1–5) if there's time; with 5 people, report it as a range, not a benchmark.

**Write-up (by 12 Dec noon), to Raiyan:** a table of task × tester (time, success, where stuck), then the **top three issues**, each with how many testers hit it and a screenshot. Add one line per tester to `docs/research/usability-results.md` (no names; "Tester A").

## B. Clinician feedback call (20 minutes)

**Who:** a gastroenterologist or a dietitian who sees IBD patients. **Book today**; if nobody can before 13 Dec, the slide says "clinician review is next" and nothing else.

**Send beforehand:** the live link and one paragraph: "HappyGut is a student prototype for Crohn's and colitis. It checks Bangladeshi meals against guideline rules and learns from a patient's own diary which foods and habits are linked to worse days. All data in it is simulated. We'd value 20 minutes of your honest reaction."

**In the call (share screen, Nusrat's account):**
1. (3 min) Walk through: check a meal → My patterns → why a day was worse → the 3-day food test.
2. (12 min) Ask, and write down the answers **word for word**:
   - "Which parts would you trust? Which would you not, and why?"
   - "What worries you clinically? Anything that could harm a patient?"
   - "Is the 3-day food test, done with your agreement first, a reasonable way for a patient to check a suspected food? What would you change: days, amounts, who shouldn't do it?"
   - "What would you want in the doctor's report the app makes?"
   - "Is anything we say about IBD diet wrong or out of date?"
3. (2 min) **Permission:** "May we quote you on our slides, with your name and role, or anonymously as 'a gastroenterologist in Dhaka'?" Record the exact answer.

**Write-up (same day):** `docs/research/clinician-feedback.md`: date, role (name only with permission), their answers verbatim, and what we changed or will change because of each. Never paraphrase a quote on a slide; never describe the call as clinical validation. It is feedback from one clinician.

## What not to say in either session

Don't call foods "safe", patterns "causes", the app "validated" or "a medical device". Don't ask anyone for their own health details.

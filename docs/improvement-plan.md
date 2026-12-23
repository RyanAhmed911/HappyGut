# HappyGut: full audit and improvement plan

Audit date: 23 Dec 2026. Congress Day: 26 Dec 2026. Code audited: branch `feat/unknown-dishes` (commit `37766b7`), the live site and API, and the Android app's source. The items below describe the app as it was audited, before the fixes.

## Status

**Part A is done in code** (branch `feat/unknown-dishes`, 24 Dec), except the steps only the team can do: merging, the walk-through on a real phone, and restoring the live accounts. Parts B and C haven't been started.

| Item | What changed | Checked by |
|---|---|---|
| A1 | Wider rules; one severe sign is enough; self-harm has its own message | 29 of 36 on messages it had never seen (6 before); 70 of 70 in our own set |
| A2 | The diary loads fresh and clears only the meals it showed; Android drafts are per account | API and unit tests; repeated in a browser, on the web app and the Android app's web build |
| A3 | The food test leaves out dishes a hard rule forbids | A test that fails without the fix |
| A4 | The exam warning says symptoms get worse only when the diary shows it | API test and browser, web; type check, Android |
| A5 | Sample records move forward daily and keep what people added | Same result as a fresh account, in memory and on Postgres; not yet run on the live database |
| A6 | Ask HappyGut and How it works are in Today's "More" on phones | Browser |
| A7 | A message with Reload and Today instead of a white page | A forced error, web; type check only, Android |
| A8 | All seven quick wins | Browser: no contrast failures on 24 page views. Submitted portal texts keep their old numbers |

**Still to do by a person:** 40 emergency phrases from someone outside the team, call the support line to confirm its number and hours (Kaan Pete Roi, 09612-119911, 3 pm to 3 am, from its own page), and rebuild the Android app.

## Summary

The base is solid: automated tests pass, no page crashes, and nothing scrolls sideways from 320 px to desktop. The problems that matter are in a few places where the app loses data, misses an emergency, or says something its own data doesn't support.

**Fix these seven before Congress Day:**

1. The emergency (red-flag) check misses many ordinary phrasings.
2. A meal added from a check can disappear from the diary.
3. The 3-day food test can suggest a dish that our strict bowel-stricture rule forbids.
4. The Today page claims exams made symptoms worse, while My patterns says exams are "Not linked".
5. The live sample data stops on 14 Dec for Rafi, and the live exam reminder is gone.
6. Ask HappyGut can't be reached on a phone.
7. One unexpected error turns the whole app into a white page.

### How to read the items

- **Size.** S: a few lines in one place. M: several files plus tests. L: a feature, or a design decision first.
- **Proof.** *Tested*: reproduced by running the app or its code. *Read*: found in the code, not reproduced.

## Part A. Before Congress Day (24–25 Dec)

Do these in order. Each ends with a check that shows it is fixed.

### A1. Emergency check misses common phrasings (critical, M, tested)

- **What happens.** Phones type a curly apostrophe. "I can’t keep water down" with a curly apostrophe is missed; with a straight one it is caught.
- **Also missed in English:** "I am bleeding heavily", "My stomach hurts and I have a fever", "black tarry stool", "pooping blood", "blood clots", "throwing up and haven't had a bowel movement in 3 days", "severe pain in my abdomen".
- **Also missed in Bangla:** "কালো পায়খানা", "রক্ত পড়ছে", "রক্ত যাচ্ছে", "রক্ত আমাশয়", "পেটে যন্ত্রণা আর জ্বর", "পেট ফুলে গেছে, বমি হচ্ছে, পায়খানা হয় না".
- **False alarms:** "no blood in stool today", "fever last week but no stomach pain", "blood sausage with lots of onion", "blood pressure medicine a lot".
- **Why our tests didn't show it.** The 31 of 31 result is on phrases we wrote alongside the rules.
- **Fix** in [`redflag.py`](../engine/src/happygut_engine/redflag.py):
  1. Convert curly quotes and repeated spaces before matching.
  2. Add the phrase families above: hurts, aching, tummy, belly, black or tarry stool, passing or pooping blood, constipated plus vomiting.
  3. Ignore a sign that is negated ("no blood") and blood used as a food or test word.
- **Decision needed.** Should one severe sign alone (unbearable stomach pain, chest pain, "I want to die") also stop food advice? Recommended: yes, with its own message.
- **Check.** Extend [`redflag.json`](../evals/sets/redflag.json) with these phrases, then have someone who hasn't seen the rules write 40 new ones. Report both numbers separately.

### A2. A checked meal can vanish from the diary (critical, M, tested)

- **What happens.** Open Today, check "plain rice", tap Add to diary, open Diary. It says "Nothing logged yet". Saving then deletes the waiting meal: the saved diary had 0 foods.
- **Why.** The form is built once from an old cached copy ([`Diary.tsx:349`](../apps/web/src/pages/Diary.tsx#L349)). On save, the server clears every waiting meal, including ones the form never showed ([`main.py:600`](../services/api/src/happygut_api/main.py#L600)).
- **Fix.**
  1. Build the form only after a fresh load.
  2. Have the form send the ids of the waiting meals it displayed. The server clears only those.
- **Android app (read).** It has a second route to the same loss. A saved draft is restored without meals added later. Drafts are also stored by date only, so a second person signing in on that phone could see the first person's draft. Fix both in `diary.tsx`: merge waiting meals into a draft, key drafts by account, and clear them at sign-out.
- **Check.** An API test (a waiting meal the form didn't send survives a save) and a repeat of the steps above.

### A3. Food test ignores the stricture rule (critical, S, tested)

- **What happens.** We gave Nusrat's diary a stricturing profile and asked for a fructan test. Day 2 suggested "Roasted eggplant mash", which our engine marks "Likely trigger" for that profile. This breaks rule 4 in `AGENTS.md`.
- **Why.** Only the tested component is checked ([`insights.py:645`](../services/api/src/happygut_api/insights.py#L645)), not the dishes in the plan.
- **Fix.** Judge every dish with the person's profile and leave out any that a hard rule forbids, before the plan is made.
- **Check.** A test that no plan for a stricturing profile contains a hard-rule dish.

### A4. Today makes a claim the diary doesn't support (high, S, tested)

- **What happens.** "Final exams start in 3 days. Your symptoms have tended to get worse in periods like this." Nusrat's Pattern Finder lists exams as "Not linked". This breaks our "linked, never claimed" rule on the first screen a judge sees.
- **Why.** The banner appears for any marked period ([`Today.tsx:54`](../apps/web/src/pages/Today.tsx#L54)). The Android app has the same banner.
- **Fix.** Use that sentence only when the period is a likely or possible link. Otherwise say "A busy period is coming. Regular meals and sleep may help."

### A5. Live sample data is out of date (critical for the demo, S to M, tested)

- **What happens.** Live accounts were created on 15 Dec and never move forward. On 23 Dec, live Nusrat shows risk 36 ("raised") with no upcoming exam; a fresh copy shows 67 ("high") and "exams in 3 days". Rafi's diary ends on 14 Dec and he has no upcoming appointment.
- **Quick fix.** Settings → Restore on each account rebuilds it for that day. It deletes anything judges entered there, so do it on the evening of 25 Dec or the morning of 26 Dec.
- **Proper fix.** A daily job that moves the sample dates forward and keeps entries people added ([`demo.py:393`](../services/api/src/happygut_api/demo.py#L393)).
- **Check.** Open Today for all three accounts on the live site and compare with [`demo-nusrat.md`](demo-nusrat.md).

### A6. Ask HappyGut is unreachable on phones (high, S, tested)

- **What happens.** Its only link is in the desktop sidebar ([`shell.tsx:79`](../apps/web/src/components/shell.tsx#L79)). "How it works" is nearly as hidden on a phone.
- **Fix.** Add both to the "More" grid on Today. The Android app already links them.

### A7. One error blanks the whole app (high, S, read)

- **What happens.** Neither the web app nor the Android app has an error boundary. One broken page or unexpected server answer leaves a white screen.
- **Fix.** Add a boundary around the pages with a bilingual message, a Reload button and a link to Today.

### A8. Quick wins for the demo (S each)

| Item | Proof | Fix |
|---|---|---|
| Diary "Next" can leave the new question under the header. Measured: the heading was 4 px from the top, under a 57 px header | Tested | Scroll after the new step has rendered ([`Diary.tsx:356`](../apps/web/src/pages/Diary.tsx#L356)) |
| Doses start as "Taken" while the same screen says "you ticked 0 of 2" | Tested | Start from the ticked doses, or leave unanswered |
| Grey text fails the contrast standard (3.64–4.31; needs 4.5) | Tested | `--color-ink-faint` to `#5a6761` (5.0 or better on the backgrounds checked) |
| Amber text on soft amber is 4.29–4.37 | Tested | `--color-caution` to `#855604` (5.3 or better on the backgrounds checked) |
| `/docs` side menu has a horizontal scrollbar on desktop | Tested | Hide the overflow or let labels wrap |
| Every browser tab is called "HappyGut" | Tested | Set a title per page |
| Older documents say 29 of 29 red-flag phrases; the current set has 31 | Tested | Update after A1, with both new numbers |

### A9. Release steps

1. Merge the unknown-dishes pull request first. The live site doesn't have it yet, so test the merged version.
2. Merge the A items as small pull requests, with the test checks passing on each.
3. After the last deploy, walk through the demo on a real phone in Bangla and English, including one photo.
4. Freeze the code on the evening of 25 Dec. Then restore the three accounts (A5) and open My Story once for each, so the slow first load is already done (B1).

## Part B. Right after Congress

### B1. Code and speed

| # | Issue | Proof | Fix | Size |
|---|---|---|---|---|
| B1.1 | My Story took 17–20 s on the live server; the first My patterns load took up to 9 s. This repeats after each diary save | Tested | Store results in the database; recompute in the background after a save; fewer samples for early weeks | M |
| B1.2 | Pattern calculation blocks the server, so other people wait too ([`insights.py:162`](../services/api/src/happygut_api/insights.py#L162)) | Read | Move it to a worker process | M |
| B1.3 | Photos over 8 MB are refused, and large ones are decoded on a small server | Read | Shrink in the browser, as the Android app already does | S |
| B1.4 | If the photo model fails, typed text sent with the photo is ignored | Read | Continue with the text | S |
| B1.5 | The main script is 1,159 KB (324 KB compressed) and includes `/docs`, its admin page and both languages | Tested | Load pages and languages on demand | M |
| B1.6 | "Export everything" leaves out feedback, emergency events, doses, flare decisions and waiting meals | Read | Add them, plus a test comparing the export with the tables | S |
| B1.7 | `/docs` admin edits are lost on a server restart | Read | Store them in Postgres (needs a schema change, so ask first) | M |
| B1.8 | Sample diary foods lose their link to their meal check in Postgres | Read | Save the entry again after linking | S |
| B1.9 | No browser tests and no automated checks for the Android app. Our unit tests can't catch A2, A4 or A6 | Tested | Add five browser journeys: sign in, check, add to diary, save, emergency | M |
| B1.10 | Database: 8 missing indexes on links between tables, and 3 access rules re-evaluated per row | Tested | One migration (ask first) | S |

### B2. Features

| # | Issue | Proof | Fix | Size |
|---|---|---|---|---|
| B2.1 | The 3-day food test can't be started or tracked. Real people get a plan but never a result, and the plan can change when the diary changes | Read | Save the plan on Start, show today's step, compute the result | L |
| B2.2 | Someone with under 7 logged days can't say they are in a flare; a flare they mark is ignored | Read | Ask in Settings and use it straight away | M |
| B2.3 | After a flare, verdicts relax on the first calm day, not after 7 ([`insights.py:176`](../services/api/src/happygut_api/insights.py#L176)). An unconfirmed flare is judged as remission | Read | Keep flare rules while settling; ask the person to confirm | S |
| B2.4 | A rejected or manually added flare can't be undone | Read | Add Undo and Edit | M |
| B2.5 | Dishes without a recipe never reach the Pattern Finder, yet that day counts as fully logged, which biases the links | Read | Store the confirmed ingredient levels; mark other days as partly logged | M |
| B2.6 | Ask HappyGut says "unknown" for dishes that Check can now estimate | Read | Offer "Check this dish" | S |
| B2.7 | Stool type is optional; without it the score counts 0 liquid stools and looks too good | Read | Ask when at least one stool is logged; show "score incomplete" if skipped | S |
| B2.8 | Untouched diary answers save as a very good day | Tested | Start unanswered; add a "Same as usual" button | M |
| B2.9 | No sign-up, password reset or onboarding; three shared accounts | Tested | Supabase sign-up with a short profile and consent step | L |
| B2.10 | Common words return no recipe match: tea, milk, egg, fish, beef, steak, lentils, oats, soup, water | Tested | Add about 15 reviewed dishes and general entries; the unknown-dish step covers the rest | M |
| B2.11 | Web reminders only work while the app is open, and tapping one does nothing | Read | Handle the tap now; web push later | S, then L |
| B2.12 | History stops at 30 checks and can't add an old check to the diary | Read | Load more; add the button | S |
| B2.13 | Nusrat gets 69 of 109 dishes as "Likely trigger"; from guidelines alone it is 0 | Tested | Review the personal weight and portion rules; tell "you had trouble with this" from "contains something linked" | M |

### B3. Ease of use and accessibility

| # | Issue | Proof | Fix | Size |
|---|---|---|---|---|
| B3.1 | A web diary draft is lost on changing day, leaving the page, or being signed out after 12 hours | Read | Keep a draft per account and day; restore it after sign-in | M |
| B3.2 | About half of all controls are under 44 px; some text links are 15–20 px high | Tested | Bigger touch areas in the shared components | M |
| B3.3 | Labels of 9–11.5 px in the menu, charts and graph, hardest to read in Bangla | Tested | 12 px minimum, 13 px for Bangla | S |
| B3.4 | Some sections show grey placeholders forever if loading fails (Today chart, meal ideas); failed history reads as "no checks" | Read | Show the error with Retry | S |
| B3.5 | Today on a phone is 2,844 px long, with flare risk far down. My patterns is 5,097 px | Tested | Move flare risk higher; fold secondary parts | M |
| B3.6 | "In remission" sits beside "Your flare risk is high" with no explanation | Tested | One line: "You are in remission now. The next 3 days look riskier because…" | S |
| B3.7 | After sign-in, people land on Today, not the page they asked for | Read | Remember the page | S |
| B3.8 | Add to diary always uses the whole meal, today, at normal portion | Read | Offer day, dish and portion | M |

### B4. Visual and Bangla polish

| # | Issue | Proof | Fix | Size |
|---|---|---|---|---|
| B4.1 | Gut Graph labels on phones are cut to a few letters ("High-fruc…") with empty space around the graph | Tested | Use a list with bars on phones, or numbered nodes with a key | M |
| B4.2 | Month labels overlap in My Story | Tested | Skip a label that is too close to the last | S |
| B4.3 | Mixed clocks: "৮:০০ AM" in Bangla, "11:23 PM" beside "23:23" in the English diary, "08:00" in the report | Tested | One time format per language, used everywhere | S |
| B4.4 | "Final exams" and version codes stay in English in Bangla mode | Tested | Translate sample names; hide version codes in the interface | S |
| B4.5 | "বেশি বেশি ফ্রুকটান…" repeats a word in the food test | Tested | Reword the template | S |
| B4.6 | The food test puts three mashes in one day | Tested | At most one dish of a kind per meal | S |
| B4.7 | On phones the report header is misaligned and its Print button wraps | Tested | Stack them on narrow screens | S |
| B4.8 | Large empty right-hand columns on desktop | Tested | Two balanced columns, or a narrower page | M |

## Part C. Later

- **Android app.** Add the unknown-dish step, then rebuild the installable file after A2, A4 and A7.
- **Independent evaluation.** Emergency phrases and dish names written by people outside the team, in Bangla and English.
- **Real-user test.** Five people with IBD or their carers doing one check and one diary, watched without help.
- **Clinical review.** Our review is by an AI judge. A gastroenterologist or dietitian should see the rules before anyone relies on them.

## Decisions for the team

| Decision | Recommendation |
|---|---|
| Should one severe sign alone stop food advice (A1)? | Yes |
| When do we restore the live accounts (A5)? | Evening of 25 Dec, after the code freeze |
| Should flare rules stay on for the 7 calm days (B2.3)? | Yes: the careful choice, and it matches how My Gut describes remission |
| How much of Part A goes in before the 26th? | All of A1–A7. Take A8 only if A1–A7 are merged by midday on 25 Dec |

## What was checked, and what wasn't

**Checked**

- Tests: API 256 passed, engine 139 passed, pipelines 94 passed and 1 skipped, web 22 passed. Web and Android type checks are clean. Web production packages have no known vulnerabilities.
- 15 pages in four combinations of account, language and screen size, plus the diary steps, a meal result, the emergency screen, the medicine form, sign-in, `/docs`, 320 px and tablet widths. No crashes, browser errors, failed requests, untranslated keys or sideways scrolling.
- Live server: read-only speed and data checks, and the database advisor.

**Not checked**

- A real food photo, the unknown-dish step on the live site, Safari or an iPhone, a screen reader, and many people at once.
- The Android app on a device in this audit: its findings come from the code.
- The MCP server tests couldn't run on this computer because a package isn't installed; the automated checks on GitHub run them.
- The n8n workflows and most of the longer documents were not reviewed line by line.

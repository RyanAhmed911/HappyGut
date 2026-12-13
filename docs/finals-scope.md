# What we can build by 14 Dec, and what waits

> **Dates changed (13 Dec):** Congress Day (the finals) is **26 Dec 2026**. The portal (video, self-judgement, submission text) locks on **14 Dec, 11:59 BST**; whether the repo can still change after that isn't confirmed, so treat 14 Dec as the deadline for the repo too. This plan was written for an earlier 15 Dec demo date.

With full effort, the four of us building this week (Raiyan, Tajvi, Zarin, Nusayba; Ryan is ill) can finish **the whole demo story plus a simple version of the food test**. Everything else waits until after the 15th.

The limit isn't code. Coding agents make that fast. The slow parts are human: checking sources, testing with people, the clinician call, merging four people's work, Bangla checking and rehearsing. Start those today.

Full plan, research briefs and agent rules: [`team-plan.md`](team-plan.md).

## Time we actually have

- **Build days: 9–12 Dec** (4 days × 4 people = 16 person-days). About 3 of those go on merging and bugs.
- **13 Dec:** bug fixes, Bangla pass, first full rehearsal.
- **14 Dec:** second rehearsal, record the backup video, feature freeze.
- **15 Dec:** demo day.

**One rule:** anything not merged by the evening of **12 Dec** waits until after the 15th, whatever state it's in.

## Must build: the demo depends on these

| Who | What | Effort with agents |
|---|---|---|
| Raiyan | **Story mode:** what the app knew about Nusrat at each week, with a week slider | 1 day |
| Raiyan | **"Why was this day bad?":** tap a worse day and see each factor's share, from her own model | 1½ days |
| Zarin | **"Which diary mistake hurts most" chart** and the **learning curve** over weeks | 1 day |
| Zarin | **Live link** working on a phone with the judges' test accounts. Deploy on **11 Dec** | ½ day |
| Tajvi | Licences recorded, plus **ingredient amounts with sources for the ~30 dishes in Nusrat's story** | 2 days (checking sources is the slow part) |
| Tajvi | **Bangla pass** of every new screen | 13 Dec |
| Nusayba | **Claims list**, **slides**, **demo script**, **backup video**, **15 hard judges' questions** | Across the week |
| Everyone | Two full rehearsals | 13–14 Dec |

## Should build: only if we're on track at the 11 Dec check

| Who | What | Simple version to aim for |
|---|---|---|
| Raiyan builds, Zarin measures | **3-day food test** | A "test this food" plan and a result screen using Nusrat's simulated test days, **not** a live 6-day tracking flow. Zarin's accuracy check on 200 simulated patients makes it credible. It's our best answer to "isn't this just correlation?" |
| Nusayba runs, Raiyan fixes | **Usability test with 5 people** | Half a day of testing, then fix the top three issues. Real people using it is worth more on stage than another feature |
| Nusayba | **Clinician feedback call** | **Book today.** It depends on their calendar, not our speed. If nobody is free by the 12th, the slide says "clinician review is next" |
| Tajvi | **Portions in local units** | Plate, bati, piece, cup mapped to small / normal / large |
| Nusayba | **Consent draft** | One page in Bangla and English |

## Waits until after 15 Dec

- **Pooled priors and the hierarchical model** (learning across users). Strong for the roadmap slide, but nothing in the demo needs it.
- **"Cluster" label** for foods always eaten together. The "often happens together with" note already covers it.
- **Gram-level doses**, **ingredient amounts for all 109 dishes**, **recipe dataset ingestion**.
- **Flare model retrained on v0.2**, **sensitivity analysis**, **Eval Lab page**.
- **Photo portion accuracy study**: it needs 30 photographed meals of known size, which is slow in real life.
- **Onboarding tour**, **low-bandwidth mode**, **interviews with people who have IBD**.
- **Postgres diary storage**, **real-user pilot**, **ethics review**.

If Ryan is back and well, he can pick up usability fixes, an onboarding tour for judges, or the Eval Lab page. These are only things nobody else is waiting on.

## Where it could go wrong

1. **Raiyan has the most work:** two features with their screens, the food test, and merging. Keep screens simple and reuse what exists (day strip, cards, sheets). If he falls behind on the 11th, the food test moves to "after the 15th" first.
2. **Merge conflicts.** Four agents touching `en.json`, `bn.json` and `schemas.ts` will collide. Follow the file-ownership table in [`team-plan.md`](team-plan.md), announce shared-file edits in the group, and let Raiyan merge PRs each evening.
3. **Starting from old code.** Merge the open `feat/realistic-simulator` pull request into `main` **today**, before anyone branches.
4. **The live link.** Deploy on the 11th, not the 14th, and redeploy after the final merge on the 12th.

## What we show on the 15th

If we finish the must and should lists:
- "Here's Nusrat's messy diary. Watch her pattern appear week by week."
- "Here's why 8 Dec was bad."
- "Here's how she can test it safely."
- "Here are the numbers on 200 simulated patients, and which mistakes we built it to handle."

That's a complete story. Everything we push becomes the "what's next" slide.

# Research note: what the "My patterns" page should answer (stream A, 9 Dec 2026)

**Question.** What does a person with IBD look for when they open a page about what's linked to their worse days? How should the page and its graph be designed so they can find it and trust it?

**Short answer.** People want answers, not data. They want to know what's making them worse and what they can still eat. They also want to check their own guesses, and to know what to do next. The page now opens with a plain summary, their hunches against their diary, the Personal Gut Graph, and next steps. Foods with no link are shown, not hidden, because restricting food is itself a harm in IBD.

## What we found

| Finding | Source | What we did because of it |
|---|---|---|
| People ask six kinds of questions of their own tracking data: status, history, goals, discrepancies, context and factors. Our page only answered "factors" | Li et al., summarised in [Choe et al. 2014](https://pubweb.eng.utah.edu/~cs5540/au16/readings/PersonalInformatics-Choe2014.pdf) | Added **discrepancies** ("your hunches vs your diary"), **context** (foods vs habits, "often happens together with"), **goals** ("what you can do next"). History is next: story mode (roadmap F5) |
| People with IBS reviewing food and symptom diaries wished the app gave "answers" or at least better visualisations with analysis; trust needs clear explanation of how the data is used | [Schroeder et al., CSCW 2017](https://homes.cs.washington.edu/~jfogarty/publications/cscw2017-triggers.pdf) | A summary in words at the top; each card shows real days (what she ate, what followed) |
| Eight providers reading the same IBS food journals barely agreed on the triggers (α = 0.07) | [Chung et al. 2017](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5704122/) | Eyeballing diaries is unreliable, so the app computes the links and shows the counts behind them |
| People with IBD are unsure which foods are "safe" and which are "trigger foods"; in remission they ask about flare prevention, nutritional adequacy and perceived intolerances | [Miglioretto et al. 2024](https://onlinelibrary.wiley.com/doi/full/10.1111/jhn.13297) | Summary answers "what's linked"; foods with no link are visible with how many days they were eaten. We still never say "safe" (product rule 1) |
| 62% of people with IBD restrict at least one food; ARFID-type eating is reported in 10–54%; food avoidance goes with anxiety, depression and lower quality of life | [PMC10685684](https://pmc.ncbi.nlm.nih.gov/articles/PMC10685684), [review: "From food fears to food freedom"](https://pubmed.ncbi.nlm.nih.gov/40290581/) | "No link so far" foods are shown as chips with a note that a varied diet matters; every next step says to talk to a doctor or dietitian before cutting a food out |
| Self-reported triggers mostly fail blinded tests (3 of 42 confirmed in Pearson 1993) | Deep research report, `reports/Personalised IBD food trigger learning.md` | "Your hunches vs your diary": dishes ticked 3+ times, with what the diary shows. Nusrat ticked milk tea 31 times; her diary shows no link |
| Digital IBD tools are seen as useful, but data-entry burden, sustainability and privacy are barriers | [Ajibulu et al. 2025](https://doi.org/10.1177/17562848251319807) | "What you can do next" says logging makes the "possible" links clearer, so the effort has a visible payoff |
| Radial ego-network layouts clutter as nodes grow; position encodes strength better than colour, line width or size; labels on radial charts work best in a ring outside the figure with leader lines | [Ehlers et al. 2024](https://www.cg.tuwien.ac.at/research/publications/2024/ehlers-2024-mmm/ehlers-2024-mmm-paper.pdf), [immersive ego layouts 2026](https://arxiv.org/pdf/2608.27194) | Kept the radial graph the team prefers, but **position now means something**: inner ring = likely, middle = possible, outer = no link so far. Labels sit in a column on each side with leader lines, so they never overlap |
| Linear layouts match or beat radial ones for personal health data | [Alrehiely, PhD thesis, Cardiff 2020](https://orca.cardiff.ac.uk/id/eprint/136219/1/2020alrehielymphd.pdf) | We tried a linear dot chart; the team preferred the radial graph. The day strip on each card stays linear |
| Bearable shades the days a factor happened behind the symptom chart | [Bearable support](https://bearable.app/support-archive/page/7/) | The day strip on each card |
| Plain counts ("12 of 17") work as well as icon arrays; charts with many colours confuse | [Recchia et al. 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9731905/), [Scalia et al. 2021](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8301663/) | Counts everywhere; three mark colours, checked for colour-blind separation and contrast |
| Explanations don't build trust automatically: for laypeople the effect depended on the condition and what they already knew, and complex or contradictory explanations can lower trust | [Woodcock et al. 2021](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8600426/), [Rosenbacke et al. 2024](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11561425/) (clinicians) | Keep explanations short and concrete: the evidence is shown as her own days and dishes, not as model details |
| App users asked for delayed reactions (up to two days) to count, and for illness days to be excluded | [Cara Care reviews](https://justuseapp.com/en/app/1133687886/cara-care-ibs-fodmap-tracker/reviews) | We already count the next day; excluding sick days is a candidate for later |

## What the page does now

1. **What your diary says so far:** likely and possible links as tappable chips.
2. **Your hunches vs your diary:** dishes the person often ticked, how often, and whether their diary links any of the dish's ingredients.
3. **Personal Gut Graph:** rings show how strong each link is, with foods on the left and habits on the right. Dot size is how often it happened; line thickness is how much more often a worse day followed. Tap a dot to open its card.
4. **What you can do next:** keep logging, show the doctor's report, and talk to a doctor or dietitian before cutting foods.
5. **The list:** likely and possible as cards with day-level evidence; "no link so far" as visible chips; the flare outlook pinned beside it on wide screens.

## Not done yet

- **History** ("since when?"): story mode, roadmap F5.
- **Excluding sick days** (infection, travel) from the analysis.
- **Testing with people.** These choices come from literature, not from our users. Nusayba's usability test (team plan, stream D) should check that people can answer "what's linked?", "is my hunch right?" and "what next?" from this page.

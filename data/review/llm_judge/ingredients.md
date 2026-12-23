# LLM-judge report: ingredients and name matching

Judged on 2026-12-23 by an LLM judge (Claude Code) against the rubric in [`docs/seed-review.md`](../../../docs/seed-review.md). Not reviewed by a dietitian or a native-speaker panel.

**What was judged.** [`data/seeds/ingredients/ingredients.yaml`](../../seeds/ingredients/ingredients.yaml): 120 single ingredients with component levels for a main and a small amount, 9 cooking methods, the gentler dishes suggested per food group, and the words that tell two kinds of dish apart. The app uses them for dishes we have no recipe for ([spec 004](../../../specs/004-unknown-dishes/spec.md)).

## Method

1. Each ingredient's levels were estimated for a typical portion, on the same none / low / medium / high scale as the dishes. The source is recorded as model judgement; no external text was copied.
2. FODMAP levels were compared with the measured values in [`fodmap_reference.yaml`](../../seeds/composition/fodmap_reference.yaml), where that file has one (table below). The other ingredients have no measured value behind them.
3. The whole table was tested on our 109 reviewed dishes: an AI lists each dish's ingredients, the engine estimates the dish, and the verdict is compared with the reviewed one ([`evals/INGREDIENTS.md`](../../../evals/INGREDIENTS.md)).

## Comparison with measured values

| Ingredient | Measured, per 100 g | Level: main / small | Judge's note |
|---|---|---|---|
| Onion, shallot | fructans 1.97 g (onion), 8.9 g (shallot) | high / medium | About 15 g of onion reaches the 0.3 g serving cut-off. |
| Garlic | fructans 17.4 g | high / medium | **Raised from low to medium for a small amount**: one 3 g clove holds about 0.5 g, over the 0.3 g cut-off. On the 109 dishes this made 4 of 763 verdicts stricter (Gemini's lists) and none milder. |
| Wheat flour | fructans 0.75 g (another source gives 1 to 4 g) | medium / low | Agrees. |
| White bread | fructans 0.14 g | medium / low | **Kept above the measured value**: two slices would be near 0.1 g by this one source, but wheat flour measures several times higher and the reviewed bread dishes use medium. |
| Rice | fructans not detectable | none / none | Agrees. |
| Lentils | GOS 0.6 to 3.8 g, dry seed | medium / low | Soaking and cooking remove part of it. |
| Chickpeas | GOS 1.5 to 6.8 g, dry seed | high / medium | Agrees. |
| Milk | lactose 5.05 g | high / low | Small amount means a splash. |
| Yogurt | lactose at most 4.66 g | medium / low | Fermentation lowers it; the measured value is total sugars, an upper bound. |

**Known disagreement.** Four reviewed dishes with garlic and no onion (grilled chicken, chicken tikka, fried chicken, shak bhaji) are rated low in fructans, below what the measured garlic value suggests. They were not changed here; they should be looked at in the next dish review.

## Rules the table must keep

- Nuts and seeds stay at least "low" in skins, seeds and nuts even in small amounts, because any amount matters with a stricture. A test checks this.
- A main amount is never rated below a small amount. A test checks this.
- "Not sure" as a cooking method, or any ingredient the table doesn't know, leaves the estimate incomplete: it can warn, but it is never "Likely OK".

## Dish names

Similar-looking names used to match the wrong dish ("chickpea curry" was read as chicken curry). A food word now only matches the same food. Seven spellings were added to dishes, each a name people use for that exact dish:

| Dish | Added |
|---|---|
| Beef bhuna | `beef curry`, `গরুর মাংস` |
| Mixed vegetable curry | `vegetable curry`, `সবজি` |
| Payesh | `rice pudding` |
| Rui fish curry | `মাছের ঝোল` |
| Chicken roast | `রোস্ট` |

Names that fit several dishes ("biryani", "kebab") are no longer guessed: the app asks what is in them. Look-alikes and spellings are tested from [`evals/sets/dish_lookalikes.json`](../../../evals/sets/dish_lookalikes.json).

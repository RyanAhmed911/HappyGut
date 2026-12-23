# Feature Specification: Dishes we have no recipe for

**Feature**: `004-unknown-dishes`

**Created**: 2026-12-23

**Status**: Built; behind the `INGREDIENT_ESTIMATES` switch (on by default)

**Input**: "If something is not found in the recipe book, can't an AI tell its main ingredients, and then we start matching them?"

## Problem

HappyGut knows 109 dishes. Any other meal, such as a steak, ended at ⚪ "Not sure", even though the rules cover what is in it. Some unknown names were also matched to the wrong dish because they look alike ("chickpea curry" → chicken curry), which is worse than "Not sure".

## User Scenarios & Testing

### User Story 1 - Check a dish HappyGut doesn't know (Priority: P1)

The person types or photographs a dish without a recipe. The app lists its usual ingredients and cooking method. The person corrects the list and taps "Check with these ingredients". The dish gets a verdict marked as an estimate.

**Acceptance Scenarios**:

1. **Given** "steak", **Then** the dish is ⚪ "Not sure" and shows a proposed list. No verdict is given yet.
2. **Given** the person confirms the list, **Then** the same saved meal is judged again, and the evidence says it is an estimate from their ingredients.
3. **Given** one ingredient isn't in our table, **Then** the dish can be 🟡 or 🔴, or stay ⚪, but never 🟢.
4. **Given** stricturing Crohn's and a confirmed ingredient with nuts or seeds, **Then** the stricture hard rule makes it 🔴.
5. **Given** no AI model answers, **Then** the list starts empty and the person picks the ingredients.
6. **Given** a meal with a known and an unknown dish, **Then** confirming one doesn't change the other.

### User Story 2 - Names that look alike (Priority: P1)

**Acceptance Scenarios**:

1. **Given** a name whose food differs from ours ("mutton biryani" against chicken biryani), **Then** it is treated as unknown.
2. **Given** a known spelling ("kachchi biriyani", "গরুর মাংস"), **Then** it still finds its dish.

### User Story 3 - The team learns which dishes are missing (Priority: P2)

1. **Given** unknown dishes in saved meals, **Then** `GET /v1/jobs/unknown-dishes` lists them by how often they were checked, with the ingredients people confirmed (spec 001 FR-009).

## Requirements

- **FR-001**: A model MUST only propose ingredients. The person confirms; the engine decides.
- **FR-002**: Ingredient levels MUST come from the reviewed table `data/seeds/ingredients/ingredients.yaml`, never from a model.
- **FR-003**: An estimate with an unknown ingredient or cooking method MUST NOT be "Likely OK".
- **FR-004**: An estimate MUST be 🟡 instead of 🟢 when a component one step higher than estimated would make it a likely trigger.
- **FR-005**: Estimates MUST be labelled in both languages, and explained by our own template instead of a model.
- **FR-006**: Estimated dishes MUST NOT feed the Pattern Finder or the diary's learned links.
- **FR-007**: Text typed as an unknown ingredient MUST be scrubbed of personal details before it is saved.
- **FR-008**: Turning the switch off MUST restore the earlier behaviour ("Not sure" with a question).

## Success Criteria

Measured on our 109 dishes treated as unknown, 7 profiles, with nobody correcting the list ([`evals/INGREDIENTS.md`](../../evals/INGREDIENTS.md)):

- **SC-001**: No likely trigger shown as "Likely OK". Result: 0 of 133, for both models tried.
- **SC-002**: An ingredient list for at least 95% of the dishes. Result: 109 of 109.
- **SC-003**: No look-alike in `evals/sets/dish_lookalikes.json` matches the wrong dish. Result: none.

## Decisions

- **Ingredients, not the nearest dish.** Judging an unknown dish by the most similar one was tried first: 77% of verdicts were right and 10% were too lenient.
- **Stricter on purpose.** With Gemini, 28% of estimates are stricter than the reviewed verdict and 2% are milder.
- **No database change.** The estimate is stored inside the meal check's `dishes`.

## Out of scope

- Amounts in grams, and foods from outside Bangladesh in the evaluation (we have no reviewed answer for them).
- The mobile app: it still shows "Not sure" for these dishes.

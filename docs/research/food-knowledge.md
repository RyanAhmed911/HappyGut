# Food knowledge: amounts, FODMAP figures, local portions and licences (stream B)

Team plan stream B (Tajvi's area), done on 11 Dec. Questions: how much of each main ingredient is in the dishes of Nusrat's story, from which source? What is the FODMAP content of the ingredients that matter (onion, garlic, wheat, lentils, chickpeas, milk) from published papers? What does a "normal" portion mean in local units? Which licences allow all this?

Everything below was opened and read on 11 Dec; each value quotes its sentence or table row in `data/seeds/composition/fodmap_reference.yaml`.

## 1. Ingredient amounts: the Indian Nutrient Databank, as nearest standard recipe

**Looked at:**
- **Food Composition Table for Bangladesh 2013** (INFS, Dhaka University; FAO/INFOODS). It lists mainly raw foods, so it has no recipe amounts.
- **Mendeley "6000+ Indian Food Recipes"** (CC BY 4.0). Scraped from a recipe website, and the page doesn't say it has quantities.
- **RecipeDB.** Non-commercial; not used.
- **Indian Nutrient Databank (INDB).** 1,014 standard recipes with the amount of every ingredient and the number of servings ("Development of an Indian Food Composition Database", *Curr Dev Nutr* 2024, DOI 10.1016/j.cdnut.2024.103790; article CC BY 4.0).

**Chose INDB.** It is the only open source with per-ingredient amounts and servings for South Asian dishes. Its repository has **no licence file**, so we copy individual amounts as cited facts, not the files (`docs/03-data.md` OD-10), and should ask the authors before wider use.

**Built:** `data/seeds/composition/recipe_amounts.yaml` holds 25 of the dishes Nusrat logs most, each matched to the nearest INDB recipe.
- Each is marked **close** (same dish) or **approximate** (related dish, with a note on the difference). Examples: "Bengal fish curry made with pomfret; rui in the dish", and "mutton biryani cooked the pakki way; kacchi layers raw marinated meat with rice".
- Amounts are per serving: the recipe amount divided by its servings.
- The source's own unit is kept when it isn't grams (garlic "0.5 tsp").

**No good match (gaps):** panta bhat, shak bhaji, lau ghonto, pepe bhaji, mixed shobji, white bread, mango juice, soft drinks, jhalmuri, fuchka, shutki bhorta. INDB's bhel puri and murmura recipes were rejected as too different from jhalmuri and plain muri.

## 2. FODMAP content per 100 g

| Ingredient | Value | Source (licence) |
|---|---|---|
| Onion | 1.97 g fructans per 100 g, fresh weight (Megazyme assay) | Slovenian foods, *Front Nutr* 2024, DOI 10.3389/fnut.2024.1446771 (CC BY) |
| Garlic | about 17.4 g fructans per 100 g | Muir et al. 2007 (*J Agric Food Chem*, DOI 10.1021/jf070623x), as quoted in Wang & Cheong, *Molecules* 2023, DOI 10.3390/molecules28041613 (CC BY). Muir's abstract gives the range for garlic, artichoke, shallots, leek and onions as "1.2-17.4 g/100 g fw" |
| Shallot | about 8.9 g fructans per 100 g | same quote |
| Wheat flour | 0.75 g fructans per 100 g; white bread 0.14 g | Slovenian foods 2024 (CC BY). The 2023 review says wheat has "1–4 g/100 g", so this flour is at the low end |
| Cooked rice | not detectable | Slovenian foods 2024 |
| Lentils (dry) | raffinose + stachyose (GOS) 0.58–3.77 g per 100 g | Lentil carbohydrate review, *Front Plant Sci* 2024, DOI 10.3389/fpls.2024.1408252 (CC BY), Table 1 |
| Chickpeas (dry) | raffinose + stachyose 1.53–6.84 g per 100 g | same, Table 1 |
| Whole milk | lactose 5.05 g per 100 g | USDA FoodData Central 171265 (CC0) |
| Plain yoghurt | total sugars 4.66 g per 100 g (lactose not reported; an upper bound) | USDA FDC 171284 (CC0) |

**Cut-off:** 0.3 g of fructans per serving marks a food as low-FODMAP. It is Varney et al. 2017, as quoted in two CC BY papers: *Molecules* 2024, DOI 10.3390/molecules29020282 ("adopted at the level of 0.3 g in a portion"); *Foods* 2022, DOI 10.3390/foods11172577 ("The limit for oligosaccharides (total fructans and GOS) is 0.3 g in a standard serving").

**Not available openly:** Varney 2017 and Muir 2007/2009 full texts are publisher copyright; we could read only abstracts. Monash's app data is proprietary. We found no open measurement of Bangladeshi or Indian dishes' fructans.

## 3. What the numbers say about our dish levels

`pipelines/src/happygut_pipelines/composition.py` multiplies the amounts by the per-100 g values and compares the result with the levels in the dish files. Its report is `data/review/composition_check.md`. Six disagreements, **for review, not changed**:

- Fish curries (rui macher jhol, patla jhol) and murgir patla jhol are listed **low** in fructans. The standard recipes put 50–100 g of onion in a serving, about 1.2–2.1 g of fructans, which is 4–7 times the cut-off.
- Chicken stew is listed low; with shallots its estimate is about 4 g.
- Cholar dal is listed **none**, but the recipe has onion and garlic.
- Chilli chicken, fried rice and sheer khurma are listed medium, but their INDB recipes are low. The Bangladeshi versions may add onion; check before changing anything.

**Why we didn't change the levels now:** Nusrat's demo truth ("no single curry is high in onion/garlic; they add up") was built on the current levels. Raising them changes her story and every evaluation number. The fix belongs after the 15th, with an LLM-judge review of each dish (`docs/seed-review.md`) and the evaluation rerun. Meanwhile it's an honest answer to "how good is your food data?"

## 4. Local portions

Source: **National Dietary Guidelines for Bangladesh 2025** (National Nutrition Services, with WHO and FAO). It has standard weights from BIRDEM's measuring cups and bowls (Annex 4, p. 101) and a food exchange list (Annex 5, p. 102). "© National Nutrition Services. All rights reserved": we cite a few weights as facts (OD-16).

| Unit | Normal | From |
|---|---|---|
| Plate of rice | 100 g raw rice | INDB ASC113 "1 plate"; the guidelines' serving is 100 g cooked rice |
| Bati of dal | 100 ml thin dal | Guidelines Annex 4 (our assumption: one bati = one BIRDEM serving bowl) |
| Piece of fish or meat | 40 g | Guidelines: "1 pc = 40 g" |
| Egg | 60 g | Guidelines Annex 4 |
| Cup of tea or milk | 150 ml | Guidelines: "one cup of milk (130 to 150 ml)" |
| Roti / naan piece | 20 g flour | INDB ASC096: 80 g atta makes 4 chapati |

Small = 0.6 × and large = 1.5 × normal: the app's existing factors, our assumption. The diary now shows "Normal ≈ 1 bati" (Bangla "স্বাভাবিক ≈ ১ বাটি") beside the portion buttons for 34 dishes (`apps/web/src/data/portion_units.json`, generated from `portions.yaml`).

## 5. Also fixed

The router benchmark found missing dish names. "rice" and "ভাত" now find plain rice, and "soft khichuri" and "নরম খিচুড়ি" find patla khichuri (`data/seeds/dishes/plain_rice.yaml`, `patla_khichuri.yaml`).

## 6. Bangla pass (13 Dec item, started early)

- **Wording rules:** every new string (story mode, why a day was worse, the food test, "How this answer was made", the new tiles) was read in Bangla against them. "নিরাপদ" (safe) appears only as "never called safe"; nothing says a food caused anything.
- **Consistency:** "link" is now consistently "সম্পর্ক".
- **Still to judge:** "দি{{n}}" as the short form of "Day n" on the food test chart may read oddly; Tajvi to decide.

## Limits (one line for the slides)

Ingredient amounts are the nearest Indian standard recipe, not measured Bangladeshi dishes. FODMAP values come from foods measured in Slovenia and Australia. Both are estimates, labelled as such.

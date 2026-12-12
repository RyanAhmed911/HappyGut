# Composition check: FODMAP grams per serving against the dish files

*Generated 2026-12-11 by `pipelines/src/happygut_pipelines/composition.py` from `data/seeds/composition/` (recipe amounts from the nearest Indian standard recipe; FODMAP values per 100 g from the sources in `fodmap_reference.yaml`). Estimates, not measurements: cooking, soaking, variety and the real Bangladeshi recipe all change them. Nothing in the dish files was changed.*

Cut-off: 0.3 g of fructans per serving (Varney et al. 2017, as quoted in Molecules 2024, DOI 10.3390/molecules29020282). GOS ranges are for dry lentils and chickpeas before soaking and cooking.

| Dish | Serving | Match | Fructans g (level) | GOS g (level) | Lactose g (level) |
|---|---|---|---|---|---|
| dish.dudh_cha | 1 tea cup | close | 0.00 (none) | – (none) | 1.3 (medium) |
| dish.patla_khichuri | 1 small bowl | approximate | 0.00 (low) | – (medium) | – (none) |
| dish.plain_rice | 1 plate | close | 0.00 (none) | – (none) | – (none) |
| dish.cholar_dal | 1 bowl | close | 0.25+ (none) | 0.77-3.42 (high) | – (none) |
| dish.masoor_dal | 1 bowl | approximate | 0.34 (medium) | 0.17-1.13 (medium) | – (none) |
| dish.chili_chicken | 1 bowl | close | 0.21+ (medium) | – (none) | – (none) |
| dish.rui_macher_jhol | 1 bowl | approximate | 2.07 (low) | – (none) | ≤0.7 (none) |
| dish.rui_macher_patla_jhol | 1 bowl | approximate | 2.07 (low) | – (none) | ≤0.7 (none) |
| dish.chicken_stew | 1 bowl | close | 4.04 (low) | – (none) | – (none) |
| dish.murgir_jhol | 1 bowl | close | 1.18 (medium) | – (none) | – (none) |
| dish.murgir_patla_jhol | 1 bowl | approximate | 1.18 (low) | – (none) | – (none) |
| dish.naan | 3 naan | close | 0.75 (medium) | – (none) | 1.0 ≤1.2 (low) |
| dish.ruti | 4 chapati | close | 0.60 (medium) | – (none) | – (none) |
| dish.omelette | 1 omelette | close | 0.00 (low) | – (none) | – (none) |
| dish.milk_coffee | 1 tea cup | close | 0.00 (none) | – (none) | 3.8 (medium) |
| dish.dim_bhuna | 1 bowl | close | 0.80 (medium) | – (none) | – (none) |
| dish.fried_rice | 1 plate | close | 0.00+ (medium) | – (none) | – (none) |
| dish.borhani | 1 tall glass | approximate | 0.00 (none) | – (none) | ≤4.7 (medium) |
| dish.pudding | 1 bowl | close | 0.00 (none) | – (none) | 7.6 (medium) |
| dish.dim_sheddho | 1 egg | close | 0.00 (none) | – (none) | – (none) |
| dish.roshogolla | 1 piece | close | 0.00 (none) | – (none) | 6.7 (low) |
| dish.sheer_khurma | 1 bowl | approximate | 0.07 (medium) | – (none) | 10.1 (high) |
| dish.milkshake | 1 tall glass | close | 0.00 (none) | – (none) | 9.1 (high) |
| dish.lassi | 1 tall glass | close | 0.00 (none) | – (none) | ≤4.7 (high) |
| dish.kacchi_biryani | 1 plate | approximate | 1.18 (medium) | – (none) | – (low) |

"+" means onion or garlic is given in spoons in the source, so the fructan figure is a lower bound.

## For review: the level in the dish file and the estimate disagree

- **dish.cholar_dal** (close match): fructans listed none, but the recipe has onion or garlic (0.25 g or more).
- **dish.rui_macher_jhol** (approximate match): fructans listed low, estimate 2.07 g is above the 0.3 g cut-off.
- **dish.rui_macher_patla_jhol** (approximate match): fructans listed low, estimate 2.07 g is above the 0.3 g cut-off.
- **dish.chicken_stew** (close match): fructans listed low, estimate 4.04 g is above the 0.3 g cut-off.
- **dish.murgir_patla_jhol** (approximate match): fructans listed low, estimate 1.18 g is above the 0.3 g cut-off.
- **dish.sheer_khurma** (approximate match): fructans listed medium, estimate 0.07 g is below the cut-off (the local recipe may add onion or garlic).

## Where the estimates come from

- dish.cholar_dal: Channa dal 50 g → 0.77-3.42 g GOS; Onion 12.5 g → 0.25 g fructans; in spoons (not counted): Garlic (0.5 tsp)
- dish.masoor_dal: Masoor 30 g → 0.17-1.13 g GOS; Onion 17.5 g → 0.34 g fructans
- dish.chili_chicken: Garlic 1.2 g → 0.21 g fructans; in spoons (not counted): Spring onion (10.0 g, no reference value)
- dish.rui_macher_jhol: Garlic 0.6 g → 0.10 g fructans; Onion 100 g → 1.97 g fructans
- dish.rui_macher_patla_jhol: Garlic 0.6 g → 0.10 g fructans; Onion 100 g → 1.97 g fructans
- dish.chicken_stew: Garlic 1.9 g → 0.33 g fructans; Onion 30 g → 0.59 g fructans; Small onion/shallot 35 g → 3.12 g fructans
- dish.murgir_jhol: Garlic 1.1 g → 0.19 g fructans; Onion 50 g → 0.98 g fructans
- dish.murgir_patla_jhol: Garlic 1.1 g → 0.19 g fructans; Onion 50 g → 0.98 g fructans
- dish.naan: Maida 100 g → 0.75 g fructans
- dish.ruti: Whole wheat flour 80 g → 0.60 g fructans
- dish.dim_bhuna: Garlic 1.2 g → 0.21 g fructans; Onion 30 g → 0.59 g fructans
- dish.fried_rice: –; in spoons (not counted): Spring onion (50.0 g, no reference value)
- dish.sheer_khurma: Vermicelli 10 g → 0.07 g fructans
- dish.kacchi_biryani: Garlic 1.1 g → 0.19 g fructans; Onion 50 g → 0.98 g fructans

## How each recipe differs from the dish

- dish.dudh_cha (close): Milk tea; Bangladeshi dudh cha is often stronger and sweeter
- dish.patla_khichuri (approximate): Plain moong khichdi; Bangladeshi patla khichuri is thinner and usually has onion, garlic and more dal
- dish.plain_rice (close): Raw rice per plate; parboiled rice in the source
- dish.cholar_dal (close): Split Bengal gram dal
- dish.masoor_dal (approximate): Whole masoor in the source; Bangladeshi masoor dal uses split red lentils
- dish.chili_chicken (close): Indo-Chinese chilli chicken
- dish.rui_macher_jhol (approximate): Bengal fish curry made with pomfret; rui (rohu) in the dish
- dish.rui_macher_patla_jhol (approximate): Bengal fish curry made with pomfret; the patla (thin) jhol has more water
- dish.chicken_stew (close): Kerala-style chicken stew with coconut milk
- dish.murgir_jhol (close): Chicken curry
- dish.murgir_patla_jhol (approximate): Chicken curry; the patla (thin) jhol has more water
- dish.ruti (close): Chapati/roti from atta
- dish.omelette (close): Plain omelette; Bangladeshi omelettes often add onion and green chilli
- dish.milk_coffee (close): Instant coffee with milk
- dish.dim_bhuna (close): Egg curry
- dish.fried_rice (close): Chinese fried rice with egg and vegetables
- dish.borhani (approximate): Salted lassi; borhani adds mint, green chilli and spices
- dish.pudding (close): Caramel custard, the Bangladeshi 'pudding'
- dish.dim_sheddho (close): Boiled egg
- dish.roshogolla (close): Rasgulla. The milk is curdled into chhena and the whey drained, so most of its lactose leaves with the whey; the lactose estimate is an overestimate
- dish.sheer_khurma (approximate): Vermicelli kheer; sheer khurma adds dates and more nuts
- dish.milkshake (close): Flavoured milkshake
- dish.lassi (close): Sweet lassi
- dish.kacchi_biryani (approximate): Mutton biryani cooked the pakki way; kacchi layers raw marinated meat with rice

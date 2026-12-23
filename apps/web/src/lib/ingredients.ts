import type { Estimate, IngredientInfo } from "./schemas";

export const MAX_INGREDIENTS = 15;

const norm = (s: string): string => s.normalize("NFC").toLowerCase().trim();

/** Ingredients matching what is typed (either language or another name), best first, without the ones already listed. */
export function suggest(all: IngredientInfo[], query: string, rows: Estimate["ingredients"], limit = 6): IngredientInfo[] {
  const q = norm(query);
  if (!q) return [];
  const listed = new Set(rows.map((r) => r.id));
  const rank = (i: IngredientInfo): number => {
    const names = [i.name_en, i.name_bn, ...i.aliases].map(norm);
    if (names.includes(q)) return 0;
    if (names.some((n) => n.startsWith(q))) return 1;
    if (names.some((n) => n.split(/[\s,]+/).some((w) => w.startsWith(q)))) return 2;
    return 3;
  };
  return all
    .filter((i) => !listed.has(i.id))
    .map((i) => ({ i, r: rank(i) }))
    .filter((x) => x.r < 3)
    .sort((a, b) => a.r - b.r)
    .slice(0, limit)
    .map((x) => x.i);
}

/** The ingredient on the list that the typed text already names, in either language. */
export function alreadyListed(all: IngredientInfo[], query: string, rows: Estimate["ingredients"]): IngredientInfo | undefined {
  const q = norm(query);
  const ids = new Set(rows.map((r) => r.id));
  const names = (i: IngredientInfo): string[] => [i.name_en, i.name_bn, ...i.aliases].flatMap((n) => [norm(n), ...norm(n).split(/,\s*|\s+(?:or|বা)\s+/)]);
  return q ? all.find((i) => ids.has(i.id) && names(i).includes(q)) : undefined;
}

/** Whether typed text can be added as something we don't know (not twice, and not a single letter). */
export function addable(query: string, rows: Estimate["ingredients"]): boolean {
  const q = norm(query);
  return q.length > 1 && !rows.some((r) => norm(r.name) === q);
}

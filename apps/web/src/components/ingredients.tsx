import { useMutation, useQuery } from "@tanstack/react-query";
import { ListChecks, LoaderCircle, Pencil, Plus, X } from "lucide-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { addable, alreadyListed, MAX_INGREDIENTS, suggest } from "@/lib/ingredients";
import type { Confirmed, Estimate, IngredientInfo, PreparationId } from "@/lib/schemas";
import { useLang } from "./shell";
import { Button, Chip, inputClass } from "./ui";

/** Lets a result with a dish we have no recipe for be judged again: the saved check's id and what to do with the answer. */
export type ConfirmTarget = { mealCheckId: string; onUpdated: (result: Confirmed) => void };

const useCatalogue = () => useQuery({ queryKey: ["ingredients"], queryFn: api.ingredients, staleTime: Infinity });

/** The ingredients of a dish we have no recipe for: proposed ones to check, or the confirmed ones the estimate uses. */
export function DishIngredients({ index, name, estimate, target }: { index: number; name: string; estimate: Estimate; target?: ConfirmTarget }) {
  const { t } = useTranslation();
  const lang = useLang();
  const catalogue = useCatalogue();
  const [editing, setEditing] = useState(false);
  const label = (row: { id: string | null; name: string }): string => {
    const info = catalogue.data?.ingredients.find((i) => i.id === row.id);
    return info ? (lang === "bn" ? info.name_bn : info.name_en) : row.name || t("check.est_unlisted");
  };

  if (estimate.confirmed && !editing) {
    const prep = catalogue.data?.preparations.find((p) => p.id === estimate.preparation);
    return (
      <div className="mt-4 rounded-xl bg-paper p-3.5 text-sm">
        <div className="flex items-start justify-between gap-3">
          <p>
            <span className="font-semibold">{t("check.est_from")} </span>
            <span className="text-ink-soft">
              {estimate.ingredients.map(label).join(" · ")}
              {prep && ` (${lang === "bn" ? prep.name_bn : prep.name_en})`}
            </span>
          </p>
          {target && (
            <button type="button" onClick={() => setEditing(true)} className="inline-flex min-h-8 shrink-0 items-center gap-1 font-semibold text-brand">
              <Pencil className="h-3.5 w-3.5" />
              {t("check.est_change")}
            </button>
          )}
        </div>
      </div>
    );
  }
  if (!catalogue.data?.ingredients.length) return null;
  return (
    <Editor
      index={index}
      name={name}
      estimate={estimate}
      target={target}
      label={label}
      ingredients={catalogue.data.ingredients}
      preparations={catalogue.data.preparations}
      onDone={() => setEditing(false)}
    />
  );
}

function Editor({ index, name, estimate, target, label, ingredients, preparations, onDone }: {
  index: number;
  name: string;
  estimate: Estimate;
  target?: ConfirmTarget;
  label: (row: { id: string | null; name: string }) => string;
  ingredients: IngredientInfo[];
  preparations: { id: PreparationId; name_en: string; name_bn: string }[];
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const lang = useLang();
  const ids = useId();
  const [rows, setRows] = useState(estimate.ingredients);
  const [preparation, setPreparation] = useState<PreparationId>(estimate.preparation);
  const [query, setQuery] = useState("");
  const full = rows.length >= MAX_INGREDIENTS;
  const listed = alreadyListed(ingredients, query, rows);
  const matches = listed ? [] : suggest(ingredients, query, rows);
  const confirm = useMutation({
    mutationFn: (check: ConfirmTarget) => api.confirmIngredients(check.mealCheckId, [{ index, ingredients: rows, preparation }], lang),
    onSuccess: (result, check) => {
      check.onUpdated(result);
      onDone();
    },
  });

  const add = (row: Estimate["ingredients"][number]): void => {
    setRows((r) => [...r, row]);
    setQuery("");
  };

  return (
    <div className="mt-4 rounded-xl border border-line bg-paper p-3.5">
      <p className="flex items-center gap-1.5 text-sm font-bold">
        <ListChecks className="h-4 w-4 text-brand" />
        {t("check.est_title", { name })}
      </p>
      <p className="mt-0.5 text-[13px] text-ink-soft">{t(rows.length ? "check.est_hint" : "check.est_hint_empty")}</p>

      {rows.length > 0 && (
        <ul className="mt-3 divide-y divide-line rounded-lg bg-card px-3">
          {rows.map((row, i) => (
            <li key={row.id ?? `x-${row.name}`} className="flex min-h-12 items-center gap-2 py-1.5">
              <span className="min-w-0 flex-1 text-sm font-medium">{label(row)}</span>
              <span className="inline-flex shrink-0 rounded-full bg-paper-deep p-0.5" role="group" aria-label={t("check.est_amount", { name: label(row) })}>
                {([true, false] as const).map((main) => (
                  <button
                    key={String(main)}
                    type="button"
                    aria-pressed={row.main === main}
                    onClick={() => setRows((r) => r.map((x, j) => (j === i ? { ...x, main } : x)))}
                    className={cn("min-h-8 rounded-full px-2.5 text-xs font-semibold transition", row.main === main ? "bg-card text-ink shadow-card" : "text-ink-faint")}
                  >
                    {t(main ? "check.est_main" : "check.est_small")}
                  </button>
                ))}
              </span>
              <button
                type="button"
                onClick={() => setRows((r) => r.filter((_, j) => j !== i))}
                aria-label={t("check.est_remove", { name: label(row) })}
                className="grid h-8 w-8 shrink-0 place-items-center rounded-full text-ink-faint hover:bg-paper-deep"
              >
                <X className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}

      {!full && (
        <div className="mt-3">
          <label htmlFor={`${ids}-add`} className="mb-1 block text-xs font-semibold text-ink-soft">{t("check.est_add")}</label>
          <input id={`${ids}-add`} value={query} maxLength={60} autoComplete="off" onChange={(e) => setQuery(e.target.value)}
            placeholder={t("check.est_add_placeholder")} className={inputClass} />
          {query.trim() && (
            <div className="mt-2 flex flex-wrap gap-2">
              {listed && <p className="text-[13px] text-ink-soft">{t("check.est_listed", { name: lang === "bn" ? listed.name_bn : listed.name_en })}</p>}
              {matches.map((m) => (
                <Chip key={m.id} className="min-h-9 text-[13px]" onClick={() => add({ id: m.id, name: m.name_en, main: m.main })}>
                  <Plus className="h-3.5 w-3.5" />
                  {lang === "bn" ? m.name_bn : m.name_en}
                </Chip>
              ))}
              {!listed && matches.length === 0 && addable(query, rows) && (
                <Chip className="min-h-9 text-[13px]" onClick={() => add({ id: null, name: query.trim(), main: true })}>
                  <Plus className="h-3.5 w-3.5" />
                  {t("check.est_add_unlisted", { name: query.trim() })}
                </Chip>
              )}
            </div>
          )}
        </div>
      )}

      <label className="mt-3 block">
        <span className="mb-1 block text-xs font-semibold text-ink-soft">{t("check.est_cooked")}</span>
        <select value={preparation} onChange={(e) => setPreparation(e.target.value as PreparationId)} className={inputClass}>
          {preparations.map((p) => (
            <option key={p.id} value={p.id}>{lang === "bn" ? p.name_bn : p.name_en}</option>
          ))}
        </select>
      </label>

      <Button className="mt-3 w-full" disabled={!target || rows.length === 0 || confirm.isPending} onClick={() => target && confirm.mutate(target)}>
        {confirm.isPending || !target ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <ListChecks className="h-4 w-4" />}
        {t("check.est_submit")}
      </Button>
      {confirm.isError && (
        <p className="mt-2 text-sm text-trigger">
          {t(confirm.error instanceof ApiError && confirm.error.code === "too_many_requests" ? "app.too_many_requests" : "app.error")}
        </p>
      )}
    </div>
  );
}

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CircleCheck, CircleHelp, FlaskConical, ShieldAlert, Sun, Sunset, UtensilsCrossed } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { useFactorName } from "@/components/insights";
import { MARK } from "@/components/PatternCharts";
import { LoadError, useLang } from "@/components/shell";
import { Badge, Card, Chip, Empty, PageTitle, SectionTitle, Skeleton, type Tone } from "@/components/ui";
import evaluation from "@/data/food_test.json";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { num } from "@/lib/format";
import { keys } from "@/lib/hooks";
import type { FoodTest as FoodTestData, FoodTestOutcome } from "@/lib/schemas";

type Plan = NonNullable<FoodTestData["plan"]>;
type Day = Plan["days"][number];
const MEAL_ICON = { morning: Sun, noon: UtensilsCrossed, evening: Sunset } as const;
const OUTCOME_TONE: Record<FoodTestOutcome, Tone> = { linked: "trigger", not_linked: "ok", unclear: "caution", incomplete: "unsure" };

/** 3-day food test (roadmap F7): a planned check of a food link, from the person's own dishes. */
export function FoodTest() {
  const { t } = useTranslation();
  const name = useFactorName();
  const [params, setParams] = useSearchParams();
  const factor = params.get("factor") ?? "";
  const test = useQuery({ queryKey: keys.foodTest(factor), queryFn: () => api.foodTest(factor || undefined) });
  const data = test.data;

  return (
    <div>
      <Link to="/patterns" className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-brand">
        <ArrowLeft className="h-4 w-4" />
        {t("story.back")}
      </Link>
      <PageTitle title={t("foodtest.title")} subtitle={t("foodtest.subtitle")} />

      {test.isLoading ? (
        <Skeleton className="h-80" />
      ) : test.isError || !data ? (
        <LoadError onRetry={() => void test.refetch()} />
      ) : (
        <>
          {data.candidates.length > 0 && (
            <div className="mb-5" role="group" aria-label={t("foodtest.pick")}>
              <p className="mb-2 text-sm font-semibold text-ink-soft">{t("foodtest.pick")}</p>
              <div className="flex flex-wrap gap-2">
                {data.candidates.map((c) => (
                  <Chip key={c.factor} selected={c.factor === data.factor} onClick={() => setParams({ factor: c.factor }, { replace: true })}>
                    <span className="h-2 w-2 rounded-full" style={{ background: MARK[c.label] }} />
                    {name(c.factor)}
                  </Chip>
                ))}
              </div>
            </div>
          )}

          {!data.available || !data.plan ? (
            <Empty icon={<FlaskConical className="h-8 w-8" />} title={t("foodtest.unavailable_title")}>
              <p>{t(`foodtest.reason_${data.reason ?? "no_plan"}`, { food: data.factor ? name(data.factor) : "" })}</p>
              {(data.reason === "not_enough_data" || data.reason === "nothing_linked") && (
                <Link to="/diary" className="mt-3 inline-block font-semibold text-brand">
                  {t("today.diary_cta")} →
                </Link>
              )}
            </Empty>
          ) : (
            <div className="lg:grid lg:grid-cols-12 lg:items-start lg:gap-6">
              <div className="lg:col-span-8">
                <BeforeYouStart />
                <PlanDays data={data} plan={data.plan} />
              </div>
              <aside className="mt-5 space-y-4 lg:col-span-4 lg:mt-0">
                <HowRead data={data} />
                {data.simulated && <SimulatedResult data={data} />}
              </aside>
            </div>
          )}
        </>
      )}
      <p className="mt-8 rounded-2xl bg-paper-deep/70 p-4 text-sm text-ink-soft">{t("foodtest.footer")}</p>
    </div>
  );
}

function BeforeYouStart() {
  const { t } = useTranslation();
  return (
    <Card className="border-caution/30 bg-caution-soft/40 p-4">
      <h2 className="flex items-center gap-2 font-bold">
        <ShieldAlert className="h-5 w-5 text-caution" />
        {t("foodtest.before_title")}
      </h2>
      <ul className="mt-2 space-y-1.5 text-sm text-ink">
        {[1, 2, 3, 4].map((k) => (
          <li key={k} className="flex gap-2">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-caution" />
            {t(`foodtest.before_${k}`)}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function PlanDays({ data, plan }: { data: FoodTestData; plan: Plan }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const food = name(data.factor ?? "");
  const more = plan.days.filter((d) => d.phase === "more");
  const without = plan.days.filter((d) => d.phase === "without");
  const list = (xs: string[]): string => xs.map(name).join(lang === "bn" ? " ও " : ", ");
  return (
    <div>
      <SectionTitle>{t("foodtest.phase_more", { from: num(1, lang), to: num(data.rules.more_days, lang), food })}</SectionTitle>
      <p className="-mt-1 mb-2.5 text-sm text-ink-soft">
        {t(plan.basis === "one_dish" ? "foodtest.more_one_dish" : "foodtest.more_day_total", { food })}{" "}
        <span className="font-semibold text-trigger">{t("foodtest.in_red", { food })}</span>
      </p>
      <div className="grid gap-2.5 sm:grid-cols-3">
        {more.map((d) => (
          <DayCard key={d.number} d={d} />
        ))}
      </div>
      <SectionTitle>{t("foodtest.phase_without", { from: num(data.rules.more_days + 1, lang), to: num(data.rules.more_days + data.rules.without_days, lang), food })}</SectionTitle>
      <p className="-mt-1 mb-2.5 text-sm text-ink-soft">{t("foodtest.without_text", { food })}</p>
      <div className="grid gap-2.5 sm:grid-cols-3">
        {without.map((d) => (
          <DayCard key={d.number} d={d} />
        ))}
      </div>
      {plan.held_low.length > 0 && <p className="mt-3 rounded-xl bg-paper px-3.5 py-2.5 text-sm text-ink-soft">{t("foodtest.held_low", { list: list(plan.held_low) })}</p>}
    </div>
  );
}

function DayCard({ d }: { d: Day }) {
  const { t } = useTranslation();
  const lang = useLang();
  const meals = (["morning", "noon", "evening"] as const).map((m) => [m, d.foods.filter((f) => f.meal === m)] as const).filter(([, fs]) => fs.length);
  return (
    <Card className={cn("p-3.5", d.phase === "more" ? "border-trigger/25" : "border-ok/25", !d.scored && "border-dashed")}>
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
        <p className="font-bold">{t("foodtest.day", { n: num(d.number, lang) })}</p>
        {!d.scored && <Badge>{t("foodtest.not_counted")}</Badge>}
      </div>
      <ul className="mt-2 space-y-1.5 text-[13px]">
        {meals.map(([meal, fs]) => {
          const Icon = MEAL_ICON[meal];
          return (
            <li key={meal} className="flex gap-2">
              <Icon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-faint" aria-label={t(`time.${meal}`)} />
              <span className="min-w-0 space-y-0.5">
                {fs.map((f) => (
                  <span key={f.dish_id} className={cn("block leading-snug", f.level >= 2 && d.phase === "more" && "font-semibold text-trigger")}>
                    {lang === "bn" && f.name_bn ? f.name_bn : f.name}
                  </span>
                ))}
              </span>
            </li>
          );
        })}
      </ul>
      {!d.scored && <p className="mt-2 text-[11px] leading-snug text-ink-faint">{t("foodtest.not_counted_why")}</p>}
    </Card>
  );
}

function HowRead({ data }: { data: FoodTestData }) {
  const { t } = useTranslation();
  const lang = useLang();
  return (
    <Card className="p-4 text-sm">
      <h2 className="font-bold">{t("foodtest.how_title")}</h2>
      <p className="mt-1 text-ink-soft">{t("foodtest.how_text", { index: data.index_name, min: num(data.rules.min_effect, lang) })}</p>
      <ul className="mt-2.5 space-y-1.5">
        {(["linked", "unclear", "not_linked"] as const).map((o) => (
          <li key={o} className="flex items-start gap-2">
            <Badge tone={OUTCOME_TONE[o]} className="mt-px shrink-0">
              {t(`foodtest.outcome_${o}`)}
            </Badge>
            <span className="text-ink-soft">{t(`foodtest.means_${o}`)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-ink-faint">
        {t("foodtest.accuracy", {
          n: num(evaluation.patients, lang),
          real: num(Math.round((100 * evaluation.real.linked) / Math.max(1, evaluation.real.tested - evaluation.real.no_plan)), lang),
          cleared: num(Math.round((100 * evaluation.false.not_linked) / Math.max(1, evaluation.false.tested - evaluation.false.no_plan)), lang),
          wrong: num(Math.round((100 * evaluation.false.linked) / Math.max(1, evaluation.false.tested - evaluation.false.no_plan)), lang),
        })}
      </p>
    </Card>
  );
}

/** A simulated persona's test days, run with her hidden truth (labelled simulated). */
function SimulatedResult({ data }: { data: FoodTestData }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const sim = data.simulated!;
  const plan = data.plan!;
  const max = Math.max(4, ...sim.days.map((d) => d.index));
  const n = (v: number | null, d = 1): string => (v === null ? "–" : num(v, lang, v % 1 ? d : 0));
  const Icon = sim.outcome === "linked" ? CircleCheck : CircleHelp;
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-bold">{t("foodtest.sim_title")}</h2>
        <Badge tone="unsure">{t("foodtest.simulated")}</Badge>
      </div>
      <p className="mt-0.5 text-xs text-ink-soft">{t("foodtest.sim_sub", { lead: num(data.rules.lead_in_days, lang) })}</p>
      <div className="mt-3 flex h-28 items-end gap-2" role="img" aria-label={t("foodtest.sim_aria", { index: data.index_name })}>
        {sim.days.map((d) => {
          const day = plan.days.find((x) => x.number === d.number)!;
          return (
            <div key={d.number} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
              <span className="text-xs font-semibold tabular-nums">{num(d.index, lang)}</span>
              <span
                className={cn("w-full rounded-t-md", !day.scored && "opacity-40")}
                style={{ height: `${Math.max(4, (d.index / max) * 100)}%`, background: day.phase === "more" ? "var(--color-trigger)" : "var(--color-ok)" }}
              />
              <span className="text-[11px] text-ink-faint">{t("foodtest.day_short", { n: num(d.number, lang) })}</span>
            </div>
          );
        })}
      </div>
      <div className="mt-3 flex items-start gap-2.5 rounded-xl bg-paper p-3">
        <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", sim.outcome === "linked" ? "text-trigger" : sim.outcome === "not_linked" ? "text-ok" : "text-caution")} />
        <div className="text-sm">
          <Badge tone={OUTCOME_TONE[sim.outcome]}>{t(`foodtest.outcome_${sim.outcome}`)}</Badge>
          <p className="mt-1.5 text-ink">
            {t(`foodtest.result_${sim.outcome}`, {
              food: name(data.factor ?? ""),
              more: n(sim.more_average),
              without: n(sim.without_average),
              diff: n(sim.difference),
              index: data.index_name,
            })}
          </p>
        </div>
      </div>
    </Card>
  );
}

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, FileText, FlaskConical, History, Info, NotebookPen, Share2, Stethoscope } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { GutGraph } from "@/components/GutGraph";
import { FactorIcon, PatternCard, RiskCard, useFactorName } from "@/components/insights";
import { WhyDaySheet } from "@/components/why";
import { LoadError, useLang, useProfile } from "@/components/shell";
import { Button, Card, Empty, PageTitle, SectionTitle, Sheet, Skeleton, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { num } from "@/lib/format";
import { MARK } from "@/components/PatternCharts";
import { keys } from "@/lib/hooks";
import type { PatternLabel, Patterns as PatternsData } from "@/lib/schemas";

const ORDER: PatternLabel[] = ["likely_contributor", "possible", "not_linked", "not_enough_data"];
type Scope = "all" | "remission" | "flare";

export function Patterns() {
  const { t } = useTranslation();
  const lang = useLang();
  const [scope, setScope] = useState<Scope>("all");
  const [how, setHow] = useState(false);
  const [unfolded, setUnfolded] = useState<Set<PatternLabel>>(new Set());
  const toggle = (label: PatternLabel): void =>
    setUnfolded((prev) => {
      const next = new Set(prev);
      if (next.has(label)) next.delete(label);
      else next.add(label);
      return next;
    });
  const patterns = useQuery({ queryKey: keys.patterns(scope), queryFn: () => api.patterns(scope) });
  const risk = useQuery({ queryKey: keys.risk, queryFn: api.risk });
  const profile = useProfile();
  const name = useFactorName();
  const data = patterns.data;
  const [selected, setSelected] = useState<string | null>(null);
  const [whyDate, setWhyDate] = useState<string | null>(null);
  // Picking a link in the graph or the summary opens its card (unfolding its group if needed).
  const select = (factor: string): void => {
    const label = data?.results.find((r) => r.factor === factor)?.label;
    if (label && !unfolded.has(label)) setUnfolded((prev) => new Set(prev).add(label));
    setSelected(null);
    requestAnimationFrame(() => setSelected(factor));
  };

  return (
    <div>
      <PageTitle
        title={t("patterns.title")}
        subtitle={t("patterns.subtitle")}
        action={
          <Button variant="ghost" size="icon" aria-label={t("patterns.how_title")} onClick={() => setHow(true)}>
            <Info className="h-5 w-5" />
          </Button>
        }
      />

      <div className="lg:max-w-md">
        <Tabs
          value={scope}
          onChange={setScope}
          tabs={[
            { value: "all", label: t("patterns.scope_all") },
            { value: "remission", label: t("patterns.scope_remission") },
            { value: "flare", label: t("patterns.scope_flare") },
          ]}
        />
      </div>

      <div className="mt-5 lg:grid lg:grid-cols-12 lg:items-start lg:gap-x-6">
        {patterns.isLoading ? (
          <div className="space-y-3 lg:col-span-12">
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
          </div>
        ) : patterns.isError || !data ? (
          <div className="lg:col-span-12">
            <LoadError onRetry={() => void patterns.refetch()} />
          </div>
        ) : !data.enough_data ? (
          <div className="lg:col-span-7">
            <Empty icon={<NotebookPen className="h-8 w-8" />} title={t("patterns.need_more_title")}>
              <p>{t(scope === "all" ? "patterns.need_more" : "patterns.need_more_scope", { have: num(data.days_logged, lang), need: num(data.min_days, lang) })}</p>
              <Link to="/diary" className="mt-3 inline-block font-semibold text-brand">
                {t("today.diary_cta")} →
              </Link>
            </Empty>
          </div>
        ) : (
          <>
            {/* The two things to do with these links, where they can't be missed */}
            <div className="mb-4 grid gap-2.5 sm:grid-cols-2 lg:col-span-12">
              <ActionTile to="/patterns/story" icon={History} title={t("patterns.story_tile")} sub={t("patterns.story_tile_sub")} />
              <ActionTile to="/patterns/test" icon={FlaskConical} title={t("patterns.test_tile")} sub={t("patterns.test_tile_sub")} />
            </div>

            {/* Overview: what the diary says, her hunches against it, and the graph */}
            <Card className="mb-2 p-4 lg:col-span-12 lg:grid lg:grid-cols-12 lg:gap-6 lg:p-6">
              <div className="lg:col-span-5">
                <Summary data={data} onSelect={select} />
              </div>
              <div className="mt-5 border-t border-line pt-4 lg:col-span-7 lg:mt-0 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
                <div className="mb-1 flex items-center justify-between">
                  <h2 className="font-bold">{t("patterns.graph_title")}</h2>
                  <Share2 className="h-4 w-4 text-ink-faint" />
                </div>
                <GutGraph
                  patterns={data.results}
                  name={profile.data?.display_name ?? ""}
                  days={data.days_logged}
                  selected={selected}
                  onSelect={select}
                />
                <NextSteps />
              </div>
            </Card>

            {/* The list: on wide screens it is the only part that moves; the outlook stays in view. */}
            <div className="lg:col-span-7">
              {ORDER.map((label) => {
                const items = data.results.filter((r) => r.label === label);
                if (!items.length) return null;
                const folds = label === "not_linked" || label === "not_enough_data";
                const open = !folds || unfolded.has(label);
                return (
                  <section key={label}>
                    <SectionTitle
                      action={
                        folds && (
                          <button
                            type="button"
                            aria-expanded={open}
                            onClick={() => toggle(label)}
                            className="inline-flex items-center gap-1 text-sm font-semibold text-brand"
                          >
                            {open ? t("patterns.hide_group") : t("patterns.show_details")}
                            <ChevronDown className={cn("h-4 w-4 transition", open && "rotate-180")} />
                          </button>
                        )
                      }
                    >
                      {t(`patterns.group_${label}`)} · {num(items.length, lang)}
                    </SectionTitle>
                    {label === "not_linked" && (
                      <p className="-mt-1 mb-2.5 text-sm text-ink-soft">{t("patterns.not_linked_note")}</p>
                    )}
                    {folds && !open ? (
                      <div className="flex flex-wrap gap-1.5">
                        {items.map((p) => (
                          <button
                            key={p.factor}
                            type="button"
                            onClick={() => select(p.factor)}
                            className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-3 py-1.5 text-sm text-ink transition hover:border-brand/40"
                          >
                            <FactorIcon factor={p.factor} className="h-3.5 w-3.5 text-ink-faint" />
                            {name(p.factor)}
                            <span className="text-xs text-ink-faint">{t("patterns.chip_days", { n: num(p.exposures, lang) })}</span>
                          </button>
                        ))}
                      </div>
                    ) : (
                      <div className="space-y-2.5">
                        {items.map((p) => (
                          <PatternCard
                            key={p.factor}
                            p={p}
                            indexName={data.index_name}
                            timeline={data.timeline ?? []}
                            focused={selected === p.factor}
                            onWhy={setWhyDate}
                          />
                        ))}
                      </div>
                    )}
                  </section>
                );
              })}
            </div>

            <aside className="mt-6 lg:sticky lg:top-24 lg:col-span-5 lg:mt-0 lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto lg:pb-2">
              {scope === "all" && risk.data && (
                <div>
                  <SectionTitle>{t("today.outlook")}</SectionTitle>
                  <RiskCard risk={risk.data} compact />
                </div>
              )}
            </aside>
          </>
        )}
      </div>

      <p className="mt-8 rounded-2xl bg-paper-deep/70 p-4 text-sm text-ink-soft">{t("patterns.footer")}</p>

      <WhyDaySheet date={whyDate} open={whyDate !== null} onOpenChange={(o) => !o && setWhyDate(null)} />

      <Sheet open={how} onOpenChange={setHow} title={t("patterns.how_title")}>
        <ol className="space-y-3 text-[15px] text-ink-soft">
          {[1, 2, 3, 4].map((i) => (
            <li key={i} className="flex gap-3">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-brand-soft text-sm font-bold text-brand-deep">{num(i, lang)}</span>
              <span>{t(`patterns.how_${i}`)}</span>
            </li>
          ))}
        </ol>
      </Sheet>
    </div>
  );
}

/** "What your diary says so far": the links in words, then the person's own hunches against the diary. */
function Summary({ data, onSelect }: { data: PatternsData; onSelect: (factor: string) => void }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const of = (label: PatternLabel) => data.results.filter((r) => r.label === label);
  const likely = of("likely_contributor");
  const possible = of("possible");
  const chips = (items: typeof likely, tone: string) => (
    <div className="mt-1.5 flex flex-wrap gap-1.5">
      {items.map((p) => (
        <button
          key={p.factor}
          type="button"
          onClick={() => onSelect(p.factor)}
          className="inline-flex items-center gap-1.5 rounded-full bg-paper px-2.5 py-1 text-[13px] font-medium text-ink transition hover:bg-paper-deep"
        >
          <span className="h-2 w-2 rounded-full" style={{ background: tone }} />
          {name(p.factor)}
        </button>
      ))}
    </div>
  );
  const hunches = data.hunches ?? [];
  return (
    <div>
      <h2 className="font-bold">{t("patterns.summary_title")}</h2>
      <p className="mt-0.5 text-sm text-ink-faint">{t("patterns.based_on", { days: num(data.days_logged, lang) })}</p>

      <p className="mt-4 text-sm font-semibold text-ink">{t("patterns.summary_likely", { n: num(likely.length, lang) })}</p>
      {likely.length ? chips(likely, MARK.likely_contributor) : <p className="text-sm text-ink-soft">{t("patterns.summary_none")}</p>}
      {possible.length > 0 && (
        <>
          <p className="mt-3 text-sm font-semibold text-ink">{t("patterns.summary_possible", { n: num(possible.length, lang) })}</p>
          {chips(possible, MARK.possible)}
        </>
      )}

      {hunches.length > 0 && (
        <div className="mt-5 rounded-xl bg-paper p-3.5">
          <h3 className="text-sm font-bold">{t("patterns.hunches_title")}</h3>
          <p className="mt-0.5 text-xs text-ink-soft">{t("patterns.hunches_sub")}</p>
          <ul className="mt-2 divide-y divide-line">
            {hunches.map((h) => (
              <li key={h.name} className="py-2 text-sm">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-semibold text-ink">{lang === "bn" && h.name_bn ? h.name_bn : h.name}</span>
                  <span className="shrink-0 text-xs text-ink-faint">{t("patterns.hunch_ticks", { n: num(h.ticks, lang), m: num(h.eaten, lang) })}</span>
                </div>
                {h.linked.length ? (
                  <p className="mt-0.5 text-[13px] text-ink-soft">
                    <span className="mr-1.5 inline-block h-2 w-2 rounded-full align-middle" style={{ background: MARK.likely_contributor }} />
                    {t("patterns.hunch_linked", { list: h.linked.map(name).join(lang === "bn" ? " ও " : ", ") })}
                  </p>
                ) : (
                  <p className="mt-0.5 text-[13px] text-ink-soft">
                    <span className="mr-1.5 inline-block h-2 w-2 rounded-full align-middle" style={{ background: MARK.not_linked }} />
                    {t("patterns.hunch_no_link")}
                  </p>
                )}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-ink-soft">{t("patterns.hunches_note")}</p>
        </div>
      )}

    </div>
  );
}

/** A large link to one of the two follow-ups of this page: story mode and the 3-day food test. */
function ActionTile({ to, icon: Icon, title, sub }: { to: string; icon: typeof History; title: string; sub: string }) {
  return (
    <Link
      to={to}
      className="flex items-center gap-3 rounded-xl border border-brand/25 bg-brand-tint px-4 py-3.5 transition hover:border-brand/50"
    >
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-card text-brand">
        <Icon className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-semibold text-ink">{title}</span>
        <span className="block text-[13px] leading-snug text-ink-soft">{sub}</span>
      </span>
      <span aria-hidden className="font-semibold text-brand">→</span>
    </Link>
  );
}

/** "What you can do next": the step after reading the patterns (keep logging, share, don't cut foods alone). */
function NextSteps() {
  const { t } = useTranslation();
  const steps = [
    { icon: NotebookPen, text: t("patterns.next_log"), to: "/diary", cta: t("patterns.next_log_cta") },
    { icon: FlaskConical, text: t("patterns.next_test"), to: "/patterns/test", cta: t("patterns.next_test_cta") },
    { icon: FileText, text: t("patterns.next_report"), to: "/report", cta: t("patterns.next_report_cta") },
    { icon: Stethoscope, text: t("patterns.next_dietitian") },
  ];
  return (
    <div className="mt-4 rounded-xl bg-paper p-3.5">
      <h3 className="text-sm font-bold">{t("patterns.next_title")}</h3>
      <ul className="mt-2 space-y-2.5">
        {steps.map(({ icon: Icon, text, to, cta }) => (
          <li key={text} className="flex gap-2.5 text-[13px] text-ink-soft">
            <Icon className="mt-0.5 h-4 w-4 shrink-0 text-brand" />
            <span>
              {text}
              {to && (
                <Link to={to} className="ml-1.5 font-semibold text-brand">
                  {cta} →
                </Link>
              )}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

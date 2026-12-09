import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Info, NotebookPen, Share2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { PatternCard, RiskCard } from "@/components/insights";
import { LinkOverview } from "@/components/PatternCharts";
import { LoadError, useLang, useProfile } from "@/components/shell";
import { Button, Card, Empty, PageTitle, SectionTitle, Sheet, Skeleton, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { num } from "@/lib/format";
import { keys } from "@/lib/hooks";
import type { PatternLabel } from "@/lib/schemas";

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
  const data = patterns.data;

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
            {/* The list: on wide screens it is the only part that moves; the overview stays in view. */}
            <div className="lg:col-span-7">
              <p className="mb-1 text-sm text-ink-faint">{t("patterns.based_on", { days: num(data.days_logged, lang) })}</p>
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
                            {open ? t("patterns.hide_group") : t("patterns.show_group", { n: num(items.length, lang) })}
                            <ChevronDown className={cn("h-4 w-4 transition", open && "rotate-180")} />
                          </button>
                        )
                      }
                    >
                      {t(`patterns.group_${label}`)} · {num(items.length, lang)}
                    </SectionTitle>
                    {open && (
                      <div className="space-y-2.5">
                        {items.map((p) => (
                          <PatternCard key={p.factor} p={p} indexName={data.index_name} timeline={data.timeline ?? []} />
                        ))}
                      </div>
                    )}
                  </section>
                );
              })}
            </div>

            <aside className="mt-6 space-y-5 lg:sticky lg:top-24 lg:col-span-5 lg:mt-0 lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto lg:pb-2">
              <Card className="p-4">
                <div className="mb-1 flex items-center justify-between">
                  <h2 className="font-bold">{t("patterns.graph_title")}</h2>
                  <Share2 className="h-4 w-4 text-ink-faint" />
                </div>
                <p className="mb-3 text-sm text-ink-soft">{t("patterns.overview_sub", { name: profile.data?.display_name ?? "" })}</p>
                <LinkOverview patterns={data.results} />
              </Card>
              {scope === "all" && risk.data && (
                <div className="[&>div:first-child]:mt-0">
                  <SectionTitle>{t("today.outlook")}</SectionTitle>
                  <RiskCard risk={risk.data} compact />
                </div>
              )}
            </aside>
          </>
        )}
      </div>

      <p className="mt-8 rounded-2xl bg-paper-deep/70 p-4 text-sm text-ink-soft">{t("patterns.footer")}</p>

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

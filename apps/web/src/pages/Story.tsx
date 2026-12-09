import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ChevronLeft, ChevronRight, Eye, FlaskConical, Pause, Play, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { FactorIcon, useFactorName } from "@/components/insights";
import { MARK } from "@/components/PatternCharts";
import { LoadError, useLang } from "@/components/shell";
import { Badge, Button, Card, Empty, PageTitle, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { monthShort, num, shortDate } from "@/lib/format";
import { keys } from "@/lib/hooks";
import type { PatternLabel, Story as StoryData, StoryStep } from "@/lib/schemas";

const RANK: Record<string, number> = { likely_contributor: 2, possible: 1 };
const PLAY_MS = 1800;

/** Story mode (roadmap F5): the diary replayed, with what the app knew after each step. */
export function Story() {
  const { t } = useTranslation();
  const lang = useLang();
  const story = useQuery({ queryKey: keys.story, queryFn: api.story });
  const [at, setAt] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [revealed, setRevealed] = useState(false);
  const steps = story.data?.steps ?? [];
  const i = at ?? 0;
  const last = steps.length - 1;

  useEffect(() => {
    if (!playing) return;
    if (i >= last) {
      setPlaying(false);
      return;
    }
    const id = window.setTimeout(() => setAt(i + 1), PLAY_MS);
    return () => window.clearTimeout(id);
  }, [playing, i, last]);

  const back = (
    <Link to="/patterns" className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-brand">
      <ArrowLeft className="h-4 w-4" />
      {t("story.back")}
    </Link>
  );
  if (story.isLoading)
    return (
      <div>
        {back}
        <Skeleton className="h-80" />
      </div>
    );
  if (story.isError || !story.data) return <LoadError onRetry={() => void story.refetch()} />;
  if (!steps.length)
    return (
      <div>
        {back}
        <PageTitle title={t("story.title")} subtitle={t("story.subtitle")} />
        <Empty title={t("story.empty_title")}>
          <p>{t("story.empty", { n: num(story.data.min_days, lang) })}</p>
        </Empty>
      </div>
    );

  const step = steps[i]!;
  const prev = i > 0 ? steps[i - 1] : undefined;
  const go = (k: number): void => {
    setPlaying(false);
    setAt(Math.max(0, Math.min(last, k)));
  };
  const stepName = (s: StoryStep): string => (s.is_now ? t("story.now") : t("story.week", { n: num(s.week, lang) }));

  return (
    <div>
      {back}
      <PageTitle title={t("story.title")} subtitle={t("story.subtitle")} />

      <div className="lg:grid lg:grid-cols-12 lg:items-start lg:gap-6">
        <Card className="p-4 lg:col-span-7 lg:p-6">
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-2xl font-bold tracking-tight" aria-live="polite">
              {stepName(step)}
            </h2>
            <span className="text-sm text-ink-faint">
              {t("story.days_logged", { n: num(step.days_logged, lang), date: shortDate(step.until, lang) })}
            </span>
          </div>

          <ReplayStrip data={story.data} until={step.until} />

          <div className="mt-4 flex items-center gap-2">
            <Button variant="outline" size="icon" aria-label={t("story.prev")} disabled={i === 0} onClick={() => go(i - 1)}>
              <ChevronLeft className="h-5 w-5" />
            </Button>
            <input
              type="range"
              min={0}
              max={last}
              step={1}
              value={i}
              onChange={(e) => go(Number(e.target.value))}
              aria-label={t("story.slider")}
              aria-valuetext={stepName(step)}
              className="h-2 flex-1 cursor-pointer accent-[var(--color-brand)]"
            />
            <Button variant="outline" size="icon" aria-label={t("story.next")} disabled={i === last} onClick={() => go(i + 1)}>
              <ChevronRight className="h-5 w-5" />
            </Button>
            <Button
              variant="secondary"
              size="icon"
              aria-label={playing ? t("story.pause") : t("story.play")}
              onClick={() => {
                if (!playing && i === last) setAt(0);
                setPlaying(!playing);
              }}
            >
              {playing ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5" />}
            </Button>
          </div>
          <div className="mt-1.5 flex justify-between px-12 text-[11px] font-semibold text-ink-faint" aria-hidden>
            <span>{stepName(steps[0]!)}</span>
            <span>{stepName(steps[last]!)}</span>
          </div>

          <StepFindings step={step} prev={prev} minDays={story.data.min_days} />
        </Card>

        <div className="mt-5 lg:col-span-5 lg:mt-0">
          {story.data.truth ? (
            i === last ? (
              revealed ? (
                <Truth data={story.data} />
              ) : (
                <Card className="p-5 text-center">
                  <Sparkles className="mx-auto h-8 w-8 text-saffron" />
                  <p className="mt-2 font-bold">{t("story.reveal_title")}</p>
                  <p className="mt-1 text-sm text-ink-soft">{t("story.reveal_text")}</p>
                  <Button className="mt-4" onClick={() => setRevealed(true)}>
                    <Eye className="h-4 w-4" />
                    {t("story.reveal")}
                  </Button>
                </Card>
              )
            ) : (
              <Card className="p-5 text-sm text-ink-soft">
                <p className="font-semibold text-ink">{t("story.hint_title")}</p>
                <p className="mt-1">{t("story.hint_truth")}</p>
              </Card>
            )
          ) : (
            <Card className="p-5 text-sm text-ink-soft">{t("story.hint_real")}</Card>
          )}
        </div>
      </div>
      <p className="mt-8 rounded-2xl bg-paper-deep/70 p-4 text-sm text-ink-soft">{t("story.footer", { version: story.data.version })}</p>
    </div>
  );
}

/** One bar per diary day: the days up to this step in colour (worse days darker), the rest still to come. */
function ReplayStrip({ data, until }: { data: StoryData; until: string }) {
  const { t } = useTranslation();
  const lang = useLang();
  const max = Math.max(4, ...data.timeline.map((d) => d.index ?? 0));
  const months = useMemo(
    () => data.timeline.map((d, k) => (k === 0 || d.date.slice(5, 7) !== data.timeline[k - 1]!.date.slice(5, 7) ? { k, label: monthShort(d.date, lang) } : null)).filter(Boolean) as { k: number; label: string }[],
    [data.timeline, lang],
  );
  const n = data.timeline.length;
  return (
    <div className="mt-4">
      <div className="flex h-24 items-end gap-px" role="img" aria-label={t("story.strip_aria", { index: data.index_name })}>
        {data.timeline.map((d) => {
          const seen = d.date <= until;
          return (
            <span
              key={d.date}
              className="flex-1 rounded-t-[2px] transition-[background,opacity] duration-500"
              style={{
                height: `${Math.max(5, ((d.index ?? 0) / max) * 100)}%`,
                background: seen ? (d.worse ? "var(--color-trigger)" : "var(--color-brand)") : "var(--color-line)",
                opacity: seen ? (d.worse ? 0.9 : 0.45) : 0.6,
              }}
            />
          );
        })}
      </div>
      <div className="relative mt-1 h-4 text-[10px] font-semibold text-ink-faint" aria-hidden>
        {months.map((m) => (
          <span key={m.k} className="absolute" style={{ left: `${(m.k / n) * 100}%` }}>
            {m.label}
          </span>
        ))}
      </div>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-trigger/90" />
          {t("story.legend_worse")}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-brand/45" />
          {t("story.legend_day", { index: data.index_name })}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-line" />
          {t("story.legend_later")}
        </span>
      </div>
    </div>
  );
}

function StepFindings({ step, prev, minDays }: { step: StoryStep; prev?: StoryStep; minDays: number }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  if (!step.enough_data)
    return <p className="mt-5 rounded-xl bg-paper px-4 py-3 text-sm text-ink-soft">{t("story.too_early", { have: num(step.days_logged, lang), need: num(minDays, lang) })}</p>;
  const before = new Map(prev?.found.map((f) => [f.factor, f.label]) ?? []);
  const isNew = (factor: string, label: PatternLabel): boolean => (RANK[label] ?? 0) > (RANK[before.get(factor) ?? ""] ?? 0);
  const dropped = (prev?.found ?? []).filter((f) => !step.found.some((g) => g.factor === f.factor));
  const group = (label: PatternLabel) => step.found.filter((f) => f.label === label);
  return (
    <div className="mt-5 space-y-4">
      {(["likely_contributor", "possible"] as const).map((label) => (
        <section key={label}>
          <h3 className="text-sm font-bold">
            {t(`story.group_${label}`)} · {num(group(label).length, lang)}
          </h3>
          {group(label).length ? (
            <ul className="mt-1.5 flex flex-wrap gap-1.5">
              {group(label).map((f) => (
                <li
                  key={f.factor}
                  className={cn(
                    "animate-pop inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[13px] font-medium",
                    isNew(f.factor, f.label) ? "border-brand/50 bg-brand-tint" : "border-line bg-card",
                  )}
                >
                  <span className="h-2 w-2 rounded-full" style={{ background: MARK[label] }} />
                  <FactorIcon factor={f.factor} className="h-3.5 w-3.5 text-ink-faint" />
                  {name(f.factor)}
                  {isNew(f.factor, f.label) && prev && <Badge tone="brand" className="ml-0.5 px-1.5 py-0 text-[10px]">{t("story.new")}</Badge>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-sm text-ink-soft">{t("story.none_yet")}</p>
          )}
        </section>
      ))}
      {dropped.length > 0 && (
        <p className="text-xs text-ink-soft">{t("story.dropped", { list: dropped.map((f) => name(f.factor)).join(lang === "bn" ? " ও " : ", ") })}</p>
      )}
    </div>
  );
}

/** The simulated persona's hidden truth, against what the app found. */
function Truth({ data }: { data: StoryData }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const truth = data.truth!;
  const list = (xs: string[]): string => xs.map(name).join(lang === "bn" ? " ও " : ", ");
  return (
    <Card className="animate-rise p-5">
      <div className="flex items-center gap-2">
        <Sparkles className="h-5 w-5 text-saffron" />
        <h2 className="font-bold">{t("story.truth_title")}</h2>
      </div>
      <p className="mt-1 text-sm text-ink-soft">{t("story.truth_sub")}</p>
      <ul className="mt-3 divide-y divide-line">
        {truth.factors.map((f) => {
          const found = f.label === "likely_contributor" || f.label === "possible";
          return (
            <li key={f.factor} className="flex items-start gap-3 py-2.5">
              <span className={cn("mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg", found ? "bg-ok-soft text-ok" : "bg-unsure-soft text-unsure")}>
                <FactorIcon factor={f.factor} className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1 text-sm">
                <p className="font-bold">{name(f.factor)}</p>
                <p className="text-[13px] text-ink-soft">{t(`story.how_${f.how}`)}</p>
                <p className={cn("mt-0.5 text-[13px] font-semibold", found ? "text-ok" : "text-unsure")}>
                  {f.label === "likely_contributor"
                    ? f.first_likely_week
                      ? t("story.found_likely_from", { n: num(f.first_likely_week, lang) })
                      : t("story.found_likely")
                    : f.label === "possible"
                      ? t("story.found_possible")
                      : t("story.missed")}
                </p>
              </div>
            </li>
          );
        })}
      </ul>

      {truth.also_flagged.length > 0 && (
        <div className="mt-3 border-t border-line pt-3 text-sm">
          <h3 className="font-bold">{t("story.also_title")}</h3>
          <ul className="mt-1.5 space-y-1.5">
            {truth.also_flagged.map((f) => (
              <li key={f.factor} className="flex gap-2 text-[13px]">
                <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full" style={{ background: MARK[f.label] }} />
                <span>
                  <span className="font-semibold">{name(f.factor)}</span>
                  <span className="text-ink-soft"> · {f.companion ? t("story.companion") : t("story.false_link")}</span>
                </span>
              </li>
            ))}
          </ul>
          {truth.also_flagged.some((f) => !f.companion && f.factor.startsWith("food:")) && (
            <Link to="/patterns/test" className="mt-2.5 inline-flex items-center gap-1.5 text-sm font-semibold text-brand">
              <FlaskConical className="h-4 w-4" />
              {t("story.test_cta")} →
            </Link>
          )}
        </div>
      )}

      {truth.beliefs.map((b) => (
        <p key={b.name} className="mt-3 rounded-xl bg-paper px-3.5 py-2.5 text-[13px] text-ink-soft">
          {t(b.linked.length ? "story.belief_linked" : "story.belief", {
            dish: lang === "bn" && b.name_bn ? b.name_bn : b.name,
            ticks: num(b.ticks, lang),
            eaten: num(b.eaten, lang),
            list: list(b.linked),
          })}
        </p>
      ))}
    </Card>
  );
}

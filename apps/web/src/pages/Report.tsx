import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { TrendChart, useFactorName } from "@/components/insights";
import { useEvery } from "@/components/care";
import { signedKg } from "@/components/weight";
import { LoadError, Logo, PageLoading, useLang } from "@/components/shell";
import { Button, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { dateRange, longDate, num, pct, shortDate } from "@/lib/format";
import { keys } from "@/lib/hooks";
import { cn } from "@/lib/cn";
import type { DaySummary, Report as ReportData } from "@/lib/schemas";

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-line py-1.5 text-sm">
      <dt className="text-ink-soft">{label}</dt>
      <dd className="text-right font-semibold">{value}</dd>
    </div>
  );
}

/** Questions built from the person's own record. Question lists given just before a visit help
 * patients ask more (Cochrane review CD004565); the patient unticks any they don't want printed. */
function useVisitQuestions(r: ReportData): string[] {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const list = (factors: string[]): string => {
    const names = factors.slice(0, 3).map((f) => (lang === "en" ? name(f).replace(/^\p{Lu}(?!\p{Lu})/u, (c) => c.toLowerCase()) : name(f)));
    return new Intl.ListFormat(lang === "bn" ? "bn-BD" : "en-GB", { type: "conjunction" }).format(names);
  };
  const likely = r.contributors.filter((c) => c.label === "likely_contributor");
  const foods = likely.filter((c) => c.group === "food").map((c) => c.factor);
  const habits = likely.filter((c) => c.group === "sleep" || c.group === "stress").map((c) => c.factor);
  const flares = r.periods.filter((p) => p.kind === "flare").length;
  const n = (v: number): string => num(v, lang);
  return [
    foods.length ? t("report.q_foods", { foods: list(foods) }) : null,
    habits.length ? t("report.q_habits", { habits: list(habits) }) : null,
    r.days_with_blood ? t("report.q_blood", { n: n(r.days_with_blood) }) : null,
    r.weight?.loss ? t("report.q_weight", { percent: num(r.weight.loss.percent, lang, 1) }) : null,
    r.adherence.missed ? t("report.q_missed", { n: n(r.adherence.missed) }) : null,
    flares ? t("report.q_flares", { n: n(flares) }) : null,
    t("report.q_diet"),
  ].filter((q): q is string => q !== null);
}

function VisitQuestions({ questions }: { questions: string[] }) {
  const { t } = useTranslation();
  const [off, setOff] = useState<Set<number>>(new Set());
  const flip = (i: number): void => setOff((s) => { const next = new Set(s); if (next.has(i)) next.delete(i); else next.add(i); return next; });
  return (
    <div className="mt-5">
      <h3 className="mb-1 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("report.questions")}</h3>
      <p className="no-print mb-2 text-xs text-ink-faint">{t("report.questions_hint")}</p>
      <ol className="space-y-1.5 text-sm">
        {questions.map((q, i) => (
          <li key={q} className={cn(off.has(i) && "opacity-45 print:hidden")}>
            <label className="flex cursor-pointer items-start gap-2.5">
              <input type="checkbox" checked={!off.has(i)} onChange={() => flip(i)} className="no-print mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-brand)]" />
              <span className="hidden print:inline">☐</span>
              <span className="leading-snug">{q}</span>
            </label>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-xs font-semibold text-ink-soft">{t("report.own_questions")}</p>
      {[0, 1, 2].map((i) => (
        <div key={i} className="h-7 border-b border-dashed border-line" />
      ))}
    </div>
  );
}

function Questions({ report }: { report: ReportData }) {
  return <VisitQuestions questions={useVisitQuestions(report)} />;
}

export function Report() {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const report = useQuery({ queryKey: ["report"], queryFn: () => api.report(90) });
  const periods = useQuery({ queryKey: keys.periods, queryFn: api.periods });
  const every = useEvery(); // before the early returns: hooks must run in the same order every render
  if (report.isLoading || periods.isLoading) return <PageLoading />;
  if (report.isError || !report.data || !periods.data) return <LoadError onRetry={() => void report.refetch()} />;
  const r = report.data;
  const n = (v: number | null, d = 0): string => (v === null ? "–" : num(v, lang, d));
  const days: DaySummary[] = r.series.map((s) => ({ date: s.date, index: s.index, stools: 0, pain: 0, sleep_hours: null, late_night: null, stress: null, medication: "na", period_kind: null, tags: [], food_reaction: false }));
  const adherence = r.adherence.logged ? r.adherence.taken / r.adherence.logged : null;
  const flares = r.periods.filter((p) => p.kind === "flare");
  const verdicts = ["likely_ok", "caution", "likely_trigger", "not_sure"] as const;

  return (
    <div>
      <div className="no-print">
        <PageTitle
          title={t("report.title")}
          subtitle={t("report.subtitle")}
          action={
            <Button onClick={() => window.print()}>
              <Printer className="h-4 w-4" />
              {t("report.print")}
            </Button>
          }
        />
      </div>

      <article className="rounded-2xl border border-line bg-card p-6 shadow-card print:border-0 print:p-0 print:shadow-none">
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
          <div>
            <Logo />
            <h2 className="mt-3 text-2xl font-bold">{t("report.heading")}</h2>
            <p className="text-sm text-ink-soft">{dateRange(r.from, r.to, lang)}</p>
          </div>
          <div className="text-right text-sm">
            <p className="text-lg font-bold">{r.patient.display_name}</p>
            <p className="text-ink-soft">
              {t(`today.dx_${r.patient.diagnosis}`)} · {t(`gut.kind_${r.patient.current_state}`)}
            </p>
          </div>
        </header>

        <section className="mt-5 grid gap-x-8 gap-y-5 sm:grid-cols-2">
          <div>
            <h3 className="mb-1 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("report.symptoms")}</h3>
            <dl>
              <Row label={t("report.days_logged")} value={`${n(r.days_logged)} / ${n(r.days_in_range)}`} />
              <Row label={t("gut.stat_avg", { index: r.index_name })} value={n(r.avg_index, 1)} />
              <Row label={t("report.worst")} value={n(r.worst_index)} />
              <Row label={t("gut.stat_blood")} value={n(r.days_with_blood)} />
              <Row label={t("report.flares")} value={n(flares.length)} />
            </dl>
            <Questions report={r} />
          </div>
          <div>
            <h3 className="mb-1 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("report.adherence")}</h3>
            <dl>
              <Row label={t("report.doses_taken")} value={adherence === null ? "–" : `${pct(adherence, lang)} (${n(r.adherence.taken)}/${n(r.adherence.logged)})`} />
              <Row label={t("report.doses_missed")} value={n(r.adherence.missed)} />
              <Row label={t("report.risk_now")} value={`${t(`risk.badge_${r.risk.level}`)} · ${n(r.risk.score)}/${n(100)}`} />
            </dl>
            {r.weight && (
              <>
                <h3 className="mb-1 mt-4 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("weight.report_title")}</h3>
                <dl>
                  <Row label={t("weight.report_latest")} value={`${t("weight.kg", { value: num(r.weight.latest.kg, lang, 1) })} · ${shortDate(r.weight.latest.date, lang)}`} />
                  {r.weight.first_in_range && r.weight.first_in_range.date !== r.weight.latest.date && (
                    <Row
                      label={t("weight.report_change", { date: shortDate(r.weight.first_in_range.date, lang) })}
                      value={`${signedKg(r.weight.latest.kg - r.weight.first_in_range.kg, lang)} ${t("weight.unit_short")}`}
                    />
                  )}
                  <Row label={t("weight.report_weigh_ins")} value={n(r.weight.weigh_ins)} />
                </dl>
                {r.weight.loss && (
                  <p className="mt-1.5 rounded-lg bg-caution-soft px-2.5 py-1.5 text-xs font-semibold text-caution">
                    {t("weight.report_loss", {
                      percent: num(r.weight.loss.percent, lang, 1),
                      kg: num(r.weight.loss.peak.kg, lang, 1),
                      date: shortDate(r.weight.loss.peak.date, lang),
                    })}
                  </p>
                )}
              </>
            )}
            {(r.medications?.length ?? 0) > 0 && (
              <>
                <h3 className="mb-1 mt-4 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("care.report_medicines")}</h3>
                <ul className="text-sm">
                  {r.medications?.map((m) => (
                    <li key={m.name} className="flex justify-between gap-3 border-b border-line py-1.5">
                      <span className="font-semibold">{m.name}</span>
                      <span className="text-right text-ink-soft">{m.times.join(", ")} · {every(m.every_days)}</span>
                    </li>
                  ))}
                </ul>
                <p className="mt-1 text-xs text-ink-faint">{t("care.report_medicines_note")}</p>
              </>
            )}
            {(r.appointments?.length ?? 0) > 0 && (
              <>
                <h3 className="mb-1 mt-4 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("care.report_tests")}</h3>
                <ul className="text-sm">
                  {r.appointments?.map((a) => (
                    <li key={a.id} className="flex justify-between gap-3 border-b border-line py-1.5">
                      <span className="font-semibold">{t(`care.kind_${a.kind}`)}</span>
                      <span className="text-ink-soft">{shortDate(a.date, lang)}{a.time ? ` · ${a.time}` : ""}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
            <h3 className="mb-1 mt-4 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("report.meals")}</h3>
            <dl>
              {verdicts.map((v) => (
                <Row key={v} label={t(`verdict.${v}`)} value={n(r.meal_verdicts[v] ?? 0)} />
              ))}
            </dl>
          </div>
        </section>

        <section className="mt-6">
          <h3 className="mb-2 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("gut.trend", { index: r.index_name })}</h3>
          <TrendChart days={days} periods={periods.data.periods} activeAt={periods.data.thresholds.active_at} height={190} />
          {flares.length > 0 && (
            <p className="mt-2 text-sm text-ink-soft">
              {t("report.flare_list")}: {flares.map((p) => dateRange(p.start, p.end, lang)).join(" · ")}
            </p>
          )}
        </section>

        <section className="mt-6">
          <h3 className="mb-2 text-[13px] font-bold uppercase tracking-[0.08em] text-ink-faint">{t("report.contributors")}</h3>
          {r.contributors.length ? (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-left text-xs text-ink-faint">
                  <th className="py-1.5 font-semibold">{t("report.col_factor")}</th>
                  <th className="py-1.5 font-semibold">{t("report.col_label")}</th>
                  <th className="py-1.5 text-right font-semibold">{t("patterns.after_this")}</th>
                  <th className="py-1.5 text-right font-semibold">{t("patterns.other_days")}</th>
                </tr>
              </thead>
              <tbody>
                {r.contributors.map((c) => (
                  <tr key={c.factor} className="border-b border-line">
                    <td className="py-1.5 font-semibold">{name(c.factor)}</td>
                    <td className="py-1.5">{t(`patterns.label_${c.label}`)}</td>
                    <td className="tabular py-1.5 text-right">
                      {n(c.hits)}/{n(c.exposures)}
                    </td>
                    <td className="tabular py-1.5 text-right">
                      {n(c.baseline_hits)}/{n(c.baseline_days)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-sm text-ink-soft">{t("report.no_contributors")}</p>
          )}
          <p className="mt-2 text-xs text-ink-faint">{t("report.contributors_note")}</p>
        </section>

        <footer className="mt-6 border-t border-line pt-3 text-xs text-ink-faint">
          <p>{t("report.footer", { index: r.index_name })}</p>
          {r.is_synthetic && <p className="mt-1">{t("report.sample_data")}</p>}
          <p className="mt-1">
            {t("report.generated", { date: longDate(r.to, lang) })} · {t("app.disclaimer")}
          </p>
        </footer>
      </article>
    </div>
  );
}

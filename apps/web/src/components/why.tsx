import { useQuery } from "@tanstack/react-query";
import { ChevronRight, HelpCircle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { clock, longDate, num, shortDate } from "@/lib/format";
import { keys } from "@/lib/hooks";
import type { WhyDay, WhyReason } from "@/lib/schemas";
import { FactorIcon, useFactorName } from "./insights";
import { useLang } from "./shell";
import { Badge, Sheet, Skeleton } from "./ui";

// One colour per reason, in order; the rest of the bar is "not explained by the diary".
const SHARE_COLORS = ["var(--color-trigger)", "var(--color-saffron)", "var(--color-brand)", "var(--color-ink-soft)"];

/** "Why was this day worse?": the day's rise above usual, split into the reasons from the person's own model. */
export function WhyDaySheet({ date, open, onOpenChange }: { date: string | null; open: boolean; onOpenChange: (open: boolean) => void }) {
  const { t } = useTranslation();
  const lang = useLang();
  const why = useQuery({ queryKey: keys.whyDay(date ?? ""), queryFn: () => api.whyDay(date!), enabled: open && !!date });
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title={date ? t("why.title", { date: longDate(date, lang) }) : ""}>
      {why.isLoading || !why.data ? (
        why.isError ? <p className="text-sm text-trigger">{t("app.error")}</p> : <Skeleton className="h-48" />
      ) : (
        <WhyBody why={why.data} />
      )}
    </Sheet>
  );
}

function WhyBody({ why }: { why: WhyDay }) {
  const { t } = useTranslation();
  const lang = useLang();
  const n = (v: number, d = 0): string => num(v, lang, d);
  const pct = (share: number): string => `${n(Math.round(share * 100))}%`;
  return (
    <div className="space-y-4 text-[15px]">
      {why.index !== null && (
        <p className="text-ink-soft">
          {why.usual !== null && why.rise !== null
            ? t(why.worse ? "why.score_worse" : "why.score_usual", {
                index: why.index_name,
                score: n(why.index),
                usual: n(why.usual, why.usual % 1 ? 1 : 0),
                rise: n(why.rise, why.rise % 1 ? 1 : 0),
              })
            : t("why.score_only", { index: why.index_name, score: n(why.index) })}
        </p>
      )}

      {!why.worse ? (
        <p className="rounded-xl bg-ok-soft px-3.5 py-2.5 text-sm text-ok">{t("why.not_worse")}</p>
      ) : !why.enough_data ? (
        <p className="rounded-xl bg-paper px-3.5 py-2.5 text-sm text-ink-soft">{t("why.not_enough")}</p>
      ) : (
        <>
          {why.period_kind === "flare" && <p className="rounded-xl bg-trigger-soft px-3.5 py-2.5 text-sm text-trigger">{t("why.in_flare")}</p>}
          {why.reasons.length > 0 && (
            <div>
              <div className="flex h-3 overflow-hidden rounded-full bg-paper-deep" role="img" aria-label={t("why.bar_aria")}>
                {why.reasons.map((r, i) => (
                  <span key={r.factor} style={{ width: `${r.share * 100}%`, background: SHARE_COLORS[i % SHARE_COLORS.length] }} />
                ))}
              </div>
              <p className="mt-1.5 text-xs text-ink-faint">{t("why.bar_note")}</p>
            </div>
          )}
          {why.reasons.length ? (
            <ul className="divide-y divide-line">
              {why.reasons.map((r, i) => (
                <ReasonRow key={r.factor} r={r} color={SHARE_COLORS[i % SHARE_COLORS.length]!} pct={pct(r.share)} />
              ))}
            </ul>
          ) : (
            <p className="text-sm text-ink-soft">{t("why.no_reasons")}</p>
          )}
          {why.unexplained_share > 0.005 && (
            <p className="flex items-center gap-2 text-sm text-ink-soft">
              <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-paper-deep ring-1 ring-line" />
              {t("why.unexplained", { pct: pct(why.unexplained_share) })}
            </p>
          )}
          {!why.food_logged && <p className="text-sm text-ink-soft">{t("why.no_food")}</p>}
        </>
      )}
      <p className="rounded-xl bg-paper px-3.5 py-2.5 text-xs text-ink-soft">{t("why.footer")}</p>
    </div>
  );
}

function ReasonRow({ r, color, pct }: { r: WhyReason; color: string; pct: string }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const n = (v: number, d = 0): string => num(v, lang, d);
  const when = (w: "day" | "day_before"): string => t(`why.when_${w}`);
  const food = r.factor.startsWith("food:");
  let detail = "";
  const amount = (v: number): string => n(v, v % 1 ? 1 : 0);
  if (food && r.high_dose != null && r.high_dose > 0 && (r.dose != null || r.dose_day_before != null)) {
    detail = t(r.dose_day_before != null && r.day_before ? "why.food_totals" : "why.food_total", {
      dose: amount(r.dose ?? 0),
      before: amount(r.dose_day_before ?? 0),
      high: amount(r.high_dose),
    });
  } else if (r.factor === "sleep:late_night") {
    detail = (r.nights ?? []).map((x) => t(`why.bed_${x.when}`, { time: x.bedtime ? clock(x.bedtime, lang) : "–" })).join(" · ");
  } else if (r.factor === "stress:high") {
    detail = (r.stress ?? []).map((x) => `${t(`diary.stress_${x.level}`)} (${when(x.when)})`).join(" · ");
  } else if (r.factor === "medication:missed_dose") {
    detail = t("why.missed");
  } else if (r.factor.startsWith("period:") && r.period) {
    detail = t("why.period", { name: r.period });
  }
  return (
    <li className="py-3">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-paper-deep text-ink-soft">
          <FactorIcon factor={r.factor} className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
            <span className="font-bold">{name(r.factor)}</span>
            <Badge tone={r.label === "likely_contributor" ? "trigger" : "caution"}>{t(`patterns.label_${r.label}`)}</Badge>
            <span className="ml-auto text-sm font-semibold tabular-nums text-ink">{pct}</span>
          </div>
          <p className="mt-0.5 text-[13px] text-ink-soft">
            {t("why.points", { n: n(r.points, 1) })}
            {!r.on_day && r.day_before && ` · ${t("why.from_day_before")}`}
          </p>
          {detail && <p className="mt-1 text-[13px] text-ink">{detail}</p>}
          {food && (r.dishes?.length ?? 0) > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {r.dishes!.map((d, i) => (
                <span key={`${d.name}-${d.when}-${i}`} className={cn("rounded-lg px-2 py-0.5 text-xs", d.when === "day" ? "bg-paper text-ink" : "bg-paper/60 text-ink-soft")}>
                  {lang === "bn" && d.name_bn ? d.name_bn : d.name}
                  {d.portion && d.portion !== "normal" ? ` (${t(`portion.${d.portion}`)})` : ""}
                  <span className="ml-1 text-ink-faint">· {when(d.when)}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

/** A one-line prompt for a worse day, opening the sheet: on Today (yesterday) and in the diary (a past day). */
export function WhyDayPrompt({ date, variant = "card", className }: { date: string; variant?: "card" | "link"; className?: string }) {
  const { t } = useTranslation();
  const lang = useLang();
  const [open, setOpen] = useState(false);
  return (
    <>
      {variant === "card" ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className={cn("flex w-full items-center gap-3 rounded-2xl border border-trigger/20 bg-trigger-soft/60 p-4 text-left transition hover:border-trigger/40", className)}
        >
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-card text-trigger">
            <HelpCircle className="h-5 w-5" />
          </span>
          <span className="flex-1 text-sm leading-snug">
            <span className="block font-bold text-ink">{t("why.prompt_title", { date: shortDate(date, lang) })}</span>
            <span className="text-ink-soft">{t("why.prompt_text")}</span>
          </span>
          <ChevronRight className="h-5 w-5 shrink-0 text-ink-faint" />
        </button>
      ) : (
        <button type="button" onClick={() => setOpen(true)} className={cn("inline-flex items-center gap-1.5 text-sm font-semibold text-brand", className)}>
          <HelpCircle className="h-4 w-4" />
          {t("why.link")}
        </button>
      )}
      <WhyDaySheet date={date} open={open} onOpenChange={setOpen} />
    </>
  );
}

/** The prompt for a given day, shown only when the diary marks it as worse than usual. */
export function WhyIfWorse({ date, className }: { date: string; className?: string }) {
  const days = useQuery({ queryKey: keys.days(180), queryFn: () => api.days(180) });
  const day = days.data?.days.find((d) => d.date === date);
  if (!day?.worse) return null;
  return <WhyDayPrompt date={date} className={className} />;
}

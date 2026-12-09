import { useState } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/cn";
import { monthShort, num, pct, shortDate } from "@/lib/format";
import type { Pattern, PatternLabel, TimelineDay } from "@/lib/schemas";
import { useFactorName } from "./insights";
import { useLang } from "./shell";

/**
 * Mark colours for the pattern charts, checked with the dataviz palette validator (light surface):
 * red / dark amber / green pass lightness, chroma, colour-blind separation and 3:1 contrast.
 * Grey is the de-emphasis colour for "other days", never a category.
 */
export const MARK: Record<PatternLabel, string> = {
  likely_contributor: "#b93a26",
  possible: "#c48a12",
  not_linked: "#24744a",
  not_enough_data: "#9aa59f",
};
const OTHER = "#9aa59f";

const rate = (hits: number, n: number): number => (n ? hits / n : 0);

// ---------------------------------------------------------------- overview (dumbbell)

/**
 * "Your links at a glance": one row per factor, a grey dot for how often other days were worse and a
 * coloured dot for how often a worse day followed this factor. Linear and sorted, so every label fits
 * (a radial layout overlapped labels and is no easier to read).
 */
export function LinkOverview({ patterns }: { patterns: Pattern[] }) {
  const { t } = useTranslation();
  const lang = useLang();
  const name = useFactorName();
  const [showAll, setShowAll] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const shown = patterns.filter((p) => p.label !== "not_enough_data");
  const linked = shown.filter((p) => p.label === "likely_contributor" || p.label === "possible");
  const rows = showAll || linked.length === 0 ? shown : linked;
  const hidden = shown.length - rows.length;

  return (
    <figure>
      <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-soft">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: OTHER }} />
          {t("patterns.legend_other")}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="flex -space-x-0.5">
            {(["likely_contributor", "possible", "not_linked"] as const).map((k) => (
              <span key={k} className="h-2.5 w-2.5 rounded-full ring-1 ring-card" style={{ background: MARK[k] }} />
            ))}
          </span>
          {t("patterns.legend_after_coloured")}
        </span>
      </div>

      <div className="relative">
        {/* Gridlines at 0, 50 and 100%: solid hairlines behind the rows */}
        <div className="pointer-events-none absolute inset-y-0 left-[42%] right-12">
          {[0, 50, 100].map((g) => (
            <span key={g} className="absolute inset-y-0 w-px bg-line" style={{ left: `${g}%` }} />
          ))}
        </div>
        <ul className="relative">
          {rows.map((p) => {
            const after = rate(p.hits, p.exposures);
            const other = rate(p.baseline_hits, p.baseline_days);
            const lo = Math.min(after, other);
            const hi = Math.max(after, other);
            const active = hover === p.factor;
            const tip = t("patterns.overview_tip", {
              a: num(p.hits, lang), n: num(p.exposures, lang), b: num(p.baseline_hits, lang), m: num(p.baseline_days, lang),
            });
            return (
              <li
                key={p.factor}
                tabIndex={0}
                aria-label={`${name(p.factor)}: ${tip}`}
                onPointerEnter={() => setHover(p.factor)}
                onPointerLeave={() => setHover(null)}
                onFocus={() => setHover(p.factor)}
                onBlur={() => setHover(null)}
                className={cn("flex h-8 items-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-brand/40", active && "bg-paper")}
              >
                <span className="w-[42%] truncate pr-3 text-[13px] font-medium text-ink">{name(p.factor)}</span>
                <span className="relative h-full flex-1">
                  <span
                    className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded-full bg-ink-faint/40"
                    style={{ left: `${lo * 100}%`, width: `${(hi - lo) * 100}%` }}
                  />
                  <span
                    className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-card"
                    style={{ left: `${other * 100}%`, background: OTHER }}
                  />
                  <span
                    className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-card"
                    style={{ left: `${after * 100}%`, background: MARK[p.label] }}
                  />
                </span>
                <span className="w-12 text-right text-xs font-semibold tabular-nums text-ink-soft">{pct(after, lang)}</span>
              </li>
            );
          })}
        </ul>
        <div className="relative ml-[42%] mr-12 h-4 text-[11px] text-ink-faint tabular-nums">
          {[0, 0.5, 1].map((g) => (
            <span key={g} className="absolute -translate-x-1/2" style={{ left: `${g * 100}%` }}>
              {pct(g, lang)}
            </span>
          ))}
        </div>
      </div>

      <p className="mt-2 min-h-[2.5rem] text-xs text-ink-soft" aria-live="polite">
        {hover
          ? (() => {
              const p = rows.find((r) => r.factor === hover)!;
              return `${name(p.factor)}: ${t("patterns.overview_tip", {
                a: num(p.hits, lang), n: num(p.exposures, lang), b: num(p.baseline_hits, lang), m: num(p.baseline_days, lang),
              })}`;
            })()
          : t("patterns.overview_note")}
      </p>
      {(hidden > 0 || showAll) && linked.length > 0 && (
        <button type="button" onClick={() => setShowAll((v) => !v)} className="mt-1 text-sm font-semibold text-brand">
          {showAll ? t("patterns.overview_less") : t("patterns.overview_more", { n: num(hidden, lang) })}
        </button>
      )}
    </figure>
  );
}

// ---------------------------------------------------------------- day strip

/**
 * The person's daily score as thin columns (darker on worse days), with a mark under every day the
 * factor happened, so "it happened, then a bad day" can be seen, not just counted.
 */
export function DayStrip({ timeline, days, tone }: { timeline: TimelineDay[]; days: string[]; tone: string }) {
  const { t } = useTranslation();
  const lang = useLang();
  const [hover, setHover] = useState<number | null>(null);
  if (!timeline.length) return null;
  const on = new Set(days);
  const max = Math.max(4, ...timeline.map((d) => d.index ?? 0));
  const months: { at: number; label: string }[] = [];
  timeline.forEach((d, i) => {
    if (i === 0 || d.date.slice(5, 7) !== timeline[i - 1]!.date.slice(5, 7)) {
      months.push({ at: i, label: monthShort(d.date, lang) });
    }
  });
  const h = hover !== null ? timeline[hover]! : null;

  return (
    <div>
      <div
        className="relative flex h-16 items-end gap-px"
        onPointerLeave={() => setHover(null)}
        role="img"
        aria-label={t("patterns.strip_aria", { n: num(timeline.length, lang), k: num(on.size, lang) })}
      >
        {timeline.map((d, i) => (
          <span
            key={d.date}
            onPointerEnter={() => setHover(i)}
            className="flex h-full flex-1 flex-col justify-end"
          >
            <span
              className={cn("w-full rounded-t-[2px]", hover === i && "opacity-70")}
              style={{
                height: `${Math.max(6, ((d.index ?? 0) / max) * 100)}%`,
                background: d.worse ? "var(--color-ink-soft)" : "var(--color-line)",
              }}
            />
          </span>
        ))}
      </div>
      <div className="mt-1 flex h-2 gap-px" aria-hidden>
        {timeline.map((d) => (
          <span key={d.date} className="flex-1 rounded-[1px]" style={{ background: on.has(d.date) ? tone : "transparent" }} />
        ))}
      </div>
      <div className="relative mt-1 h-4 text-[10px] text-ink-faint">
        {months.map((m) => (
          <span key={m.at} className="absolute" style={{ left: `${(m.at / timeline.length) * 100}%` }}>
            {m.label}
          </span>
        ))}
      </div>
      <div className="mt-1 flex min-h-[1.25rem] flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-ink-soft">
        {h ? (
          <span className="font-medium text-ink">
            {shortDate(h.date, lang)} · {t("patterns.strip_score", { score: h.index === null ? "—" : num(h.index, lang) })}
            {h.worse ? ` · ${t("patterns.strip_worse")}` : ""}
            {on.has(h.date) ? ` · ${t("patterns.strip_with")}` : ""}
          </span>
        ) : (
          <>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-1.5 rounded-sm bg-ink-soft" />{t("patterns.strip_worse")}</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-1.5 rounded-sm bg-line" />{t("patterns.strip_other")}</span>
            <span className="inline-flex items-center gap-1"><span className="h-1.5 w-2.5 rounded-sm" style={{ background: tone }} />{t("patterns.strip_with")}</span>
          </>
        )}
      </div>
    </div>
  );
}

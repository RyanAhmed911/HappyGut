import { useState } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/cn";
import { monthShort, num, shortDate } from "@/lib/format";
import type { PatternLabel, TimelineDay } from "@/lib/schemas";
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

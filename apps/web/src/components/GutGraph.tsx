import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { num } from "@/lib/format";
import type { Pattern, PatternLabel } from "@/lib/schemas";
import { useFactorName } from "./insights";
import { MARK } from "./PatternCharts";
import { useLang } from "./shell";

type Ring = Exclude<PatternLabel, "not_enough_data">;
const RINGS: Ring[] = ["likely_contributor", "possible", "not_linked"];

/** Geometry for a wide card and for a phone; labels keep a readable size in both. */
const WIDE = { w: 740, h: 430, rings: [84, 136, 186], font: 14.5, gap: 26, chars: 24, centre: 36, node: 7 };
const COMPACT = { w: 440, h: 440, rings: [56, 92, 128], font: 13.5, gap: 18, chars: 10, centre: 30, node: 6 };

function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const obs = new ResizeObserver(([e]) => setWidth(e!.contentRect.width));
    obs.observe(ref.current);
    return () => obs.disconnect();
  }, []);
  return [ref, width];
}

/**
 * The Personal Gut Graph: the person in the middle, one dot per food type or habit.
 * Position carries the meaning (inner ring = likely linked, middle = possible, outer = no link so far),
 * because position reads better than colour or size in ego-network layouts. Foods sit on the left and
 * habits on the right; the strongest links sit level with the centre, where labels have the most room.
 * Dot size: how often it happened. Line thickness: how much more often a worse day followed it.
 */
export function GutGraph({
  patterns, name, days, selected, onSelect,
}: { patterns: Pattern[]; name: string; days: number; selected?: string | null; onSelect?: (factor: string) => void }) {
  const { t } = useTranslation();
  const lang = useLang();
  const label = useFactorName();
  const [box, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<string | null>(null);
  const g = width > 0 && width < 520 ? COMPACT : WIDE;
  const cx = g.w / 2;
  const cy = g.h / 2;
  const nodes = patterns.filter((p): p is Pattern & { label: Ring } => p.label !== "not_enough_data");
  const maxExp = Math.max(1, ...nodes.map((p) => p.exposures));
  const rate = (h: number, n: number): number => (n ? h / n : 0);

  const radius = (p: Pattern): number => g.node + 7 * Math.sqrt(p.exposures / maxExp);
  // Foods on the left (centred on 180°), habits on the right (centred on 0°). Each ring spaces its own
  // dots (strongest level with the centre, then alternating above and below), so dots never overlap.
  type Placed = { p: (typeof nodes)[number]; x: number; y: number; r: number; left: boolean; ly: number };
  const placeSide = (items: typeof nodes, centre: number): Placed[] => {
    const out: Placed[] = [];
    RINGS.forEach((ring, ri) => {
      const R = g.rings[ri]!;
      const onRing = items.filter((p) => p.label === ring).sort((a, b) => b.probability - a.probability);
      if (!onRing.length) return;
      const minStep = ((2 * (g.node + 7) + 8) / R) * (180 / Math.PI);
      const step = Math.max(minStep, Math.min(28, 140 / Math.max(1, onRing.length)));
      const shift = ri % 2 ? step / 2 : 0; // stagger rings so dots on different rings don't line up
      onRing.forEach((p, i) => {
        const k = Math.ceil(i / 2) * (i % 2 ? -1 : 1);
        const deg = centre + k * step + (onRing.length % 2 === 0 ? shift + step / 2 : shift);
        const a = (deg * Math.PI) / 180;
        out.push({ p, x: cx + R * Math.cos(a), y: cy + R * Math.sin(a), r: radius(p), left: Math.cos(a) < 0, ly: 0 });
      });
    });
    // Labels: a column outside the rings, in the dots' vertical order, at least one line apart.
    const line = g.font + 4;
    out.sort((a, b) => a.y - b.y);
    out.forEach((n, i) => (n.ly = Math.max(n.y, i ? out[i - 1]!.ly + line : 16)));
    const over = (out.at(-1)?.ly ?? 0) - (g.h - 26);
    if (over > 0) out.forEach((n) => (n.ly = Math.max(16 + out.indexOf(n) * line, n.ly - over)));
    return out;
  };
  const placed = [...placeSide(nodes.filter((p) => p.group === "food"), 180), ...placeSide(nodes.filter((p) => p.group !== "food"), 0)];
  const column = (left: boolean): number => cx + (left ? -1 : 1) * (g.rings[2]! + g.gap);
  const active = hover ?? selected ?? null;
  const focus = placed.find((x) => x.p.factor === active)?.p;
  const short = (text: string): string => (text.length > g.chars ? `${text.slice(0, g.chars - 1)}…` : text);

  return (
    <figure ref={box}>
      <svg viewBox={`0 0 ${g.w} ${g.h}`} className="mx-auto block w-full" role="group" aria-label={t("patterns.graph_title")}>
        {/* Rings, labelled where they cross the top */}
        {RINGS.map((ring, i) => (
          <g key={ring}>
            <circle cx={cx} cy={cy} r={g.rings[i]} fill="none" stroke="var(--color-line)" strokeWidth={1} />
            <text
              x={cx}
              y={cy - g.rings[i]! - 5}
              textAnchor="middle"
              className="fill-ink-faint font-semibold"
              style={{ fontSize: g.font - 2, paintOrder: "stroke", stroke: "var(--color-card)", strokeWidth: 4 }}
            >
              {t(`patterns.ring_${ring}`)}
            </text>
          </g>
        ))}
        <text x={g.w * 0.04} y={g.h - 10} className="fill-ink-faint font-bold uppercase" style={{ fontSize: g.font - 2.5, letterSpacing: "0.08em" }}>
          {t("patterns.side_food")}
        </text>
        <text x={g.w * 0.96} y={g.h - 10} textAnchor="end" className="fill-ink-faint font-bold uppercase" style={{ fontSize: g.font - 2.5, letterSpacing: "0.08em" }}>
          {t("patterns.side_habits")}
        </text>

        {placed.map(({ p, x, y, r, left, ly }) => {
          const diff = Math.max(0, rate(p.hits, p.exposures) - rate(p.baseline_hits, p.baseline_days));
          const linked = p.label !== "not_linked";
          const dim = active !== null && active !== p.factor;
          const text = label(p.factor);
          const col = column(left);
          const dir = left ? -1 : 1;
          const tip = t("patterns.overview_tip", { a: num(p.hits, lang), n: num(p.exposures, lang), b: num(p.baseline_hits, lang), m: num(p.baseline_days, lang) });
          return (
            <g
              key={p.factor}
              role="button"
              tabIndex={0}
              aria-label={`${text}, ${t(`patterns.label_${p.label}`)}: ${tip}`}
              aria-pressed={selected === p.factor}
              onPointerEnter={() => setHover(p.factor)}
              onPointerLeave={() => setHover(null)}
              onFocus={() => setHover(p.factor)}
              onBlur={() => setHover(null)}
              onClick={() => onSelect?.(p.factor)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onSelect?.(p.factor);
                }
              }}
              className="cursor-pointer outline-none"
              style={{ opacity: dim ? 0.28 : 1, transition: "opacity 0.15s" }}
            >
              <line
                x1={cx}
                y1={cy}
                x2={x}
                y2={y}
                stroke={linked ? MARK[p.label] : "var(--color-ink-faint)"}
                strokeWidth={linked ? 1.5 + diff * 9 : 1}
                strokeOpacity={linked ? 0.5 : 0.22}
                strokeDasharray={p.label === "possible" ? "5 4" : undefined}
                strokeLinecap="round"
              />
              {/* Leader to the label column: hairline, behind the dots */}
              <polyline
                points={`${x + dir * (r + 2)},${y} ${col - dir * 14},${ly} ${col - dir * 4},${ly}`}
                fill="none"
                stroke="var(--color-ink-faint)"
                strokeOpacity={0.35}
                strokeWidth={1}
              />
              <circle cx={x} cy={y} r={Math.max(r + 6, 14)} fill="transparent" />
              <circle cx={x} cy={y} r={r} fill={MARK[p.label]} fillOpacity={linked ? 0.95 : 0.6} stroke="var(--color-card)" strokeWidth={2} />
              {selected === p.factor && <circle cx={x} cy={y} r={r + 4} fill="none" stroke={MARK[p.label]} strokeWidth={2} />}
              <rect x={left ? col - 200 : col} y={ly - g.font / 2 - 3} width={200} height={g.font + 6} fill="transparent" />
              <text
                x={col}
                y={ly}
                dy="0.35em"
                textAnchor={left ? "end" : "start"}
                className={linked ? "fill-ink font-semibold" : "fill-ink-soft"}
                style={{ fontSize: g.font }}
              >
                {short(text)}
              </text>
            </g>
          );
        })}

        <circle cx={cx} cy={cy} r={g.centre} fill="var(--color-brand)" />
        <circle cx={cx} cy={cy} r={g.centre + 6} fill="none" stroke="var(--color-brand)" strokeOpacity={0.2} strokeWidth={3} />
        <text x={cx} y={cy - 2} textAnchor="middle" className="fill-white font-bold" style={{ fontSize: g.font + 0.5 }}>
          {name.slice(0, 10)}
        </text>
        <text x={cx} y={cy + 13} textAnchor="middle" className="fill-white/80" style={{ fontSize: g.font - 3 }}>
          {t("patterns.graph_days", { n: num(days, lang) })}
        </text>
      </svg>

      <figcaption className="mt-2 min-h-[2.75rem] text-center text-sm text-ink-soft" aria-live="polite">
        {focus ? (
          <>
            <span className="font-semibold text-ink">{label(focus.factor)}</span> · {t(`patterns.label_${focus.label}`)}
            <br />
            {t("patterns.overview_tip", {
              a: num(focus.hits, lang), n: num(focus.exposures, lang), b: num(focus.baseline_hits, lang), m: num(focus.baseline_days, lang),
            })}
          </>
        ) : (
          t("patterns.graph_hint")
        )}
      </figcaption>
    </figure>
  );
}

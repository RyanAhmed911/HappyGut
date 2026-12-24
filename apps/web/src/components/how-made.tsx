import { BookOpen, ChevronDown, Cog, EyeOff, ListChecks, PenLine, ScanSearch, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/cn";
import { num } from "@/lib/format";
import type { AnswerTrace, RouteTrace } from "@/lib/schemas";
import { useLang } from "./shell";

/** A readable name for a model id ("gemini-3.5-flash-lite" → "Gemini Flash-Lite"). */
export function modelName(id: string): string {
  const m = id.toLowerCase();
  if (m.includes("prompt-guard")) return "Llama Prompt Guard 2";
  if (m.startsWith("gemma")) return "Gemma 4";
  if (m.startsWith("gemini") && m.includes("flash-lite")) return "Gemini Flash-Lite";
  if (m.startsWith("gemini") && m.includes("flash")) return "Gemini Flash";
  if (m.includes("gpt-oss-120b")) return "GPT-OSS 120B";
  if (m.includes("gpt-oss-20b")) return "GPT-OSS 20B";
  if (m.includes("qwen")) return "Qwen 3";
  if (m.includes("embedding")) return "Gemini Embedding";
  return id;
}

function provider(id: string): string {
  return id.startsWith("gemini") || id.startsWith("gemma") ? "Google AI Studio" : "Groq";
}

type Step = { icon: typeof Cog; title: string; detail: string; ai: boolean; extra?: string[]; tokens?: number; cached?: number };

/** Input + output tokens the providers reported over these routes (every model tried, including rewrites). */
function tokens(routes: (RouteTrace | null | undefined)[]): number {
  return routes.reduce((sum, r) => sum + (r?.tokens_in ?? 0) + (r?.tokens_out ?? 0), 0);
}

/** Input tokens the providers served from their prompt cache (part of the tokens above, at a lower price). */
function cachedTokens(routes: (RouteTrace | null | undefined)[]): number {
  return routes.reduce((sum, r) => sum + (r?.tokens_cached ?? 0), 0);
}

/** One line per model that was tried before the one that answered: "Gemini Flash-Lite: out of free quota". */
function tried(route: RouteTrace | null | undefined, t: TFunction): string[] {
  if (!route) return [];
  return route.attempts
    .filter((a) => a.model !== route.model || a.outcome !== "ok")
    .map((a) => t("how.tried", { model: modelName(a.model), why: t(`how.outcome.${a.outcome === "error" || a.outcome === "skipped" || a.outcome === "weak" ? a.reason || a.outcome : "ok"}`) }));
}

function roleOf(route: RouteTrace | null | undefined): string {
  return route?.attempts.find((a) => a.model === route.model && a.outcome !== "error" && a.outcome !== "skipped")?.role ?? "first";
}

export function HowMade({ trace }: { trace: AnswerTrace }) {
  const { t } = useTranslation();
  const lang = useLang();
  const [open, setOpen] = useState(false);

  const p = trace.perception;
  const steps: Step[] = [];
  if (trace.input === "text") {
    steps.push({ icon: EyeOff, title: t("how.privacy"), ai: false,
      detail: trace.pii_removed > 0 ? t("how.privacy_removed", { n: num(trace.pii_removed, lang) }) : t("how.privacy_none") });
  }
  steps.push(p.method === "model"
    ? { icon: ScanSearch, title: t(`how.read_${trace.input}`), ai: true,
        detail: p.route?.cached ? t("how.cached", { model: modelName(p.route.model) })
          : t(`how.role.${roleOf(p.route)}.${p.route?.task ?? "perceive_text_en"}`, { model: modelName(p.route?.model ?? p.model), provider: provider(p.route?.model ?? p.model) }),
        extra: tried(p.route, t), tokens: tokens([p.route]), cached: cachedTokens([p.route]) }
    : { icon: ScanSearch, title: t(`how.read_${trace.input}`), ai: false, detail: t("how.name_match"), extra: tried(p.route, t) });
  if (trace.screen) {
    steps.push({ icon: ShieldCheck, title: t("how.screen"), ai: true,
      detail: t(trace.screen.flagged ? "how.screen_flagged" : "how.screen_ok", { model: modelName(trace.screen.model) }) });
  }
  const ing = trace.ingredients;
  if (ing) {
    steps.push({ icon: ListChecks, title: t("how.ingredients"), ai: true, detail: t("how.ingredients_model", { model: modelName(ing.model) }),
      extra: tried(ing.route, t), tokens: tokens([ing.route]), cached: cachedTokens([ing.route]) });
  }
  steps.push({ icon: Cog, title: t("how.verdict"), ai: false, detail: t("how.verdict_engine", { version: trace.verdict.engine_version ?? "" }) });
  if (trace.retrieval) {
    steps.push({ icon: BookOpen, title: t("how.retrieval"), ai: false,
      detail: trace.retrieval.found > 0 ? t("how.retrieval_found", { count: trace.retrieval.found, n: num(trace.retrieval.found, lang) }) : t("how.retrieval_none") });
  }
  const e = trace.explanation;
  const last = e.routes.at(-1);
  const rejected = e.guard_problems?.length
    ? [t("how.rejected", { reasons: e.guard_problems.map((p) => t(`how.problem.${p}`, { defaultValue: p })).join(", ") })]
    : [];
  steps.push(e.source === "model"
    ? { icon: PenLine, title: t("how.explanation"), ai: true,
        detail: t(e.cached || last?.cached ? "how.explain_cached" : e.guard_retries > 0 ? "how.explain_escalated" : "how.explain_model", { model: modelName(last?.model ?? e.model), n: num(e.citations, lang) }),
        extra: [...e.routes.flatMap((r) => tried(r, t)), ...rejected], tokens: tokens(e.routes), cached: cachedTokens(e.routes) }
    : { icon: PenLine, title: t("how.explanation"), ai: false, detail: t("how.explain_template"),
        extra: [...e.routes.flatMap((r) => tried(r, t)), ...rejected] });

  const aiSteps = steps.filter((s) => s.ai).length;
  const totalTokens = steps.reduce((sum, s) => sum + (s.tokens ?? 0), 0);
  return (
    <div className="rounded-2xl border border-line bg-card px-4 py-3">
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open}
        className="flex w-full items-center justify-between gap-3 text-left text-sm font-semibold text-ink-soft">
        <span>
          {t("how.title")}
          <span className="ml-2 font-normal text-ink-faint">{t("how.summary", { ai: num(aiSteps, lang), all: num(steps.length, lang) })}</span>
        </span>
        <ChevronDown className={cn("h-4 w-4 shrink-0 transition", open && "rotate-180")} />
      </button>
      {open && (
        <ol className="mt-3 space-y-3">
          {steps.map((s, i) => (
            <li key={i} className="flex gap-3">
              <span className={cn("mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full", s.ai ? "bg-brand-tint text-brand-deep" : "bg-paper-deep text-ink-soft")}>
                <s.icon className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0 text-sm">
                <p className="font-semibold">
                  {s.title}
                  <span className={cn("ml-2 rounded-full px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide", s.ai ? "bg-brand-tint text-brand-deep" : "bg-paper-deep text-ink-soft")}>
                    {t(s.ai ? "how.ai" : "how.no_ai")}
                  </span>
                </p>
                <p className="text-ink-soft">{s.detail}</p>
                {s.extra?.map((x, j) => <p key={j} className="text-xs text-ink-faint">{x}</p>)}
                {s.tokens ? <p className="text-xs text-ink-faint">{t("how.tokens", { n: num(s.tokens, lang) })}</p> : null}
                {s.cached ? <p className="text-xs text-ink-faint">{t("how.tokens_cached", { n: num(s.cached, lang) })}</p> : null}
              </div>
            </li>
          ))}
          {totalTokens > 0 && <li className="text-xs text-ink-faint">{t("how.tokens_total", { n: num(totalTokens, lang) })}</li>}
        </ol>
      )}
    </div>
  );
}

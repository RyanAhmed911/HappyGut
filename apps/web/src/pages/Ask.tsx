import { useMutation } from "@tanstack/react-query";
import { ArrowRight, BookOpen, ChevronDown, Cog, EyeOff, FileText, Loader2, MessageCircleQuestion, PenLine, Send, User } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { modelName } from "@/components/how-made";
import { useLang } from "@/components/shell";
import { Button, Card, PageTitle, inputClass } from "@/components/ui";
import { Escalation, VerdictPill } from "@/components/verdict";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { num } from "@/lib/format";
import type { AskResponse, AskSource } from "@/lib/schemas";

type Turn = { question: string; reply?: AskResponse; failed?: boolean; limited?: boolean };

const SUGGESTED = ["why_yesterday", "can_i_have", "linked", "research", "lately", "test"] as const;

function SourceRow({ s }: { s: AskSource }) {
  const { t } = useTranslation();
  if (s.type === "paper") {
    return (
      <li className="rounded-xl bg-paper-deep p-3">
        <p className="flex items-center gap-1.5 text-xs font-bold text-ink-soft"><BookOpen className="h-3.5 w-3.5" />{t("check.cite_paper")}</p>
        <blockquote lang="en" className="mt-1 border-l-2 border-line pl-2 text-sm italic">“{s.quote}”</blockquote>
        <p className="mt-1 text-xs text-ink-faint">
          {s.url ? <a href={s.url} target="_blank" rel="noreferrer" className="underline">{s.citation}</a> : s.citation}
          {s.licence && <> · {s.licence}</>}
        </p>
      </li>
    );
  }
  const label = t(`ask.source_${s.type}`, { defaultValue: s.type });
  const body = (
    <span className="flex items-center gap-2">
      {s.type === "personal" || s.type === "day" ? <User className="h-3.5 w-3.5" /> : <FileText className="h-3.5 w-3.5" />}
      <span className="font-semibold">{label}</span>
      {s.label && <span className="text-ink-faint">· {s.label}</span>}
      {s.link && <ArrowRight className="ml-auto h-3.5 w-3.5" />}
    </span>
  );
  return (
    <li className="rounded-xl border border-line px-3 py-2 text-sm">
      {s.link ? <Link to={s.link} className="block hover:text-brand">{body}</Link> : body}
    </li>
  );
}

function HowAnswered({ reply }: { reply: AskResponse }) {
  const { t } = useTranslation();
  const lang = useLang();
  const [open, setOpen] = useState(false);
  const steps = reply.trace.steps;
  const rows = steps.map((s) => {
    if (s.step === "privacy") return { icon: EyeOff, ai: false, title: t("ask.how_privacy"), detail: t("ask.how_privacy_text", { n: num(s.removed ?? 0, lang) }) };
    if (s.step === "plan") return { icon: MessageCircleQuestion, ai: s.ai, title: t("ask.how_plan"),
      detail: s.route?.cached ? t("how.cached", { model: modelName(s.route.model) })
        : s.ai ? t("ask.how_plan_model", { model: modelName(s.route?.model ?? ""), tool: t(`ask.tool_${s.intent}`, { defaultValue: s.intent }) })
                   : t("ask.how_plan_rules", { tool: t(`ask.tool_${s.intent}`, { defaultValue: s.intent }) }) };
    if (s.step === "tool") return { icon: Cog, ai: false, title: t("ask.how_tool"), detail: t("ask.how_tool_text") };
    if (s.step === "answer") {
      const last = s.routes?.at(-1);
      return { icon: PenLine, ai: s.ai, title: t("ask.how_answer"),
        detail: last?.cached ? t("how.cached", { model: modelName(last.model) })
          : s.ai ? t((s.routes?.length ?? 0) > 1 ? "ask.how_answer_escalated" : "ask.how_answer_model", { model: modelName(last?.model ?? "") })
                     : t("ask.how_answer_template") };
    }
    return { icon: Cog, ai: false, title: s.step, detail: "" };
  });
  return (
    <div className="mt-3 border-t border-line pt-2">
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open} className="flex w-full items-center justify-between text-xs font-semibold text-ink-soft">
        {t("how.title")}
        <ChevronDown className={cn("h-3.5 w-3.5 transition", open && "rotate-180")} />
      </button>
      {open && (
        <ol className="mt-2 space-y-2">
          {rows.map((r, i) => (
            <li key={i} className="flex gap-2.5 text-sm">
              <r.icon className="mt-0.5 h-4 w-4 shrink-0 text-ink-faint" />
              <div>
                <p className="font-semibold">
                  {r.title}
                  <span className={cn("ml-2 rounded-full px-1.5 py-0.5 text-[10px] font-bold uppercase", r.ai ? "bg-brand-tint text-brand-deep" : "bg-paper-deep text-ink-soft")}>
                    {t(r.ai ? "how.ai" : "how.no_ai")}
                  </span>
                </p>
                <p className="text-ink-soft">{r.detail}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

/** Ask HappyGut: questions about her own diary and patterns, a dish, or the research, answered from HappyGut's own data. */
export function Ask() {
  const { t } = useTranslation();
  const lang = useLang();
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const ask = useMutation({
    mutationFn: (q: string) => api.ask(q, lang),
    onSuccess: (reply, q) => setTurns((ts) => ts.map((x) => (x.question === q && !x.reply ? { ...x, reply } : x))),
    onError: (e, q) => setTurns((ts) => ts.map((x) => (x.question === q && !x.reply
      ? { ...x, failed: true, limited: e instanceof ApiError && e.code === "too_many_requests" } : x))),
  });

  const submit = (q: string): void => {
    const text = q.trim();
    if (text.length < 2 || ask.isPending) return;
    setTurns((ts) => [...ts, { question: text }]);
    setQuestion("");
    ask.mutate(text);
  };
  const onSubmit = (e: FormEvent): void => {
    e.preventDefault();
    submit(question);
  };

  return (
    <div>
      <PageTitle title={t("ask.title")} subtitle={t("ask.subtitle")} />
      <p className="mb-4 rounded-xl bg-paper-deep px-3 py-2 text-xs text-ink-soft">{t("ask.privacy")}</p>

      <div className="flex flex-wrap gap-2">
        {SUGGESTED.map((k) => (
          <button key={k} type="button" disabled={ask.isPending} onClick={() => submit(t(`ask.q_${k}`))}
            className="rounded-full border border-line bg-card px-3 py-1.5 text-sm hover:border-brand/40 hover:text-brand disabled:opacity-50">
            {t(`ask.q_${k}`)}
          </button>
        ))}
      </div>

      <div className="mt-5 space-y-4">
        {turns.map((turn, i) => (
          <div key={i} className="space-y-2">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-brand px-4 py-2 text-[15px] text-white">{turn.question}</p>
            {turn.reply?.red_flag ? (
              <Escalation flag={turn.reply.red_flag} />
            ) : turn.reply ? (
              <Card className="max-w-[95%]">
                {turn.reply.verdict && (
                  <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
                    {turn.reply.verdict.dish}
                    <VerdictPill verdict={turn.reply.verdict.code} />
                  </div>
                )}
                <p className="whitespace-pre-line text-[15px] leading-relaxed">{turn.reply.answer}</p>
                {turn.reply.sources.length > 0 && (
                  <>
                    <p className="mt-3 text-xs font-bold uppercase tracking-wide text-ink-faint">{t("ask.based_on")}</p>
                    <ul className="mt-1.5 space-y-1.5">{turn.reply.sources.map((s) => <SourceRow key={s.id} s={s} />)}</ul>
                  </>
                )}
                <HowAnswered reply={turn.reply} />
              </Card>
            ) : turn.failed ? (
              <Card className="max-w-[95%] text-sm text-trigger">{t(turn.limited ? "app.too_many_requests" : "ask.failed")}</Card>
            ) : (
              <p className="flex items-center gap-2 text-sm text-ink-soft"><Loader2 className="h-4 w-4 animate-spin" />{t("ask.thinking")}</p>
            )}
          </div>
        ))}
      </div>

      <form onSubmit={onSubmit} className="sticky bottom-20 mt-6 flex gap-2 rounded-2xl border border-line bg-card p-2 shadow-float lg:bottom-4">
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500} placeholder={t("ask.placeholder")}
          aria-label={t("ask.placeholder")} className={cn(inputClass, "flex-1 border-0 shadow-none")} />
        <Button type="submit" disabled={ask.isPending || question.trim().length < 2} aria-label={t("ask.send")}>
          <Send className="h-4 w-4" />
        </Button>
      </form>
      <p className="mt-2 text-center text-xs text-ink-faint">{t("ask.disclaimer")}</p>
    </div>
  );
}

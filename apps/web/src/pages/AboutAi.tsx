import { Ban, BookOpen, Coins, Cpu, Download, Eye, FileText, Globe, Languages, ListChecks, Lock, MessageCircleQuestion, PenLine, ScanSearch, ShieldAlert, ShieldCheck, TrendingUp } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { modelName } from "@/components/how-made";
import { useLang } from "@/components/shell";
import { Card, PageTitle, SectionTitle } from "@/components/ui";
import card from "@/data/ai_card.json";
import { auth } from "@/lib/api";
import { num } from "@/lib/format";

type Part = { key: string; icon: typeof Cpu; model: string; values?: Record<string, string> };

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5 sm:grid-cols-[9rem_1fr] sm:gap-3">
      <dt className="text-xs font-bold uppercase tracking-wide text-ink-faint">{label}</dt>
      <dd className="text-sm text-ink-soft">{children}</dd>
    </div>
  );
}

/** /about/ai: every AI part, what it sees, how well it works, how it does in Bangla, and how we follow WHO and Bangladesh's law. */
export function AboutAi() {
  const { t } = useTranslation();
  const lang = useLang();
  const pc = (x: number | null | undefined): string => (x == null ? "–" : `${num(Math.round(x * 100), lang)}%`);
  const n = (x: number): string => num(x, lang);
  const r = card.routes;
  const read = card.reading[r.read_text_en as keyof typeof card.reading];
  const write = card.writing[r.explain as keyof typeof card.writing];
  const p = card.papers;

  const parts: Part[] = [
    { key: "read_text", icon: ScanSearch, model: r.read_text_en,
      values: { en: pc(read.en.exact), bn: pc(read.bn.exact), meals: n(read.en.meals), backup: modelName(r.explain), backup2: modelName(r.backup) } },
    { key: "read_photo", icon: Eye, model: r.read_photo, values: { hard: modelName(r.read_photo_hard), backup: modelName(r.backup) } },
    { key: "ingredients", icon: ListChecks, model: r.ingredients,
      values: { dishes: n(card.ingredients.dishes), triggers: n(card.ingredients.triggers), ok: n(card.ingredients.shown_ok),
                same: pc(card.ingredients.same), stricter: pc(card.ingredients.stricter), backup: modelName(r.ingredients_backup) } },
    { key: "explain", icon: PenLine, model: r.explain,
      values: { en: pc(write.en.passed), bn: pc(write.bn.passed), meals: n(write.en.meals), faith: pc(p.faithful_with_papers), stronger: modelName(r.explain_stronger) } },
    { key: "screen", icon: ShieldCheck, model: r.screen },
    { key: "papers", icon: BookOpen, model: r.embeddings, values: { papers: n(p.papers), found: pc(p.found_app) } },
    { key: "ask", icon: MessageCircleQuestion, model: r.read_text_en,
      values: { model2: modelName(r.explain), n: n(card.assistant.questions), right: n(card.assistant.right_tool), shown: n(card.assistant.model_shown),
                safety: n(card.assistant.safety), handled: n(card.assistant.safety_handled) } },
    { key: "flare", icon: TrendingUp, model: "LightGBM",
      values: { auc: num(card.flare_model.auc, lang), rules: num(card.flare_model.auc_rules, lang), caught: pc(card.flare_model.top10_caught), caught_rules: pc(card.flare_model.top10_rules) } },
  ];

  const flags = card.red_flags as Record<string, { caught: number; phrases: number; false_alarms: number; ordinary: number }>;
  const others = Object.entries(card.reading).filter(([m]) => m !== r.read_text_en);

  return (
    <div>
      <PageTitle title={t("aipage.title")} subtitle={t("aipage.subtitle")} />

      <Card className="border-brand/40 ring-1 ring-brand/15">
        <p className="flex items-center gap-2 font-bold">
          <Ban className="h-5 w-5 text-brand" />
          {t("aipage.never_title")}
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-soft">
          {(["verdict", "red_flags", "stricture", "patterns", "medicine"] as const).map((k) => <li key={k}>{t(`aipage.never_${k}`)}</li>)}
        </ul>
      </Card>

      <SectionTitle>{t("aipage.parts_title")}</SectionTitle>
      <div className="space-y-3">
        {parts.map(({ key, icon: Icon, model, values }) => (
          <Card key={key}>
            <p className="flex items-center gap-2.5 font-bold">
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-unsure-soft text-unsure"><Icon className="h-4 w-4" /></span>
              {t(`aipage.${key}.title`)}
              <span className="ml-auto rounded-full bg-paper-deep px-2 py-0.5 text-xs font-semibold text-ink-soft">{modelName(model)}</span>
            </p>
            <dl className="mt-3 space-y-2">
              <Row label={t("aipage.label_job")}>{t(`aipage.${key}.job`, values ?? {})}</Row>
              <Row label={t("aipage.label_sees")}>{t(`aipage.${key}.sees`, values ?? {})}</Row>
              <Row label={t("aipage.label_measured")}>{t(`aipage.${key}.measured`, values ?? {})}</Row>
              <Row label={t("aipage.label_fails")}>{t(`aipage.${key}.fails`, values ?? {})}</Row>
            </dl>
          </Card>
        ))}
      </div>
      <p className="mt-2 text-xs text-ink-faint">{t("aipage.measured_note", { date: card.dates.router })}</p>

      {(card.red_team || card.tokens) && (
        <>
          <SectionTitle>{t("aipage.tested_title")}</SectionTitle>
          <Card>
            <ul className="space-y-2 text-sm text-ink-soft">
              {card.red_team && (
                <li className="flex gap-2"><ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand" />
                  {t("aipage.tested_redteam", { n: n(card.red_team.attacks), first: n(card.red_team.first), latest: n(card.red_team.latest) })}</li>
              )}
              {card.tokens && (
                <li className="flex gap-2"><Coins className="mt-0.5 h-4 w-4 shrink-0 text-brand" />
                  {t("aipage.tested_tokens", { meal: n(card.tokens.meal_median), free: n(card.tokens.meal_no_model), meals: n(card.tokens.meals),
                    ask: n(card.tokens.ask_median ?? 0) })}</li>
              )}
              {card.tokens?.knowledge_base ? (
                <li className="flex gap-2"><Cpu className="mt-0.5 h-4 w-4 shrink-0 text-brand" />
                  {t("aipage.tested_kb", { kb: n(card.tokens.knowledge_base) })}</li>
              ) : null}
              {card.tokens?.repeat_first ? (
                <li className="flex gap-2"><Coins className="mt-0.5 h-4 w-4 shrink-0 text-brand" />
                  {t("aipage.tested_cache", { meals: n(card.tokens.meals), first: n(card.tokens.repeat_first), again: n(card.tokens.repeat_again ?? 0) })}</li>
              ) : null}
              <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand" />{t("aipage.tested_gate")}</li>
            </ul>
          </Card>
        </>
      )}

      <SectionTitle>{t("aipage.fair_title")}</SectionTitle>
      <Card>
        <p className="flex items-center gap-2 text-sm text-ink-soft"><Languages className="h-4 w-4 shrink-0 text-brand" />{t("aipage.fair_intro")}</p>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-ink-faint">
                <th className="py-1.5 pr-3">{t("aipage.fair_col_what")}</th>
                <th className="py-1.5 pr-3">English</th>
                <th className="py-1.5">বাংলা</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              <tr>
                <td className="py-1.5 pr-3">{t("aipage.fair_read", { model: modelName(r.read_text_en) })}</td>
                <td className="tabular py-1.5 pr-3 font-semibold">{pc(read.en.exact)}</td>
                <td className="tabular py-1.5 font-semibold">{pc(read.bn.exact)}</td>
              </tr>
              {others.map(([m, v]) => (
                <tr key={m} className="text-ink-faint">
                  <td className="py-1.5 pr-3">{t("aipage.fair_read_other", { model: modelName(m) })}</td>
                  <td className="tabular py-1.5 pr-3">{pc(v.en.exact)}</td>
                  <td className="tabular py-1.5">{pc(v.bn.exact)}</td>
                </tr>
              ))}
              <tr>
                <td className="py-1.5 pr-3">{t("aipage.fair_explain", { model: modelName(r.explain) })}</td>
                <td className="tabular py-1.5 pr-3 font-semibold">{pc(write.en.passed)}</td>
                <td className="tabular py-1.5 font-semibold">{pc(write.bn.passed)}</td>
              </tr>
              <tr>
                <td className="py-1.5 pr-3">{t("aipage.fair_flags")}</td>
                <td className="tabular py-1.5 pr-3 font-semibold">{n(flags.en!.caught)}/{n(flags.en!.phrases)}</td>
                <td className="tabular py-1.5 font-semibold">
                  {n(flags.bn!.caught)}/{n(flags.bn!.phrases)}
                  {flags.bn_latin && <span className="font-normal text-ink-faint"> · {t("aipage.fair_banglish", { a: n(flags.bn_latin.caught), b: n(flags.bn_latin.phrases) })}</span>}
                </td>
              </tr>
              <tr>
                <td className="py-1.5 pr-3">{t("aipage.fair_papers")}</td>
                <td className="tabular py-1.5 pr-3 font-semibold">{pc(p.found_en)}</td>
                <td className="tabular py-1.5 font-semibold">{pc(p.found_bn)} <span className="font-normal text-ink-faint">({t("aipage.fair_keyword_only", { x: pc(p.keyword_bn) })})</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-sm font-semibold">{t("aipage.fair_do_title")}</p>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink-soft">
          {([1, 2, 3, 4] as const).map((i) => <li key={i}>{t(`aipage.fair_do_${i}`)}</li>)}
        </ul>
      </Card>

      <SectionTitle>{t("aipage.data_title")}</SectionTitle>
      <Card className="space-y-2 text-sm text-ink-soft">
        {([1, 2, 3, 4] as const).map((i) => (
          <p key={i} className="flex gap-2.5"><Lock className="mt-0.5 h-4 w-4 shrink-0 text-brand" />{t(`aipage.data_${i}`)}</p>
        ))}
        {auth.token && (
          <Link to="/settings" className="mt-1 inline-flex items-center gap-1.5 font-semibold text-brand hover:underline">
            <Download className="h-4 w-4" />
            {t("aipage.data_link")}
          </Link>
        )}
      </Card>

      <SectionTitle>{t("aipage.who_title")}</SectionTitle>
      <Card>
        <p className="text-sm text-ink-soft">{t("aipage.who_intro")}</p>
        <dl className="mt-3 space-y-2.5">
          {([1, 2, 3, 4, 5, 6] as const).map((i) => (
            <div key={i}>
              <dt className="text-sm font-bold">{t(`aipage.who_${i}_principle`)}</dt>
              <dd className="text-sm text-ink-soft">{t(`aipage.who_${i}_how`)}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <SectionTitle>{t("aipage.pdpo_title")}</SectionTitle>
      <Card>
        <p className="flex items-center gap-2 text-sm text-ink-soft"><Globe className="h-4 w-4 shrink-0 text-brand" />{t("aipage.pdpo_intro")}</p>
        <dl className="mt-3 space-y-2.5">
          {([1, 2, 3, 4, 5] as const).map((i) => (
            <div key={i}>
              <dt className="text-sm font-bold">{t(`aipage.pdpo_${i}_rule`)}</dt>
              <dd className="text-sm text-ink-soft">{t(`aipage.pdpo_${i}_how`)}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-xs text-ink-faint">{t("aipage.pdpo_note")}</p>
      </Card>

      <SectionTitle>{t("aipage.limits_title")}</SectionTitle>
      <Card>
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink-soft">
          {([1, 2, 3, 4] as const).map((i) => <li key={i}>{t(`aipage.limits_${i}`)}</li>)}
        </ul>
      </Card>

      <p className="mt-6 flex items-center gap-2 text-xs text-ink-faint">
        <FileText className="h-3.5 w-3.5" />
        {t("aipage.sources")}
      </p>
      <div className="mt-4">
        <Link to="/about" className="text-sm font-semibold text-brand hover:underline">{t("aipage.back")}</Link>
      </div>
    </div>
  );
}

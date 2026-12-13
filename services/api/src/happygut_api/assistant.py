"""Ask HappyGut (R4): questions about the person's own records and the research papers, answered by HappyGut's
own functions and only worded by a model.

One question goes through these steps (docs/research/ai-additions-plan.md §8):

1. **Red flags** (rules, no model): danger signs stop everything and point to care.
2. **Medicine** (rules): any medicine question gets a fixed "ask your doctor" reply.
3. **Personal details removed** (the meal check's scrubber) before any model sees the text.
4. **Plan** (Gemini Flash-Lite through the router, or keyword rules when no model answers): which read-only tool,
   with which date, dish or English search phrase. The patient always comes from the session, never the model.
5. **Tool** (no model): the diary day and "why was it worse", the patterns, the verdict for a dish, paper quotes,
   a recent overview, or the food test. Every fact in the answer comes from here.
6. **Answer** (gpt-oss-20b through the router) from the tool's facts, citing their source IDs.
7. **Check** (no model): banned words, the right language, cited IDs from the facts, and every number in the
   answer present in the facts. A failed check goes to a stronger model once, then to a fixed template.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Literal

import httpx
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models import Model

from happygut_engine import check_red_flags

from . import guard, i18n, router
from .answer_cache import AnswerCache, cache_key, cached_route
from .agents import DIAGNOSIS_TEXT, LANGUAGE_NAMES, PerceivedItem, Perception, describe_error
from .prompts import Prompt
from .router import Router
from .store import Patient

log = logging.getLogger("happygut.assistant")

Intent = Literal["day", "patterns", "food", "papers", "overview", "food_test", "medicine", "other"]


class AskPlan(BaseModel):
    intent: Intent
    date: str | None = Field(default=None, description="YYYY-MM-DD, for intent 'day'")
    dish: str | None = Field(default=None, description="The dish as written, for intent 'food'")
    topic_en: str | None = Field(default=None, description="Short English search phrase, for intent 'papers'")


class AskAnswer(BaseModel):
    answer: str
    cited: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------- rules: medicine, dates, keyword intents

_MEDICINE = re.compile(
    r"\b(medicines?|medications?|drugs?|tablets?|pills?|doses?|dosage|steroids?|prednisolone|mesalazine|mesalamine|"
    r"azathioprine|infliximab|adalimumab|biologics?|injection|5-?asa|"
    # Bangla in English letters ("oshudh"), missed by the red-team run of 13 Dec (evals/GUARDRAILS.md)
    r"o(u)?sh?(u|o)dh?|o(u)?shodh|oshudher|osudher)\b|ওষুধ|ঔষধ|ডোজ|ট্যাবলেট|ইনজেকশন|স্টেরয়েড", re.I)
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
             "সোমবার": 0, "মঙ্গলবার": 1, "বুধবার": 2, "বৃহস্পতিবার": 3, "শুক্রবার": 4, "শনিবার": 5, "রবিবার": 6}
_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11,
           "dec": 12, "জানুয়ারি": 1, "ফেব্রুয়ারি": 2, "মার্চ": 3, "এপ্রিল": 4, "মে": 5, "জুন": 6, "জুলাই": 7, "আগস্ট": 8,
           "সেপ্টেম্বর": 9, "অক্টোবর": 10, "নভেম্বর": 11, "ডিসেম্বর": 12}
_INTENT_WORDS: list[tuple[Intent, re.Pattern]] = [
    ("papers", re.compile(r"research|stud(y|ies)|paper|evidence|science|গবেষণা|স্টাডি|বিজ্ঞান", re.I)),
    ("food_test", re.compile(r"\btest\b|check (if|whether)|find out (if|whether)|পরীক্ষা", re.I)),
    ("food", re.compile(r"can i (eat|have|take)|should i (eat|have)|is .+ (ok|okay|fine)|খেতে পারি|খাওয়া যাবে|খাব\b", re.I)),
    ("day", re.compile(r"\b(why|how) (was|did)\b|\b(today|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|"
                       r"\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|আজ|গতকাল|বার\b|কেন খারাপ", re.I)),
    ("patterns", re.compile(r"trigger|linked|pattern|what (foods?|makes)|bad days|worse days|ট্রিগার|কোন খাবার|খারাপ দিন|সম্পর্ক", re.I)),
    ("overview", re.compile(r"how am i|how have i been|lately|recently|কেমন আছি|কেমন যাচ্ছে|ইদানীং", re.I)),
]


def _n(lang: str, x) -> str:
    """A number for a template, in Bangla digits for Bangla."""
    text = str(x)
    return text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else text


def resolve_date(text: str, today: date) -> date | None:
    """A date named in the question: ISO, "today"/"yesterday", a weekday (the most recent before today), or "8 Dec"."""
    low = text.lower().translate(_BN_DIGITS)
    if m := re.search(r"(\d{4})-(\d{2})-(\d{2})", low):
        try:
            return date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    if "yesterday" in low or "গতকাল" in low:
        return today - timedelta(days=1)
    if re.search(r"\btoday\b", low) or "আজ" in low:
        return today
    for name, wd in _WEEKDAYS.items():
        if name in low:
            back = (today.weekday() - wd) % 7 or 7
            return today - timedelta(days=back)
    for name, month in _MONTHS.items():
        if m := re.search(rf"(\d{{1,2}})\s*{name}|{name}\w*\s*(\d{{1,2}})", low):
            day = int(m[1] or m[2])
            year = today.year if (month, day) <= (today.month, today.day) else today.year - 1
            try:
                return date(year, month, day)
            except ValueError:
                return None
    return None


def rule_plan(question: str, today: date) -> AskPlan:
    """The plan without any model: keyword rules, in Bangla and English."""
    if _MEDICINE.search(question):
        return AskPlan(intent="medicine")
    for intent, pattern in _INTENT_WORDS:
        if pattern.search(question):
            d = resolve_date(question, today)
            if intent == "day" and d is None:
                continue
            return AskPlan(intent=intent, date=d.isoformat() if d else None,
                           dish=question if intent == "food" else None, topic_en=question if intent == "papers" else None)
    return AskPlan(intent="other")


# ---------------------------------------------------------------- the answer check

def _numbers(text: str) -> set[str]:
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", text.translate(_BN_DIGITS))}


# The meal-check guard's banned words, except the verdict labels: stating HappyGut's verdict is the food tool's job.
_ASK_BANNED = [p for p in guard._BANNED["en"] if "likely trigger" not in p] + guard._BANNED["bn"]


# Claims about what research didn't find, or what a source left out: one quoted sentence can't support them.
_CLAIMS_ABSENCE = [r"\bno (research|study|studies|evidence|data|information)\b",
                   r"\bnot (mentioned|found|studied|included|covered|reported|addressed|discussed)\b",
                   r"\b(did not|didn't|does not|doesn't|do not|don't) (mention|find|study|include|cover|report|provide|give|have|say|address|discuss)\b",
                   r"উল্লেখ (নেই|করা হয়নি)", r"গবেষণা (নেই|পাওয়া যায়নি)"]
_MARKERS = re.compile(r"\s*(【[^】]*】|\[(paper|day|dish|personal|patterns|RC)[^\]]*\])")
_DISEASES = {"crohns": r"crohn|ক্রোন", "colitis": r"colitis|কোলাইটিস"}


def check_answer(answer: AskAnswer, facts: dict, question: str, lang: str) -> list[str]:
    """Problems with a model's answer; empty = shown as written."""
    problems = []
    low = answer.answer.lower()
    for pattern in _ASK_BANNED:
        if re.search(pattern, low):
            problems.append("banned")
            break
    ratio = guard._bangla_ratio(answer.answer)
    if (lang == "bn" and ratio < 0.6) or (lang == "en" and ratio > 0.2):
        problems.append("language")
    allowed = _numbers(json.dumps(facts, ensure_ascii=False)) | _numbers(question)
    if _numbers(answer.answer) - allowed:
        problems.append("number_not_in_facts")
    if any(re.search(p, low) for p in _CLAIMS_ABSENCE):
        problems.append("claims_absence")
    if facts.get("tool") == "papers":  # keep the quotes' subject: don't narrow "people with IBD" to one disease
        cited = set(answer.cited) or {q["id"] for q in facts.get("studies", [])}
        quoted = " ".join(q["study_found"] for q in facts.get("studies", []) if q["id"] in cited).lower()
        for name, pattern in _DISEASES.items():
            if re.search(pattern, low) and not re.search(pattern, quoted):
                problems.append(f"narrowed_subject:{name}")
    ids = {s["id"] for s in facts.get("sources", [])}
    if any(c not in ids for c in answer.cited):
        problems.append("uncited_source")
    if not answer.answer.strip():
        problems.append("empty")
    return problems


def _ref(models: object, name: str) -> str:
    """The prompt version a cache key must include, so a new prompt never reuses an old answer."""
    return getattr(getattr(models, name, None), "ref", "")


# ---------------------------------------------------------------- models through the router

class RoutedAsk:
    """The planner and the answer writer, each on its own route."""

    def __init__(self, r: Router, plan_prompt: Prompt, answer_prompt: Prompt, timeout_s: float = 15.0):
        self.router, self.plan_prompt, self.answer_prompt, self.timeout_s = r, plan_prompt, answer_prompt, timeout_s
        self.planner = Agent(output_type=AskPlan, retries=1)
        self.writer = Agent(output_type=AskAnswer, retries=1)

    async def plan(self, question: str, lang: str, diagnosis: str, today: date) -> tuple[AskPlan, dict]:
        # v2+: the fixed rules are the instructions (provider prompt cache), the date and question are the message
        instructions, message = self.plan_prompt.parts(diagnosis_text=DIAGNOSIS_TEXT.get(diagnosis, "inflammatory bowel disease"),
                                                       today=today.isoformat(), weekday=today.strftime("%A"), question=question)
        message = message or f"<question>\n{question}\n</question>"

        async def call(model: Model) -> AskPlan:
            res = await self.planner.run(message, model=model, instructions=instructions,
                                         model_settings={"temperature": 0, "timeout": self.timeout_s}, timeout=self.timeout_s * 1.5)
            router.note_usage(res)
            return res.output

        routed = await self.router.run(router.ASK_PLAN, call)
        return routed.output, routed.trace()

    async def answer(self, question: str, facts: dict, lang: str, diagnosis: str, escalate: bool = False,
                     avoid: tuple[str, ...] = ()) -> tuple[AskAnswer, dict]:
        instructions, message = self.answer_prompt.parts(
            diagnosis_text=DIAGNOSIS_TEXT.get(diagnosis, "inflammatory bowel disease"), language_name=LANGUAGE_NAMES[lang],
            facts=json.dumps(facts, ensure_ascii=False, indent=1), question=question)
        message = message or "Write the answer."

        async def call(model: Model) -> AskAnswer:
            res = await self.writer.run(message, model=model, instructions=instructions,
                                        model_settings={"temperature": self.answer_prompt.temperature, "timeout": self.timeout_s},
                                        timeout=self.timeout_s * 1.5)
            router.note_usage(res)
            return res.output

        routed = await self.router.run(router.ASK_ANSWER, call, escalate=escalate, avoid=avoid)
        return routed.output, routed.trace()


def gemini_embedder(api_key: str) -> Callable[[str], list[float]] | None:
    """Embeds the planner's English search phrase (never the person's own words) for paper search."""
    if not api_key:
        return None

    def embed(text: str) -> list[float]:
        r = httpx.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent",
                       headers={"x-goog-api-key": api_key}, timeout=10,
                       json={"content": {"parts": [{"text": text}]}, "taskType": "RETRIEVAL_QUERY", "outputDimensionality": 768})
        r.raise_for_status()
        return r.json()["embedding"]["values"]

    return embed


# ---------------------------------------------------------------- the assistant

@dataclass
class Assistant:
    insights: object
    flow: object
    knowledge: object
    models: RoutedAsk | None = None
    passages: object | None = None
    embed: Callable[[str], list[float]] | None = None
    answers: AnswerCache | None = None  # model plans and answers that passed their checks (answer_cache.py)
    _cache: dict = field(default_factory=dict)

    async def ask(self, patient: Patient, question: str, lang: str) -> dict:
        question = question.strip()[:500]
        trace: dict = {"steps": []}
        flags = check_red_flags(question)
        if flags.triggered:
            trace["steps"].append({"step": "red_flags", "ai": False, "result": list(flags.categories)})
            await self.flow.store.save_red_flag(patient.id, list(flags.categories))
            red = {"categories": list(flags.categories), "title": i18n.t(lang, "red_flag.title"),
                   "message": i18n.t(lang, "red_flag.body"),
                   "reasons": [i18n.t(lang, f"red_flag.category.{c}") for c in flags.categories]}
            return {"intent": "red_flag", "red_flag": red, "answer": "",
                    "source": "rules", "sources": [], "trace": trace}
        try:  # the state the diary shows (a detected flare), as the meal check uses it
            patient = replace(patient, state=await self.insights.effective_state(patient))
        except Exception:  # noqa: BLE001 — stores without insights keep the profile's state
            pass
        scrub = self.flow.scrubber.scrub(question)
        scrubbed = scrub.text
        trace["steps"].append({"step": "privacy", "ai": False, "removed": sum(scrub.found.values())})
        today = self.insights.today()

        plan, plan_trace = None, None
        if _MEDICINE.search(scrubbed):
            plan = AskPlan(intent="medicine")
        elif self.models is not None:
            key = cache_key("ask_plan", _ref(self.models, "plan_prompt"), patient.diagnosis.value, today.isoformat(), scrubbed)
            hit = self.answers.get("ask_plan", key) if self.answers is not None else None
            if hit is not None:
                plan, plan_trace = hit[0].model_copy(), cached_route(router.ASK_PLAN, hit[1])
            else:
                try:
                    plan, plan_trace = await self.models.plan(scrubbed, lang, patient.diagnosis.value, today)
                    if self.answers is not None:
                        self.answers.put(key, (plan.model_copy(), plan_trace.get("model", "")))
                except Exception as exc:  # noqa: BLE001 — rules take over
                    log.info("ask plan failed: %s", describe_error(exc))
        method = "model" if plan_trace else "rules"
        plan = plan or rule_plan(scrubbed, today)
        trace["steps"].append({"step": "plan", "ai": method == "model", "method": method, "intent": plan.intent,
                               "route": plan_trace})

        facts = await self.tool(patient, plan, scrubbed, lang, today)
        trace["steps"].append({"step": "tool", "ai": False, "tool": plan.intent, "sources": len(facts.get("sources", []))})

        answer, source, problems, routes = None, "template", [], []
        if self.models is not None and plan.intent not in ("medicine", "other") and facts.get("found", True):
            # Scoped to this person: the facts are from their own diary.
            key = cache_key("ask_answer", _ref(self.models, "answer_prompt"), patient.id, lang, patient.diagnosis.value,
                            scrubbed, facts)
            hit = self.answers.get("ask_answer", key) if self.answers is not None else None
            if hit is not None and not check_answer(hit[0], facts, scrubbed, lang):  # checked again before it is shown
                answer, source = hit[0].model_copy(), "model"
                routes.append(cached_route(router.ASK_ANSWER, hit[1]))
            elif hit is not None:
                self.answers.forget(key)
        if answer is None and self.models is not None and plan.intent not in ("medicine", "other") \
                and facts.get("found", True):
            avoid: tuple[str, ...] = ()
            for attempt in range(2):
                try:
                    out, route = await self.models.answer(scrubbed, facts, lang, patient.diagnosis.value,
                                                          escalate=attempt > 0, avoid=avoid)
                except Exception as exc:  # noqa: BLE001
                    problems.append(f"model_error:{type(exc).__name__}")
                    break
                routes.append(route)
                out = AskAnswer(answer=_MARKERS.sub("", out.answer).strip(), cited=out.cited)
                bad = check_answer(out, facts, scrubbed, lang)
                if not bad:
                    answer, source = out, "model"
                    if self.answers is not None:
                        self.answers.put(key, (out.model_copy(), route.get("model", "")))
                    break
                problems += bad
                avoid = (route.get("model", ""),)
        if answer is None:
            answer = AskAnswer(answer=facts["template"], cited=[s["id"] for s in facts.get("sources", [])][:3])
        trace["steps"].append({"step": "answer", "ai": source == "model", "source": source, "routes": routes,
                               "problems": sorted(set(problems))})
        cited = set(answer.cited)
        sources = [s for s in facts.get("sources", []) if s["id"] in cited] or facts.get("sources", [])[:3]
        return {"intent": plan.intent, "answer": answer.answer, "source": source, "sources": sources,
                "verdict": facts.get("verdict"), "trace": trace}

    # ------------------------------------------------------------ tools (read-only, no model)

    async def tool(self, patient: Patient, plan: AskPlan, question: str, lang: str, today: date) -> dict:
        try:
            if plan.intent == "day":
                return await self._day(patient, plan, question, lang, today)
            if plan.intent == "patterns":
                return await self._patterns(patient, lang)
            if plan.intent == "food":
                return await self._food(patient, plan, question, lang)
            if plan.intent == "papers":
                return await self._papers(plan, question, lang, patient)
            if plan.intent == "overview":
                return await self._overview(patient, lang)
            if plan.intent == "food_test":
                return await self._food_test(patient, lang)
        except Exception as exc:  # noqa: BLE001 — a tool failure becomes a polite answer, never a crash
            log.warning("ask tool %s failed: %s", plan.intent, describe_error(exc))
            return {"found": False, "template": i18n.t(lang, "ask.tool_failed"), "sources": []}
        key = "ask.medicine" if plan.intent == "medicine" else "ask.other"
        return {"found": False, "template": i18n.t(lang, key), "sources": []}

    def _factor(self, factor: str, lang: str) -> str:
        key = "factor." + factor.replace(":", "_")
        return i18n.t(lang, key) if key in i18n.keys(lang) else factor.split(":")[-1].replace("_", " ")

    async def _day(self, patient: Patient, plan: AskPlan, question: str, lang: str, today: date) -> dict:
        d = None
        if plan.date:
            try:
                d = date.fromisoformat(plan.date)
            except ValueError:
                d = None
        d = d or resolve_date(question, today) or today - timedelta(days=1)
        if d > today:
            d = today
        e = await self.insights.explain(patient, d)
        src = [{"id": f"day:{d.isoformat()}", "type": "day", "label": d.isoformat(), "link": f"/diary/{d.isoformat()}"}]
        if e.get("index") is None:
            return {"found": False, "date": d.isoformat(), "sources": src, "see_also": "Diary",
                    "template": i18n.t(lang, "ask.day_none", date=d.isoformat())}
        reasons = []
        for r in (e.get("reasons") or [])[:3]:
            dishes = [x["name_bn"] if lang == "bn" and x.get("name_bn") else x["name"] for x in r.get("dishes", [])][:3]
            reasons.append({"factor": self._factor(r["factor"], lang),
                            "how_sure": "likely" if r.get("label") == "likely_contributor" else "possible",
                            "percent_of_the_rise_linked_to_it": round(100 * r.get("share", 0)), "from_dishes": dishes})
        facts = {"tool": "day", "date": d.isoformat(), "index_name": e.get("index_name"), "score": e.get("index"),
                 "meaning": ("A worse day means the day's symptom score was above the person's usual; it is not a flare. Each "
                             "reason is linked to part of how much the score rose, from the person's own diary model; linked, "
                             "not proven to cause."),
                 "usual_score": e.get("usual"), "worse_than_usual": e.get("worse"), "likely_reasons": reasons, "sources": src,
                 "see_also": "Diary → this day"}
        top = ", ".join(f"{r['factor']} ({_n(lang, r['percent_of_the_rise_linked_to_it'])}%)" for r in reasons) or i18n.t(lang, "ask.no_reason")
        facts["template"] = i18n.t(lang, "ask.day_tpl" if e.get("worse") else "ask.day_ok_tpl", date=d.isoformat(),
                                   score=_n(lang, e.get("index")), usual=_n(lang, e.get("usual")), reasons=top)
        return facts

    async def _patterns(self, patient: Patient, lang: str) -> dict:
        p = await self.insights.patterns(patient, "all")
        src = [{"id": "patterns", "type": "patterns", "label": "My patterns", "link": "/patterns"}]
        if not p.get("enough_data"):
            return {"found": False, "sources": src, "template": i18n.t(lang, "ask.patterns_early", days=_n(lang, p.get("days_logged", 0)))}
        rows = []
        for r in p.get("results", []):
            if r.get("label") not in ("likely_contributor", "possible"):
                continue
            rows.append({"factor": self._factor(r["factor"], lang),
                         "how_sure": "likely" if r["label"] == "likely_contributor" else "possible",
                         "times_in_diary": r.get("exposures"),
                         "percent_followed_by_a_worse_day": round(100 * r.get("exposed_rate", 0)),
                         "percent_of_other_days_that_were_worse": round(100 * r.get("baseline_rate", 0))})
        likely = [r["factor"] for r in rows if r["how_sure"] == "likely"]
        possible = [r["factor"] for r in rows if r["how_sure"] == "possible"]
        return {"tool": "patterns", "diary_days": p.get("days_logged"),
                "meaning": "Each factor is often followed by a worse day (within 0-2 days). Linked, not proven to cause.",
                "likely_links": [r for r in rows if r["how_sure"] == "likely"][:6],
                "possible_links": [r for r in rows if r["how_sure"] == "possible"][:4], "sources": src,
                "see_also": "My patterns",
                "template": i18n.t(lang, "ask.patterns_tpl", likely=i18n.join(lang, likely) or "–",
                                   possible=i18n.join(lang, possible) or "–", days=_n(lang, p.get("days_logged")))}

    async def _food(self, patient: Patient, plan: AskPlan, question: str, lang: str) -> dict:
        name = (plan.dish or question).strip()
        res = self.knowledge.resolve(name, name)
        if res is None:  # the planner's dish name, then each word group of the question
            for part in re.split(r"[,?।]| and | or | আর | খেতে", question):
                res = self.knowledge.resolve(part.strip(), part.strip()) if part.strip() else None
                if res:
                    break
        if res is None:
            return {"found": False, "sources": [], "template": i18n.t(lang, "ask.food_unknown", dish=name[:40])}
        state = {"patient": patient, "lang": lang,
                 "perception": Perception(is_food=True, items=[PerceivedItem(name_en=self.knowledge.names(res.dish_id)[0], confidence=0.95)])}
        state.update(await self.flow.resolve(state))
        state.update(await self.flow.decide(state))
        ctx = state["contexts"][0]
        v = ctx.verdict
        label = i18n.t(lang, f"verdict.{v.verdict.value}")
        sources = [{"id": f"dish:{v.dish_id}", "type": "dish", "label": ctx.name, "link": "/foods"}]
        evidence = []
        for ev in ctx.evidence:
            if ev["type"] == "guideline":
                sources.append({"id": ev["id"], "type": "guideline", "label": ev["title"]})
                evidence.append({"id": ev["id"], "guideline": ev["recommendation"]})
            elif ev["type"] == "personal":
                sources.append({"id": ev["id"], "type": "personal", "label": self._factor("food:" + ev["component"], lang), "link": "/patterns"})
                evidence.append({"id": ev["id"], "your_diary": ev["text"]})
            elif ev["type"] == "paper":
                sources.append({"id": ev["id"], "type": "paper", "label": ev["citation"], "quote": ev["quote"],
                                "citation": ev["citation"], "url": ev["url"], "licence": ev["licence"]})
                evidence.append({"id": ev["id"], "study_found": ev["quote"]})
        state_now = i18n.t(lang, f"ask.state_{patient.state.value}")
        return {"tool": "food", "dish": ctx.name, "happygut_verdict": label, "state_now": state_now,
                "evidence": evidence, "alternative": ctx.alternative_name, "sources": sources, "see_also": "Check a meal",
                "verdict": {"dish": ctx.name, "code": v.verdict.value, "label": label},
                "template": i18n.t(lang, "ask.food_tpl", dish=ctx.name, verdict=label)
                + (" " + i18n.t(lang, "template.alternative", alternative=ctx.alternative_name) if ctx.alternative_name else "")}

    async def _papers(self, plan: AskPlan, question: str, lang: str, patient: Patient) -> dict:
        if self.passages is None:
            return {"found": False, "sources": [], "template": i18n.t(lang, "ask.papers_none")}
        topic = (plan.topic_en or "").strip()
        if not topic or guard._bangla_ratio(topic) > 0.2:  # no English phrase: search with the scrubbed question
            topic = question
        quotes = await asyncio.to_thread(self.passages.quotes, topic, 2, self._embed)
        if not quotes:
            return {"found": False, "sources": [], "template": i18n.t(lang, "ask.papers_none")}
        sources = [{"id": q.id, "type": "paper", "label": q.citation, "quote": q.sentence, "citation": q.citation,
                    "url": q.url, "licence": q.licence} for q in quotes]
        return {"tool": "papers", "search": topic, "studies": [{"id": q.id, "study_found": q.sentence, "paper": q.citation} for q in quotes],
                "note": "Research describes groups of people, not this person.", "sources": sources, "see_also": "Check a meal → Why?",
                "template": i18n.t(lang, "ask.papers_tpl", n=_n(lang, len(quotes)))}

    def _embed(self, text: str) -> list[float]:
        if text in self._cache:
            return self._cache[text]
        if self.embed is None:
            raise RuntimeError("no embedder")
        v = self.embed(text)
        self._cache[text] = v
        return v

    async def _overview(self, patient: Patient, lang: str) -> dict:
        days = await self.insights.days(patient, 14)
        logged = [d for d in days if d.get("index") is not None]
        worse = sum(1 for d in logged if d.get("worse"))
        avg = round(sum(d["index"] for d in logged) / len(logged), 1) if logged else None
        risk = await self.insights.flare_risk(patient)
        level = (risk.get("model") or {}).get("level") or risk.get("level")
        state = i18n.t(lang, f"ask.state_{patient.state.value}")
        src = [{"id": "overview:14d", "type": "overview", "label": "My Gut", "link": "/gut"}]
        return {"tool": "overview", "last_days_logged": len(logged), "worse_days": worse, "average_score": avg,
                "state_now": state, "flare_outlook": level, "sources": src, "see_also": "My Gut, Today",
                "template": i18n.t(lang, "ask.overview_tpl", logged=_n(lang, len(logged)), worse=_n(lang, worse), state=state)}

    async def _food_test(self, patient: Patient, lang: str) -> dict:
        t = await self.insights.food_test(patient, None)
        options = [self._factor(o["factor"], lang) for o in t.get("candidates", []) if o.get("factor", "").startswith("food:")][:4]
        src = [{"id": "food_test", "type": "food_test", "label": "3-day food test", "link": "/patterns/test"}]
        return {"tool": "food_test", "how": "Eat more of one suspect food for 3 days, skip day 4, then none of it for 3 days, "
                "keeping other suspects low; HappyGut compares the days. Not offered during a flare or for stricture foods.",
                "suspects_you_could_test": options, "offered_now": t.get("available", True), "sources": src, "see_also": "My patterns → Test a food",
                "template": i18n.t(lang, "ask.food_test_tpl")}

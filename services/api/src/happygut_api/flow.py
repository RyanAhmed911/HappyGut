"""The meal-check flow as a LangGraph graph (docs/02-architecture.md §2).

sentinel ─┬─ red flag ──► escalate ──► END
          └─ scrub ──► perceive ─┬─ not food ──► END
                                 └─ resolve ──► ingredients ──► decide ──► explain ──► store ──► END

``ingredients`` only does something for a dish we have no recipe for: it proposes what is usually in it, and the
dish stays "Not sure" until the person confirms the list (``confirm``, estimates.py).

Each node returns a state update; ``MealCheckFlow.stream`` turns those updates into the
staged events the client renders: dishes → verdict → explanation → done.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, replace
import re
import time
from typing import Any, AsyncIterator, Awaitable, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from happygut_engine import DEFAULT_CONFIG, DishEvidence, MealVerdict, Verdict, assess_meal, check_red_flags

from . import estimates, guard, i18n, tracing
from .answer_cache import AnswerCache, cached_route
from .answer_cache import cache_key as answer_key
from .agents import Explainer, Explanation, PerceivedItem, Perceiver, Perception, describe_error
from .evidence import DishContext, build_evidence, packet, paper_evidence
from .explain_cache import ExplanationCache, cache_key
from .images import CleanImage
from .knowledge import Knowledge
from .pii import Scrubber
from .router import RouteFailed
from .screen import Screener
from .store import MealCheckRecord, Patient, Store

log = logging.getLogger("happygut.flow")


class State(TypedDict, total=False):
    patient: Patient
    lang: str
    text: str | None
    image: CleanImage | None
    red_flags: list[str]
    scrubbed: str | None
    pii_found: dict[str, int]
    perception: Perception | None
    perception_model: str
    perception_prompt: str
    perception_error: str | None
    perception_route: dict | None  # the router's trace (models tried and why)
    screen: dict | None  # prompt-injection screen of typed text (logged, never blocking)
    pending: list  # list[_Pending], after resolve
    ingredients_model: str
    ingredients_prompt: str
    ingredients_route: dict | None  # the router's trace when a model proposed ingredients
    contexts: list[DishContext]  # after decide
    meal: MealVerdict
    clarifying_question: str | None
    explanation: Explanation
    explanation_source: str  # model | template
    explanation_model: str
    explanation_prompt: str
    explanation_routes: list[dict]  # one router trace per attempt (the second one escalates)
    explanation_cached: bool  # reused from the explanation cache, no model call
    guard_problems: list[str]
    meal_check_id: str


# Separators between dishes in typed text, in English and Bangla.
_SPLIT = re.compile(r"[,;+&\n।]|\band\b|\bwith\b|(?<=\s)(?:ও|আর|এবং|সাথে|সঙ্গে|দি(?:য়|য়)ে)(?=\s)", re.I)


@dataclass(frozen=True)
class Event:
    name: str
    data: dict[str, Any]


class MealCheckFlow:
    def __init__(self, knowledge: Knowledge, perceiver: Perceiver, explainer: Explainer, scrubber: Scrubber, store: Store,
                 personal: Callable[[Patient], Awaitable[dict]] | None = None, screener: Screener | None = None,
                 passages=None, cache: ExplanationCache | None = None, answers: AnswerCache | None = None,
                 breaker: estimates.Breaker | None = None, estimate: bool = False):
        self.knowledge, self.perceiver, self.explainer, self.scrubber, self.store = (
            knowledge, perceiver, explainer, scrubber, store)
        self.cache = cache  # exact-match explanation cache (explain_cache); None = always ask the model
        self.passages = passages  # paper passages for exact quotes (happygut_pipelines.passages); None = Rule Cards only
        self.screener = screener  # optional prompt-injection classifier for typed text
        self.personal = personal  # the patient's learned food evidence (spec 003); default: the store's
        self.answers = answers  # meal readings reused for the same words or photo (answer_cache.py); None = off
        self.breaker = breaker  # proposes the ingredients of a dish we don't have; None = the person picks them
        table = getattr(knowledge, "ingredients", None)
        self.table = table if estimate and table is not None and table.ingredients else None  # None = estimates are off
        self.graph = self._build()

    # ------------------------------------------------------------ graph

    def _build(self):
        g = StateGraph(State)
        g.add_node("sentinel", self.sentinel)
        g.add_node("escalate", self.escalate)
        g.add_node("scrub", self.scrub)
        g.add_node("perceive", self.perceive)
        g.add_node("resolve", self.resolve)
        g.add_node("ingredients", self.ingredients)
        g.add_node("decide", self.decide)
        g.add_node("explain", self.explain)
        g.add_node("store", self.save)
        g.add_edge(START, "sentinel")
        g.add_conditional_edges("sentinel", lambda s: "escalate" if s["red_flags"] else "scrub", ["escalate", "scrub"])
        g.add_edge("escalate", END)
        g.add_edge("scrub", "perceive")
        g.add_conditional_edges("perceive", self._after_perceive, ["resolve", END])
        g.add_edge("resolve", "ingredients")
        g.add_edge("ingredients", "decide")
        g.add_edge("decide", "explain")
        g.add_edge("explain", "store")
        g.add_edge("store", END)
        return g.compile()

    @staticmethod
    def _after_perceive(s: State) -> str:
        p = s.get("perception")
        if s.get("perception_error") or (p is not None and not p.is_food):
            return END
        return "resolve"

    # ------------------------------------------------------------ nodes

    async def sentinel(self, s: State) -> State:
        # Runs on the raw text, before anything else and before any model call (Constitution II).
        result = check_red_flags(s.get("text") or "")
        return {"red_flags": list(result.categories)}

    async def escalate(self, s: State) -> State:
        await self.store.save_red_flag(s["patient"].id, s["red_flags"])
        return {}

    async def scrub(self, s: State) -> State:
        text = s.get("text")
        if not text:
            return {"scrubbed": None, "pii_found": {}}
        result = self.scrubber.scrub(text)
        return {"scrubbed": result.text, "pii_found": result.found}

    async def perceive(self, s: State) -> State:
        text = s.get("scrubbed")
        if s.get("image") is None and text and (local := self._exact_names(text)) is not None:
            # Every part of the typed meal is exactly a known dish name: no model needed to read it (token saving).
            return {"perception": local, "perception_model": "none", "perception_prompt": "none",
                    "perception_route": None, "screen": None}
        image = s.get("image")
        key = None
        if self.answers is not None:
            # Same words (after the privacy scrub) or the same photo, same language and prompt: reuse the reading.
            ref = getattr(getattr(self.perceiver, "prompt", None), "ref", "")
            key = answer_key("perceive", ref, s["lang"], text or "", image.data if image is not None else b"")
            hit = self.answers.get("perceive", key)
            if hit is not None:
                update, task = hit
                return {**update, "perception": update["perception"].model_copy(deep=True),
                        "perception_route": cached_route(task, update["perception_model"])}
        screening = asyncio.create_task(self.screener.screen(text)) if self.screener and text else None
        try:
            run = await self.perceiver.perceive(text=text, image=image, lang=s["lang"])
        except Exception as exc:  # every model on the route failed
            log.warning("perception failed: %s", describe_error(exc))
            update = await self._without_model(s, exc)
            update["screen"] = await _screen_result(screening)
            return update
        update = {"perception": run.output, "perception_model": run.model, "perception_prompt": run.prompt,
                  "screen": await _screen_result(screening)}
        if key is not None and not (run.route or {}).get("weak"):  # a weak reading is never reused
            task = (run.route or {}).get("task") or ("perceive_photo" if image is not None else "perceive_text_en")
            self.answers.put(key, ({**update, "perception": run.output.model_copy(deep=True)}, task))
        return {**update, "perception_route": run.route}

    def _exact_names(self, text: str) -> Perception | None:
        """A Perception when every part of the text (split on commas, "and", "ও", "আর"…) is exactly one dish's name
        or alias; None when any part isn't, so anything less certain still goes to the model."""
        exact = getattr(self.knowledge, "exact", None)
        if exact is None:
            return None
        parts = [p.strip() for p in _SPLIT.split(text) if p and p.strip()]
        if not parts or len(parts) > 12:
            return None
        found = [exact(p) for p in parts]
        if any(r is None for r in found):
            return None
        items = [PerceivedItem(name_en=r.name_en, name_bn=r.name_bn or None, confidence=1.0) for r in found]
        return Perception(is_food=True, items=items)

    async def _without_model(self, s: State, exc: Exception) -> State:
        route = {"task": exc.task, "model": "none", "weak": None, "attempts": [a.as_dict() for a in exc.attempts]} \
            if isinstance(exc, RouteFailed) else None
        if s.get("image") is None and s.get("scrubbed"):
            # Text still works without a model: split the sentence and resolve each part against the dish names.
            parts = [p.strip() for p in _SPLIT.split(s["scrubbed"]) if p.strip()][:12] or [s["scrubbed"]]
            items = [PerceivedItem.model_construct(name_en=p, name_bn=None, confidence=0.8, preparation=None,
                                                   portion=None) for p in parts]
            return {"perception": Perception(is_food=True, items=items), "perception_model": "none",
                    "perception_prompt": "none", "perception_route": route}
        return {"perception": None, "perception_error": "perception_unavailable",
                "perception_model": "none", "perception_prompt": "none", "perception_route": route}

    async def resolve(self, s: State) -> State:
        lang = s["lang"]
        contexts = []
        for i, item in enumerate(s["perception"].items):
            res = self.knowledge.resolve(item.name_en, item.name_bn or "")
            if res is None:
                evidence = DishEvidence(dish_id=f"unresolved:{i}", components={}, perception_confidence=item.confidence,
                                        resolution_confidence=0.0)
                name = item.name_bn if lang == "bn" and item.name_bn else item.name_en
                contexts.append(_Pending(item.name_en, name, evidence, resolved=False, portion=item.portion,
                                         preparation=item.preparation))
            else:
                evidence = self.knowledge.evidence(res.dish_id, item.confidence, res.score)
                name = res.name_bn if lang == "bn" else res.name_en
                contexts.append(_Pending(item.name_en, name, evidence, resolved=True, portion=item.portion))
        return {"pending": contexts}

    async def ingredients(self, s: State) -> State:
        """Propose the usual ingredients of the dishes we have no recipe for. Never judged until confirmed."""
        unknown = [p for p in s["pending"] if not p.resolved]
        if self.table is None or not unknown:
            return {}
        update: State = {}
        by_number: dict[int, estimates.DishBreakdown] = {}
        if self.breaker is not None:
            names = [f"{p.perceived_name} ({p.preparation})" if p.preparation else p.perceived_name for p in unknown]
            key = answer_key("ingredients", getattr(getattr(self.breaker, "prompt", None), "ref", ""), names)
            hit = self.answers.get("ingredients", key) if self.answers is not None else None
            try:
                if hit is not None:
                    out, model, prompt = hit
                    route = cached_route("dish_ingredients", model)
                else:
                    out, model, prompt, route = await asyncio.wait_for(
                        self.breaker.breakdown(names), estimates.PROPOSAL_TIMEOUT_S)
                    if self.answers is not None:
                        self.answers.put(key, (out, model, prompt))
                by_number = {d.number: d for d in out.dishes}
                update = {"ingredients_model": model, "ingredients_prompt": prompt, "ingredients_route": route}
            except Exception as exc:  # the person can still pick the ingredients
                log.warning("ingredient proposal failed: %s", describe_error(exc))
        for number, p in enumerate(unknown, start=1):
            p.estimate = estimates.proposal(self.table, by_number.get(number))
        return {**update, "pending": s["pending"]}

    async def confirm(self, patient: Patient, record: MealCheckRecord, lang: str,
                      confirmation: estimates.Confirmation) -> dict:
        """Judge a saved meal again with the ingredients the person confirmed. Raises ``ValueError`` when a dish in
        the confirmation isn't one we lack a recipe for. The saved check is updated, not duplicated."""
        if self.table is None:
            raise ValueError("estimates_off")
        given = {d.index: d for d in confirmation.dishes}
        pending = []
        for i, dish in enumerate(record.dishes):
            name, estimate = dish["name"], dish.get("estimate")
            if dish["dish_id"]:
                evidence = self.knowledge.evidence(dish["dish_id"], dish["confidence"], dish["confidence"])
                en, bn = self.knowledge.names(dish["dish_id"])
                name = bn if lang == "bn" else en
            elif estimate is None:
                evidence = DishEvidence(dish_id=f"unresolved:{i}", components={}, resolution_confidence=0.0)
            else:
                if i in given:
                    estimate = estimates.confirmed(self.table, given.pop(i), lambda t: self.scrubber.scrub(t).text if t else "")
                evidence = estimates.evidence(self.table, estimate, i) if estimate["confirmed"] else \
                    DishEvidence(dish_id=f"unresolved:{i}", components={}, resolution_confidence=0.0)
            pending.append(_Pending(dish["perceived_name"], name, evidence, resolved=bool(dish["dish_id"]),
                                    portion=dish.get("portion"), estimate=estimate))
        if given:
            raise ValueError("not_an_unknown_dish")
        s: dict = {"patient": patient, "lang": lang, "pending": pending}
        s.update(await self.decide(s))
        s.update(await self.explain(s))
        trace = {**(record.explanation.get("trace") or {}), **{k: v for k, v in answer_trace(s).items()
                                                               if k in ("verdict", "retrieval", "explanation")}}
        explanation = {**explanation_payload(s), "clarifying_question": s.get("clarifying_question"), "trace": trace}
        meal: MealVerdict = s["meal"]
        updated = replace(
            record, dishes=dishes_payload(s["contexts"], lang), verdict=meal.verdict.value, risk=meal.risk,
            confidence=meal.confidence, evidence_ids=_evidence_ids(s["contexts"]), explanation=explanation,
            engine_version=meal.config_version,
            model_versions={**record.model_versions, "explanation": s.get("explanation_model", "none")},
            prompt_versions={**record.prompt_versions, "explanation": s.get("explanation_prompt", "none")})
        await self.store.update_meal_check(updated)
        return {"meal_check_id": record.id, "verdict": self._verdict_data(s), "explanation": explanation}

    async def decide(self, s: State) -> State:
        lang, patient = s["lang"], s["patient"]
        pending: list[_Pending] = s["pending"]
        personal = await (self.personal(patient) if self.personal else self.store.personal_evidence(patient.id))
        meal = assess_meal(
            [p.evidence for p in pending], patient.profile, self.knowledge.rules(), personal,
            self.knowledge.alternatives_pool(), DEFAULT_CONFIG,
        )
        contexts = []
        shown: set[str] = set()  # papers already quoted for this meal
        for p, dv in zip(pending, meal.dishes):
            alt_name = None
            if dv.alternative_id:
                en, bn = self.knowledge.names(dv.alternative_id)
                alt_name = bn if lang == "bn" else en
            ctx = DishContext(perceived_name=p.perceived_name, verdict=dv, resolved=p.resolved, name=p.name,
                              alternative_name=alt_name, portion=p.portion, estimate=p.estimate)
            if ctx.estimated:
                ctx.estimate_names = ", ".join(estimates.ingredient_names(self.table, p.estimate, lang))
            ctx.evidence = build_evidence(ctx, self.knowledge, lang)
            paper = paper_evidence(ctx, patient.profile, self.passages, shown)
            if paper:
                ctx.evidence.append(paper)
            contexts.append(ctx)

        question = s["perception"].clarifying_question if s.get("perception") else None
        if question and guard.check_text(question, lang):
            question = None  # the model's question failed the wording/language check
        if any(c.estimate and not c.estimated for c in contexts):
            question = i18n.t(lang, "clarify.ingredients")  # the app shows the ingredient list under it
        elif any(c.estimated for c in contexts) and meal.verdict == Verdict.NOT_SURE:
            question = None  # already answered: the dish's text says what is still unknown
        elif meal.verdict == Verdict.NOT_SURE and not question:
            question = i18n.t(lang, "clarify.default" if contexts else "no_items")
        return {"contexts": contexts, "meal": meal, "clarifying_question": question}

    async def explain(self, s: State) -> State:
        lang, contexts = s["lang"], s["contexts"]
        explained = [c for c in contexts if c.explainable]
        if not explained:
            return {"explanation": guard.template(contexts, lang), "explanation_source": "template",
                    "explanation_model": "none", "explanation_prompt": "none", "guard_problems": [], "explanation_routes": []}
        problems: list[str] = []
        routes: list[dict] = []
        data = packet(contexts)
        diagnosis = s["patient"].diagnosis.value
        key = None
        if self.cache is not None:
            key = cache_key(getattr(getattr(self.explainer, "prompt", None), "ref", "none"), lang, diagnosis, data)
            hit = self.cache.get(key)
            if hit is not None and guard.check(hit.explanation, contexts, lang).ok:  # checked again before it is shown
                return {"explanation": guard.complete(hit.explanation, contexts, lang), "explanation_source": "model",
                        "explanation_model": hit.model, "explanation_prompt": hit.prompt, "guard_problems": [],
                        "explanation_cached": True,
                        "explanation_routes": [{"task": "explain", "model": hit.model, "weak": None, "cached": True,
                                                "tokens_in": 0, "tokens_out": 0, "attempts": []}]}
        rejected: tuple[str, ...] = ()  # the model whose draft the guard rejected
        for attempt in range(2):  # one regeneration on a different, stronger model, then the template (plan decision MC5)
            try:
                kwargs = {"escalate": True, "avoid": rejected} if attempt > 0 else {}
                run = await self.explainer.explain(packet=data, lang=lang, diagnosis=diagnosis, **kwargs)
            except Exception as exc:
                log.warning("explanation failed: %s", describe_error(exc))
                problems.append(f"model_error:{type(exc).__name__}")
                if isinstance(exc, RouteFailed):
                    routes.append({"task": exc.task, "model": "none", "weak": None, "attempts": [a.as_dict() for a in exc.attempts]})
                break
            if run.route:
                routes.append(run.route)
            result = guard.check(run.output, contexts, lang)
            if result.ok:
                if key is not None:  # only answers the guard accepted are kept
                    used = sum(int(r.get("tokens_in", 0)) + int(r.get("tokens_out", 0)) for r in routes)
                    self.cache.put(key, run.output, run.model, run.prompt, used)
                return {"explanation": guard.complete(run.output, contexts, lang), "explanation_source": "model",
                        "explanation_model": run.model, "explanation_prompt": run.prompt, "guard_problems": problems,
                        "explanation_routes": routes}
            problems += list(result.problems)
            rejected = ((run.route or {}).get("model") or run.model,)
        return {"explanation": guard.template(contexts, lang), "explanation_source": "template",
                "explanation_model": "none", "explanation_prompt": "none", "guard_problems": problems,
                "explanation_routes": routes}

    async def save(self, s: State) -> State:
        meal: MealVerdict = s["meal"]
        record = MealCheckRecord(
            patient_id=s["patient"].id,
            input_type="photo" if s.get("image") is not None else "text",
            input_text=s.get("scrubbed"),
            dishes=dishes_payload(s["contexts"], s["lang"]),
            verdict=meal.verdict.value,
            risk=meal.risk,
            confidence=meal.confidence,
            evidence_ids=_evidence_ids(s["contexts"]),
            explanation={**explanation_payload(s), "clarifying_question": s.get("clarifying_question")},
            engine_version=meal.config_version,
            model_versions={"perception": s.get("perception_model", "none"), "explanation": s.get("explanation_model", "none"),
                            **({"ingredients": s["ingredients_model"]} if s.get("ingredients_model") else {})},
            prompt_versions={"perception": s.get("perception_prompt", "none"), "explanation": s.get("explanation_prompt", "none"),
                             **({"ingredients": s["ingredients_prompt"]} if s.get("ingredients_prompt") else {})},
            is_synthetic=s["patient"].is_synthetic,
        )
        await self.store.save_meal_check(record)
        return {"meal_check_id": record.id}

    # ------------------------------------------------------------ streaming

    async def stream(self, patient: Patient, lang: str, text: str | None, image: CleanImage | None) -> AsyncIterator[Event]:
        state: State = {"patient": patient, "lang": lang, "text": text, "image": image}
        current: dict = dict(state)
        started = time.perf_counter()
        with tracing.meal_check_span(**{
            "happygut.input_type": "photo" if image is not None else "text", "happygut.lang": lang,
            "langfuse.user.id": tracing.pseudonym(patient.id),
            "langfuse.trace.tags": ["sample-data"] if patient.is_synthetic else ["patient"],
        }) as span:
            async for update in self.graph.astream(state, stream_mode="updates"):
                for node, delta in update.items():
                    current.update(delta or {})
                    span.add_event(f"step:{node}", {"elapsed_ms": round((time.perf_counter() - started) * 1000)})
                    for event in self._events(node, current):
                        if event.name == "verdict":
                            span.set_attribute("happygut.verdict", event.data["verdict"])
                            span.set_attribute("happygut.engine_version", event.data["engine_version"])
                            span.set_attribute("happygut.dishes", len(event.data["dishes"]))
                        elif event.name == "explanation":
                            span.set_attribute("happygut.explanation_source", event.data.get("source", ""))
                            span.set_attribute("happygut.explanation_cached",
                                               bool(((event.data.get("trace") or {}).get("explanation") or {}).get("cached")))
                        elif event.name == "red_flag":
                            span.set_attribute("happygut.red_flag", True)
                        elif event.name == "done":
                            span.set_attribute("happygut.meal_check_id", event.data["meal_check_id"])
                        elif event.name in ("error", "not_food"):
                            span.set_attribute("happygut.outcome", event.name)
                        yield event
            span.set_attribute("happygut.total_ms", round((time.perf_counter() - started) * 1000))

    def _events(self, node: str, s: dict) -> list[Event]:
        lang = s["lang"]
        if node == "escalate":
            cats = s["red_flags"]
            return [Event("red_flag", {
                "categories": cats,
                "title": i18n.t(lang, "red_flag.title"),
                "message": i18n.t(lang, "red_flag.body"),
                "reasons": [i18n.t(lang, f"red_flag.category.{c}") for c in cats],
            })]
        if node == "perceive":
            if s.get("perception_error"):
                return [Event("error", {"code": s["perception_error"]})]
            if s.get("perception") is not None and not s["perception"].is_food:
                return [Event("not_food", {"message": i18n.t(lang, "not_food")})]
        if node == "resolve":
            return [Event("dishes", {"dishes": [
                {"dish_id": p.evidence.dish_id if p.resolved else None, "name": p.name, "perceived_name": p.perceived_name,
                 "resolved": p.resolved, "perception_confidence": p.evidence.perception_confidence,
                 "resolution_confidence": p.evidence.resolution_confidence}
                for p in s["pending"]
            ]})]
        if node == "decide":
            return [Event("verdict", self._verdict_data(s))]
        if node == "explain":
            return [Event("explanation", explanation_payload(s))]
        if node == "store":
            return [Event("done", {"meal_check_id": s["meal_check_id"]})]
        return []


    def _verdict_data(self, s: dict) -> dict:
        lang, meal = s["lang"], s["meal"]
        data = {
            "verdict": meal.verdict.value, "emoji": meal.verdict.emoji, "label": i18n.t(lang, f"verdict.{meal.verdict.value}"),
            "risk": meal.risk, "confidence": meal.confidence, "engine_version": meal.config_version,
            "dishes": dishes_payload(s["contexts"], lang), "clarifying_question": s.get("clarifying_question"),
        }
        if not self.knowledge.reviewed_only:
            data["note"] = i18n.t(lang, "unreviewed_knowledge")
        return data


def _evidence_ids(contexts: list[DishContext]) -> list[str]:
    return sorted({e for c in contexts for e in c.verdict.evidence_ids})


@dataclass
class _Pending:
    perceived_name: str
    name: str
    evidence: DishEvidence
    resolved: bool
    portion: str | None = None  # small | medium | large, when the photo or text showed it
    preparation: str | None = None  # as perceived ("fried"); only used to propose ingredients
    estimate: dict | None = None  # estimates.proposal / estimates.confirmed


def dishes_payload(contexts: list[DishContext], lang: str) -> list[dict]:
    out = []
    for c in contexts:
        v = c.verdict
        out.append({
            "dish_id": v.dish_id if c.resolved else None,
            "name": c.name,
            "perceived_name": c.perceived_name,
            "portion": c.portion,
            "verdict": v.verdict.value,
            "emoji": v.verdict.emoji,
            "label": i18n.t(lang, f"verdict.{v.verdict.value}"),
            "risk": v.risk,
            "confidence": v.confidence,
            "reason": v.reason,
            "contributions": {"guideline": v.guideline_contribution, "personal": v.personal_contribution},
            "components": [
                {"component": a.component.value, "level": a.level.name.lower() if a.level is not None else "unknown",
                 "risk": a.risk, "guideline": a.guideline_score, "personal": a.personal_score,
                 "rule_ids": list(a.rule_ids), "tolerated": a.tolerated}
                for a in v.components if a.risk > 0 or a.rule_ids
            ],
            "evidence_ids": list(v.evidence_ids),
            "alternative": {"dish_id": v.alternative_id, "name": c.alternative_name} if v.alternative_id else None,
            **({"estimate": c.estimate} if c.estimate else {}),
        })
    return out


def explanation_payload(s: dict) -> dict:
    exp: Explanation = s["explanation"]
    by_id = {c.dish_id: c for c in s["contexts"]}
    dishes = []
    for e in exp.dishes:
        ctx = by_id.get(e.dish_id)
        citations = [ev for ev in (ctx.evidence if ctx else []) if ev["id"] in e.cited_ids]
        dishes.append({"dish_id": e.dish_id if ctx is None or ctx.resolved else None, "text": e.text,
                       "cited_ids": e.cited_ids, "citations": citations})
    return {"dishes": dishes, "summary": exp.summary, "source": s.get("explanation_source", "template"),
            "trace": answer_trace(s)}


def _retrieval_trace(s: dict) -> dict:
    """Which paper passages were found for this meal. The search runs locally, with no model at answer time."""
    papers = [e for c in s.get("contexts") or [] for e in c.evidence if e["type"] == "paper"]
    cited = {i for d in (s["explanation"].dishes if s.get("explanation") else []) for i in d.cited_ids}
    return {"method": "hybrid", "found": len(papers), "cited": sum(1 for e in papers if e["id"] in cited),
            "passages": [e["id"] for e in papers]}


def answer_trace(s: dict) -> dict:
    """"How this answer was made": which model did each step and why, and which steps used no AI."""
    meal = s.get("meal")
    perception_model = s.get("perception_model", "none")
    citations = sum(len(d.cited_ids) for d in s["explanation"].dishes) if s.get("explanation") else 0
    return {
        "input": "photo" if s.get("image") is not None else "text",
        "perception": {"model": perception_model, "route": s.get("perception_route"),
                       "method": "model" if perception_model != "none" else "name_match"},
        **({"ingredients": {"model": s["ingredients_model"], "route": s.get("ingredients_route")}}
           if s.get("ingredients_model") else {}),
        "screen": s.get("screen"),
        "pii_removed": sum((s.get("pii_found") or {}).values()),
        "verdict": {"method": "engine", "engine_version": meal.config_version if meal else None},
        "retrieval": _retrieval_trace(s),
        "explanation": {"source": s.get("explanation_source", "template"), "model": s.get("explanation_model", "none"),
                        "cached": bool(s.get("explanation_cached")),
                        "routes": s.get("explanation_routes") or [],
                        "guard_retries": max(0, len(s.get("explanation_routes") or []) - 1),
                        "guard_problems": sorted({p.split(":")[0] for p in s.get("guard_problems") or []}),
                        "citations": citations},
    }


async def _screen_result(task: "asyncio.Task | None") -> dict | None:
    if task is None:
        return None
    try:
        result = await task
    except Exception:  # the screen never affects the meal check
        return None
    return result.as_dict() if result else None

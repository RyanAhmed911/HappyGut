"""FastAPI app: /v1 REST API. The meal check streams (SSE over POST); the rest is JSON."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from typing import AsyncIterator, Literal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from happygut_engine import DEFAULT_CONFIG, DEFAULT_WEIGHT_CONFIG, Diagnosis, ManualFlare, check_red_flags, index_for, usual_bedtime

from . import __version__, docs, estimates, foods, i18n, jobs, tracing
from .limits import UsageLimits, client_ip
from .agents import (Perception, PydanticExplainer, PydanticPerceiver, RoutedExplainer, RoutedPerceiver, Unavailable,
                     build_model, single_model)
from .auth import AuthError, SupabaseVerifier, Verifier
from .care import (MAX_APPOINTMENTS, MAX_MEDICATIONS, AppointmentIn, AppointmentOut, DoseIn, MedicationIn, MedicationOut,
                   doses_for)
from .demo import PERSONAS, DemoVerifier, TestAccounts, keep_sample_dates_current, seed_demo, seed_persona
from .diary import (
    CLOCK, PORTION_FACTOR, DiaryAddIn, DiaryFood, DiarySaveIn, IndexOut, StressPeriodIn, StressPeriodOut, build_entry,
    items_of, usual_foods,
)
from .flow import Event, MealCheckFlow
from .explain_cache import ExplanationCache
from .images import ImageRejected, sanitise
from .insights import SCOPES, Insights
from .knowledge import Knowledge, MemoryKnowledge
from .model_catalog import choose, choose_routes
from .pii import Scrubber, build_scrubber
from .prompts import load_prompt
from .answer_cache import AnswerCache
from .assistant import Assistant, RoutedAsk, gemini_embedder
from .router import ASK_PLAN, Router
from .screen import PromptGuard
from .settings import Settings, get_settings
from .store import MemoryStore, NotSupported, Patient, PostgresStore, Store

log = logging.getLogger("happygut.api")
MAX_TEXT = 1000
DIARY_EDIT_DAYS = 2  # a diary can be filled in up to 2 days late (spec 003 FR-007)
APPOINTMENT_HORIZON_DAYS = 730  # tests and appointments up to two years ahead
WEIGHT_BACKFILL_DAYS = 365  # older weigh-ins (e.g. from a clinic visit) can be added up to a year back
Lang = Literal["bn", "en"]


class Feedback(BaseModel):
    answer: Literal["right", "wrong", "not_sure"]


class WeightIn(BaseModel):
    kg: float = Field(ge=DEFAULT_WEIGHT_CONFIG.min_kg, le=DEFAULT_WEIGHT_CONFIG.max_kg)


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class ProfileUpdate(BaseModel):
    language: Lang | None = None
    reminder_time: str | None = Field(default=None, pattern=CLOCK)
    diagnosis: Literal["CD", "UC"] | None = None
    phenotypes: list[Literal["stricturing", "lactose_intolerant", "ibs_like_symptoms"]] | None = Field(default=None, max_length=3)


class PeriodDecision(BaseModel):
    start: date
    decision: Literal["confirm", "reject"]


class ManualFlareIn(BaseModel):
    start: date
    end: date | None = None


@dataclass
class Services:
    settings: Settings
    knowledge: Knowledge
    store: Store
    verifier: Verifier
    flow: MealCheckFlow
    insights: Insights | None = None
    scrubber: Scrubber | None = None
    demo: DemoVerifier | None = None
    accounts: TestAccounts | None = None
    models: dict[str, bool] | None = None
    model_names: dict[str, list[str]] | None = None
    router: Router | None = None
    docs_state: docs.DocsState | None = None
    docs_admin: docs.DocsAdmin | None = None
    assistant: Assistant | None = None
    usage: UsageLimits | None = None  # model-backed requests per person and visitor (limits.py)

    def __post_init__(self) -> None:
        self.insights = self.insights or Insights(self.store, self.knowledge, self.settings.timezone)
        cfg = self.settings
        self.docs_state = self.docs_state or docs.DocsState(cfg.docs_visible, cfg.docs_starts_at, cfg.docs_ends_at)
        self.docs_admin = self.docs_admin or docs.DocsAdmin(cfg.docs_admin_password, cfg.session_secret)
        self.usage = self.usage or UsageLimits(cfg.usage_per_visitor_per_hour, cfg.usage_per_person_per_hour)
        self.scrubber = self.scrubber or self.flow.scrubber
        if self.flow.personal is None:
            self.flow.personal = self.insights.personal_evidence
        if self.assistant is None:
            models = None
            if self.router is not None and ASK_PLAN in self.router.routes:
                models = RoutedAsk(self.router, load_prompt(cfg.prompts_dir, "ask-plan"), load_prompt(cfg.prompts_dir, "ask-answer"),
                                   cfg.model_timeout_s)
            self.assistant = Assistant(self.insights, self.flow, self.knowledge, models, self.flow.passages,
                                       gemini_embedder(cfg.gemini_api_key), answers=getattr(self.flow, "answers", None))


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    lang: Literal["bn", "en"] | None = None


def make_store(settings: Settings) -> Store:
    """Memory or Postgres, per settings.storage (AR25)."""
    if settings.storage == "postgres" or (settings.storage == "auto" and settings.supabase_db_url and not settings.demo_mode):
        if not settings.supabase_db_url:
            raise RuntimeError("STORAGE=postgres needs SUPABASE_DB_URL (apply supabase/migrations first)")
        return PostgresStore(settings.supabase_db_url)
    return MemoryStore()


def build_services(settings: Settings) -> Services:
    knowledge = MemoryKnowledge.from_seeds(settings.seeds_dir, include_drafts=settings.include_draft_seeds)
    demo = DemoVerifier(settings.session_secret) if settings.demo_mode else None
    accounts = TestAccounts({p.key: getattr(settings, f"test_password_{p.key}", "") for p in PERSONAS}) if settings.demo_mode else None
    store = make_store(settings)
    if settings.router and (settings.gemini_api_key or settings.groq_api_key):
        return _routed_services(settings, knowledge, store, demo, accounts)
    models = {"perception": True, "explanation": True}
    if settings.resolve_models and (settings.gemini_api_key or settings.groq_api_key):
        choice = choose(settings)
        perception_names, explanation_names = choice.perception, choice.explanation
    else:
        perception_names = [settings.perception_model, settings.perception_fallback_model]
        explanation_names = [settings.explanation_model, settings.explanation_fallback_model]
    log.info("models: perception %s, explanation %s", perception_names, explanation_names)
    try:
        perceiver = PydanticPerceiver(
            build_model(perception_names, settings.gemini_api_key, settings.groq_api_key, settings.gemini_base_url),
            load_prompt(settings.prompts_dir, "meal-perception"), settings.model_timeout_s)
    except RuntimeError:
        log.warning("no perception model key: photos are unavailable, typed text still works")
        perceiver, models["perception"] = Unavailable(), False
    try:
        explainer = PydanticExplainer(
            build_model(explanation_names, settings.gemini_api_key, settings.groq_api_key, settings.gemini_base_url),
            load_prompt(settings.prompts_dir, "meal-explanation"), settings.model_timeout_s)
    except RuntimeError:
        log.warning("no explanation model key: explanations use the cited template")
        explainer, models["explanation"] = Unavailable(), False
    scrubber = build_scrubber(settings.pii_presidio, settings.pii_bengali_ner_model, knowledge.all_names())
    flow = MealCheckFlow(knowledge, perceiver, explainer, scrubber, store, passages=load_passages(settings),
                         answers=_answer_cache(settings), estimate=settings.ingredient_estimates)
    verifier: Verifier = demo if demo else SupabaseVerifier(settings.supabase_url, settings.jwt_audience)
    names = {"perception": perception_names if models["perception"] else [],
             "explanation": explanation_names if models["explanation"] else []}
    return Services(settings, knowledge, store, verifier, flow, demo=demo, accounts=accounts, models=models, model_names=names)


def load_passages(settings: Settings):
    """The paper passage index (R2), or None when switched off or not built."""
    corpus = settings.seeds_dir / "corpus"
    if not settings.rag or not (corpus / "chunks.jsonl").exists():
        return None
    from happygut_pipelines.passages import Passages  # noqa: PLC0415

    p = Passages(corpus)
    log.info("paper passages: %d from %d papers, %s search", len(p.chunks), len(p.papers),
             "hybrid" if p.vectors and p.query_vectors else "keyword")
    return p


def perception_check(knowledge: Knowledge):
    """A reading is weak (worth a stronger model) when it names food but none of it is a dish we know,
    or a photo reading is unsure of everything. "Not food" is a valid answer, not a weak one."""
    def check(p: Perception, is_photo: bool) -> str | None:
        if not p.is_food:
            return None
        if not p.items:
            return "no_items"
        if not any(knowledge.resolve(i.name_en, i.name_bn or "") for i in p.items):
            return "unknown_dish"
        if is_photo and max(i.confidence for i in p.items) < 0.5:
            return "low_confidence"
        return None
    return check


def _answer_cache(settings: Settings) -> AnswerCache | None:
    return AnswerCache(settings.answer_cache_items, settings.answer_cache_ttl_s) if settings.answer_cache_items > 0 else None


def _routed_services(settings: Settings, knowledge: MemoryKnowledge, store: Store, demo, accounts) -> Services:
    """Each AI task on its own route (router.py), with the names checked against what the keys can use."""
    if settings.resolve_models:
        choice = choose_routes(settings)
        routes, injection = choice.routes, choice.injection_model
    else:
        from .model_catalog import Catalog
        choice = choose_routes(settings, Catalog())  # no listing: configured names as they are
        routes, injection = choice.routes, settings.injection_model
    names = {m for r in routes.values() for m in r.models()}
    built = {n: m for n in names if (m := single_model(n, settings.gemini_api_key, settings.groq_api_key, settings.gemini_base_url))}
    router = Router(routes, built)
    photo_ok = any(m in built and m.startswith(("gemini", "gemma")) for m in routes["perceive_photo"].models())
    explain_ok = any(m in built for m in routes["explain"].models())
    perceiver = RoutedPerceiver(router, load_prompt(settings.prompts_dir, "meal-perception"), settings.model_timeout_s,
                                perception_check(knowledge))
    explainer = RoutedExplainer(router, load_prompt(settings.prompts_dir, "meal-explanation"), settings.model_timeout_s)
    screener = PromptGuard(settings.groq_api_key, injection, settings.injection_threshold) \
        if injection and settings.groq_api_key else None
    log.info("model routes: %s; injection screen: %s", router.describe(), injection or "off")
    scrubber = build_scrubber(settings.pii_presidio, settings.pii_bengali_ner_model, knowledge.all_names())
    breaker = estimates.RoutedBreakdown(router, load_prompt(settings.prompts_dir, "dish-ingredients"), knowledge.ingredients,
                                        settings.model_timeout_s) if settings.ingredient_estimates else None
    cache = ExplanationCache(settings.explanation_cache_size) if settings.explanation_cache_size > 0 else None
    flow = MealCheckFlow(knowledge, perceiver, explainer, scrubber, store, screener=screener,
                         passages=load_passages(settings), cache=cache, answers=_answer_cache(settings),
                         breaker=breaker, estimate=settings.ingredient_estimates)
    verifier: Verifier = demo if demo else SupabaseVerifier(settings.supabase_url, settings.jwt_audience)
    table = router.describe()
    model_names = {"perception": list(dict.fromkeys([table["perceive_photo"]["first"], *table["perceive_photo"]["fallbacks"]])),
                   "explanation": list(dict.fromkeys([table["explain"]["first"], *table["explain"]["fallbacks"]]))}
    model_names = {k: [m for m in v if m] for k, v in model_names.items()}
    return Services(settings, knowledge, store, verifier, flow, demo=demo, accounts=accounts,
                    models={"perception": photo_ok, "explanation": explain_ok}, model_names=model_names, router=router)


def create_app(services: Services | None = None) -> FastAPI:
    holder: dict[str, Services] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        s = holder["s"] = services or build_services(get_settings())
        keeper: asyncio.Task | None = None
        log.info("knowledge loaded: %s (reviewed only: %s)", s.knowledge.counts(), s.knowledge.reviewed_only)
        if s.demo is not None and isinstance(s.knowledge, MemoryKnowledge):  # memory or Postgres (AR25)
            await seed_demo(s.store, s.knowledge, s.insights, s.flow, s.settings.sample_dates_move)
            if s.settings.sample_dates_move:
                keeper = asyncio.create_task(keep_sample_dates_current(s.store, s.knowledge, s.insights))
            log.info("test accounts ready: %s", ", ".join(p.email for p in PERSONAS))
            for email, password in (s.accounts.generated if s.accounts else {}).items():
                # Only generated, per-run passwords are printed; configured ones never are.
                print(f"  test account {email}: no password configured, using {password} for this run", flush=True)
        # After seeding, so only real meal checks are traced (not the sample history).
        cfg = s.settings
        if not tracing.enabled() and tracing.setup(cfg.langfuse_public_key, cfg.langfuse_secret_key, cfg.langfuse_host,
                                                   environment="demo" if cfg.demo_mode else "production", version=__version__):
            print(f"  tracing to Langfuse at {cfg.langfuse_host}", flush=True)
        yield
        if keeper:
            keeper.cancel()
        tracing.shutdown()  # flush what is queued

    settings = services.settings if services else get_settings()
    app = FastAPI(title="HappyGut API", version=__version__, lifespan=lifespan,
                  description="Self-management support, not a medical device. Verdicts come from the HappyGut engine.")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])

    @app.exception_handler(NotSupported)
    async def not_supported(_: Request, exc: NotSupported) -> JSONResponse:
        return JSONResponse({"detail": f"not_available_on_this_storage:{exc}"}, status_code=501)

    def svc() -> Services:
        return holder["s"]

    async def current_patient(authorization: str = Header(default=""), s: Services = Depends(svc)) -> Patient:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(401, "missing_token")
        try:
            user_id = s.verifier.user_id(token)
        except AuthError:
            raise HTTPException(401, "invalid_token") from None
        patient = await s.store.patient_for_user(user_id)
        if patient is None:
            raise HTTPException(404, "no_profile")
        return patient

    async def profile(patient: Patient, s: Services) -> dict:
        try:
            state = (await s.insights.effective_state(patient)).value
        except NotSupported:
            state = patient.state.value
        return {
            "id": patient.id, "display_name": patient.display_name, "diagnosis": patient.diagnosis.value,
            "phenotypes": sorted(patient.phenotypes), "state": state, "language": patient.language,
            "reminder_time": patient.reminder_time, "is_synthetic": patient.is_synthetic,
        }

    # ------------------------------------------------------------ health, demo, profile

    @app.get("/v1/health")
    async def health(s: Services = Depends(svc)) -> dict:
        return {
            "status": "ok", "version": __version__, "engine_version": DEFAULT_CONFIG.version,
            "knowledge": {**s.knowledge.counts(), "reviewed_only": s.knowledge.reviewed_only},
            "storage": type(s.store).__name__, "demo_mode": s.demo is not None, "sign_in": s.accounts is not None, "tracing": tracing.enabled(),
            "models": s.models or {"perception": True, "explanation": True},
            "model_names": s.model_names or {},
            "routes": s.router.describe() if s.router else None,
            "route_health": s.router.health.status() if s.router else None,
            "explanation_cache": s.flow.cache.stats() if getattr(s.flow, "cache", None) is not None else None,
            "answer_cache": s.flow.answers.stats() if getattr(s.flow, "answers", None) is not None else None,
        }

    def within_usage(s: Services, patient: Patient, request: Request, text: str | None) -> None:
        """Meal checks and Ask HappyGut call free-tier models: a per-person, per-visitor hourly limit (limits.py).
        A message with a danger sign is never limited: it must always reach the red-flag escalation (rule 5)."""
        if text and check_red_flags(text).triggered:
            return
        wait = s.usage.take(patient.id, client_ip(request)) if s.usage else 0
        if wait:
            raise HTTPException(429, "too_many_requests", headers={"Retry-After": str(wait)})

    @app.post("/v1/auth/login")
    async def login(body: Credentials, request: Request, s: Services = Depends(svc)) -> dict:
        if s.demo is None or s.accounts is None:
            raise HTTPException(404, "sign_in_unavailable")
        ip = client_ip(request)
        if s.accounts.locked(body.email, ip):
            raise HTTPException(429, "too_many_attempts")
        persona = s.accounts.check(body.email, body.password, ip)
        if persona is None:
            raise HTTPException(401, "invalid_credentials")
        return {"token": s.demo.issue(persona.user_id), "expires_in": 12 * 3600}

    @app.post("/v1/account/restore")
    async def restore_account(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        """Put a test account's sample records back as they were (any judge may have changed them)."""
        persona = next((p for p in PERSONAS if p.patient_id == patient.id), None)
        if persona is None or not isinstance(s.knowledge, MemoryKnowledge):
            raise HTTPException(404, "not_a_test_account")
        restored = await seed_persona(persona, s.store, s.knowledge, s.insights, s.flow)
        restored = await s.store.update_patient(restored.id, patient.language, None) or restored
        return await profile(restored, s)

    @app.post("/v1/ask")
    async def ask(body: AskIn, request: Request, patient: Patient = Depends(current_patient),
                  s: Services = Depends(svc)) -> dict:
        """Ask HappyGut (R4): a question about her own records or the research, answered by HappyGut's own
        functions and worded by a model (assistant.py). Red flags and medicine questions never reach a model."""
        within_usage(s, patient, request, body.question)
        lang = body.lang or patient.language
        return await s.assistant.ask(patient, body.question, lang)

    @app.get("/v1/me/export")
    async def export_data(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> JSONResponse:
        """Everything HappyGut stores about this person, as one JSON file (transparency page, R3)."""
        from dataclasses import asdict, is_dataclass  # noqa: PLC0415

        def plain(x):
            if hasattr(x, "model_dump"):
                return x.model_dump(mode="json")
            if is_dataclass(x):
                return jsonable_encoder(asdict(x))
            return jsonable_encoder(x)

        data = {
            "exported_at": datetime.now(UTC).isoformat(),
            "is_synthetic": patient.is_synthetic,
            "note": "Sample (simulated) data." if patient.is_synthetic else "Your HappyGut records.",
            "profile": plain(patient),
            "meal_checks": [plain(r) for r in await s.store.list_meal_checks(patient.id, limit=10_000)],
            "diary": [plain(d) for d in await s.store.list_diary(patient.id)],
            "stress_periods": [plain(x) for x in await s.store.list_stress_periods(patient.id)],
            "medications": [plain(x) for x in await s.store.list_medications(patient.id)],
            "appointments": [plain(x) for x in await s.store.list_appointments(patient.id)],
            "weights": [{"day": d.isoformat(), "kg": kg} for d, kg in await s.store.list_weights(patient.id)],
        }
        name = f"happygut-export-{date.today().isoformat()}.json"
        return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.delete("/v1/me/data", status_code=204)
    async def delete_data(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> None:
        """Delete this person's records: diary, meal checks, medicines, appointments, weights, periods.
        The account stays so they can sign in again (both storage backends)."""
        await s.store.reset_patient(patient.id, keep_account=True)
        s.insights.forget(patient.id)

    @app.get("/v1/me")
    async def me(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await profile(patient, s)

    @app.patch("/v1/me")
    async def update_me(body: ProfileUpdate, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        updated = await s.store.update_patient(
            patient.id, body.language, body.reminder_time,
            Diagnosis(body.diagnosis) if body.diagnosis else None,
            frozenset(body.phenotypes) if body.phenotypes is not None else None)
        updated = updated or patient
        if updated.diagnosis != patient.diagnosis:
            # The clinical index follows the diagnosis (HBI for Crohn's, SCCAI for UC): rescore the stored days.
            for entry in await s.store.list_diary(updated.id):
                score = index_for(updated.diagnosis, items_of(entry))
                entry.index = IndexOut(name=score.name, score=score.score, parts=score.parts)
                await s.store.save_diary(updated.id, entry)
        return await profile(updated, s)

    @app.get("/v1/foods/search")
    async def food_search(q: str = Query(min_length=1, max_length=80), _: Patient = Depends(current_patient),
                          s: Services = Depends(svc)) -> dict:
        graph = getattr(s.knowledge, "graph", None)
        matches = graph.search_dish(q, limit=6, threshold=0.35) if graph is not None else []
        return {"results": [{"dish_id": m.dish_id, "name_en": m.name_en, "name_bn": m.name_bn, "score": m.score} for m in matches]}

    async def food_guide(patient: Patient, s: Services) -> list[dict]:
        if not isinstance(s.knowledge, MemoryKnowledge):
            raise NotSupported("food_guide")
        try:
            state = await s.insights.effective_state(patient)
            personal = await s.insights.personal_evidence(patient)
        except NotSupported:
            state, personal = patient.state, {}
        return foods.guide(s.knowledge, replace(patient, state=state).profile, personal)

    @app.get("/v1/foods/guide")
    async def get_food_guide(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return {"items": await food_guide(patient, s)}

    @app.get("/v1/foods/plan")
    async def get_meal_plan(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        today = s.insights.today()
        year, week, _ = today.isocalendar()
        seed = f"{patient.id}:{year}-{week}:{patient.diagnosis.value}:{sorted(patient.phenotypes)}"
        return {**foods.plan(await food_guide(patient, s), today, seed), "start": today.isoformat()}

    # ------------------------------------------------------------ meal checks

    @app.post("/v1/meal-checks")
    async def meal_check(
        request: Request,
        text: str | None = Form(default=None),
        lang: Lang | None = Form(default=None),
        image: UploadFile | None = File(default=None),
        patient: Patient = Depends(current_patient),
        s: Services = Depends(svc),
    ) -> StreamingResponse:
        text = (text or "").strip() or None
        if text is None and image is None:
            raise HTTPException(422, "text_or_image_required")
        if text is not None and len(text) > MAX_TEXT:
            raise HTTPException(422, "text_too_long")
        within_usage(s, patient, request, text)
        clean = None
        if image is not None:
            raw = await image.read(s.settings.max_image_bytes + 1)
            try:
                clean = sanitise(raw, s.settings.max_image_bytes, s.settings.max_image_side)
            except ImageRejected as exc:
                raise HTTPException(413 if exc.code == "image_too_large" else 422, exc.code) from None
        try:
            patient = replace(patient, state=await s.insights.effective_state(patient))
        except NotSupported:
            pass
        return StreamingResponse(_sse(s.flow.stream(patient, lang or patient.language, text, clean)),
                                 media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/v1/meal-checks")
    async def list_meal_checks(limit: int = Query(default=30, ge=1, le=100), patient: Patient = Depends(current_patient),
                               s: Services = Depends(svc)) -> dict:
        records = await s.store.list_meal_checks(patient.id, limit)
        return {"items": [r.public() for r in records]}

    @app.get("/v1/meal-checks/{meal_check_id}")
    async def get_meal_check(meal_check_id: uuid.UUID, patient: Patient = Depends(current_patient),
                             s: Services = Depends(svc)) -> dict:
        record = await s.store.get_meal_check(patient.id, str(meal_check_id))
        if record is None:
            raise HTTPException(404, "not_found")
        return record.public()

    @app.get("/v1/ingredients")
    async def ingredient_catalogue(_: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        """The ingredients and cooking methods HappyGut knows, for confirming a dish it has no recipe for."""
        return estimates.catalogue(s.flow.table) if s.flow.table is not None else {"ingredients": [], "preparations": []}

    @app.post("/v1/meal-checks/{meal_check_id}/ingredients")
    async def confirm_ingredients(meal_check_id: uuid.UUID, body: estimates.Confirmation, request: Request,
                                  patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        """The person confirmed what is in a dish we have no recipe for: judge the saved meal again with it."""
        record = await s.store.get_meal_check(patient.id, str(meal_check_id))
        if record is None:
            raise HTTPException(404, "not_found")
        within_usage(s, patient, request, None)
        try:
            patient = replace(patient, state=await s.insights.effective_state(patient))
        except NotSupported:
            pass
        try:
            return await s.flow.confirm(patient, record, body.lang or patient.language, body)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/v1/meal-checks/{meal_check_id}/feedback", status_code=201)
    async def feedback(meal_check_id: uuid.UUID, body: Feedback, patient: Patient = Depends(current_patient),
                       s: Services = Depends(svc)) -> dict:
        if not await s.store.save_feedback(patient.id, str(meal_check_id), body.answer):
            raise HTTPException(404, "not_found")
        return {"status": "saved"}

    @app.post("/v1/meal-checks/{meal_check_id}/diary", status_code=201)
    async def add_to_diary(meal_check_id: uuid.UUID, body: DiaryAddIn, patient: Patient = Depends(current_patient),
                           s: Services = Depends(svc)) -> dict:
        """Put a checked meal's dishes in that day's diary at the time the person chose (nothing is added on its own)."""
        record = await s.store.get_meal_check(patient.id, str(meal_check_id))
        if record is None:
            raise HTTPException(404, "not_found")
        today = s.insights.today()
        day = body.day or today
        if day > today:
            raise HTTPException(422, "future_date")
        if (today - day).days > DIARY_EDIT_DAYS:
            raise HTTPException(422, "too_late_to_edit")
        entry = await s.store.get_diary(patient.id, day)
        already = [f for f in [*(entry.foods if entry else []), *await s.store.pending_foods(patient.id, day)]
                   if f.meal_check_id == record.id]
        if already:
            return {"day": day.isoformat(), "added": 0, "already": True}
        foods = []
        for dish in record.dishes:
            en, bn = s.knowledge.names(dish["dish_id"]) if dish.get("dish_id") else (dish["name"][:80], None)
            portion = {"medium": "normal"}.get(dish.get("portion"), dish.get("portion"))
            foods.append(DiaryFood(name=en, name_bn=bn, dish_id=dish.get("dish_id"), time=body.time,
                                   source="meal_check", meal_check_id=record.id,
                                   portion=portion if portion in PORTION_FACTOR else None))
        if entry is not None:
            # The day's diary is already saved: foods don't change its index, so append them directly.
            if len(entry.foods) + len(foods) > 40:
                raise HTTPException(422, "too_many_foods")
            await s.store.save_diary(patient.id, entry.model_copy(update={"foods": [*entry.foods, *foods]}))
        else:
            await s.store.add_pending_foods(patient.id, day, foods)
        return {"day": day.isoformat(), "added": len(foods), "already": False}

    # ------------------------------------------------------------ nightly diary

    async def prefill(patient: Patient, day: date, s: Services, existing_ids: set[str]) -> list[dict]:
        """Foods added from meal checks that the saved diary doesn't hold yet (the person chose to add them)."""
        return [f.model_dump(mode="json") for f in await s.store.pending_foods(patient.id, day) if f.id not in existing_ids]

    def check_day(day: date, s: Services) -> date:
        today = s.insights.today()
        if day > today:
            raise HTTPException(422, "future_date")
        return today

    @app.get("/v1/diary/days")
    async def diary_days(limit: int = Query(default=180, ge=1, le=366), patient: Patient = Depends(current_patient),
                         s: Services = Depends(svc)) -> dict:
        return {"days": await s.insights.days(patient, limit), "today": s.insights.today().isoformat(),
                "is_synthetic": patient.is_synthetic}

    @app.get("/v1/diary/{day}")
    async def get_diary(day: date, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        today = check_day(day, s)
        entry = await s.store.get_diary(patient.id, day)
        used = {f.id for f in entry.foods} if entry else set()
        recent = [e for e in await s.store.list_diary(patient.id) if e.day < day][-14:]
        scores = sorted(e.index.score for e in recent)
        bedtimes = [e.sleep.bedtime for e in recent if e.sleep.bedtime]
        return {
            "date": day.isoformat(), "today": today.isoformat(),
            "editable": (today - day).days <= DIARY_EDIT_DAYS,
            "entry": entry.model_dump(mode="json") if entry else None,
            "prefill": await prefill(patient, day, s, used),
            "usual": {"index": scores[len(scores) // 2] if scores else None,
                      "bedtime": usual_bedtime(bedtimes),
                      "medication": "taken" if any(e.medication != "na" for e in recent) else "na",
                      "foods": usual_foods(recent)},
            "tags": [p.model_dump(mode="json") for p in await s.store.list_stress_periods(patient.id) if p.start <= day <= p.end],
            "doses": await dose_summary(patient, day, s),
        }

    @app.put("/v1/diary/{day}")
    async def save_diary(day: date, body: DiarySaveIn, lang: Lang | None = None, patient: Patient = Depends(current_patient),
                         s: Services = Depends(svc)) -> dict:
        today = check_day(day, s)
        if (today - day).days > DIARY_EDIT_DAYS:
            raise HTTPException(422, "too_late_to_edit")
        language = lang or patient.language
        earlier = [e for e in await s.store.list_diary(patient.id) if e.day < day]
        bedtimes = [e.sleep.bedtime for e in earlier if e.sleep.bedtime]
        # Red flags are judged on the raw answers and notes; notes are stored scrubbed.
        entry = build_entry(body, day, patient.diagnosis, s.insights.now(), today, bedtimes, patient.is_synthetic,
                            s.scrubber.scrub(body.notes).text if body.notes else "")
        await s.store.save_diary(patient.id, entry)
        # Waiting meals the form showed: what the person kept is in the entry. Any other keeps waiting.
        shown = body.shown_pending if body.shown_pending is not None else [f.id for f in entry.foods]
        await s.store.clear_pending_foods(patient.id, day, shown)
        out: dict = {"entry": entry.model_dump(mode="json"), "red_flag": None, "comparison": None}
        if entry.red_flags:
            # Stop here: no diet or lifestyle feedback, escalate (spec 003 FR-006).
            await s.store.save_red_flag(patient.id, entry.red_flags)
            out["red_flag"] = i18n.red_flag(language, entry.red_flags)
            return out
        recent = sorted(e.index.score for e in earlier[-14:])
        if len(recent) >= 3:
            usual = recent[len(recent) // 2]
            out["comparison"] = {"usual": usual, "delta": entry.index.score - usual, "days": len(recent)}
        return out

    # ------------------------------------------------------------ stressful periods

    @app.get("/v1/stress-periods")
    async def list_stress_periods(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return {"items": [p.model_dump(mode="json") for p in await s.store.list_stress_periods(patient.id)]}

    @app.post("/v1/stress-periods", status_code=201)
    async def add_stress_period(body: StressPeriodIn, patient: Patient = Depends(current_patient),
                                s: Services = Depends(svc)) -> dict:
        if body.end < body.start or (body.end - body.start).days > 120:
            raise HTTPException(422, "bad_date_range")
        period = StressPeriodOut(id=uuid.uuid4().hex[:12], **body.model_dump())
        await s.store.add_stress_period(patient.id, period)
        return period.model_dump(mode="json")

    @app.delete("/v1/stress-periods/{period_id}", status_code=204)
    async def delete_stress_period(period_id: str, patient: Patient = Depends(current_patient),
                                   s: Services = Depends(svc)) -> None:
        if not await s.store.delete_stress_period(patient.id, period_id):
            raise HTTPException(404, "not_found")

    # ------------------------------------------------------------ insights

    @app.get("/v1/insights/patterns")
    async def patterns(scope: str = "all", patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        if scope not in SCOPES:
            raise HTTPException(422, "bad_scope")
        return await s.insights.patterns(patient, scope)

    @app.get("/v1/insights/story")
    async def story(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await s.insights.story(patient)

    @app.get("/v1/insights/day/{day}")
    async def why_day(day: date, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        if day > s.insights.today():
            raise HTTPException(422, "future_date")
        return await s.insights.explain(patient, day)

    @app.get("/v1/insights/food-test")
    async def food_test(factor: str | None = Query(default=None, pattern=r"^food:[a-z_]+$"),
                        patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await s.insights.food_test(patient, factor)

    @app.get("/v1/insights/periods")
    async def periods(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await s.insights.periods(patient)

    @app.post("/v1/insights/periods/decision")
    async def period_decision(body: PeriodDecision, patient: Patient = Depends(current_patient),
                              s: Services = Depends(svc)) -> dict:
        current = await s.insights.periods(patient)
        if not any(p["kind"] == "flare" and p["start"] == body.start.isoformat() for p in current["periods"]):
            raise HTTPException(404, "no_such_period")
        decisions = await s.store.period_decisions(patient.id)
        if body.decision == "confirm":
            decisions.confirmed.add(body.start)
        else:  # the user's answer wins, and the same period isn't proposed again
            decisions.confirmed.discard(body.start)
            decisions.rejected.add(body.start)
        await s.store.save_period_decisions(patient.id, decisions)
        return await s.insights.periods(patient)

    @app.post("/v1/insights/periods/manual", status_code=201)
    async def manual_flare(body: ManualFlareIn, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        today = s.insights.today()
        if body.start > today or (body.end is not None and (body.end < body.start or body.end > today)):
            raise HTTPException(422, "bad_date_range")
        decisions = await s.store.period_decisions(patient.id)
        decisions.manual.append(ManualFlare(body.start, body.end))
        await s.store.save_period_decisions(patient.id, decisions)
        return await s.insights.periods(patient)

    # ------------------------------------------------------------ medicines and tests (reminders and logging only)

    async def dose_summary(patient: Patient, day: date, s: Services) -> dict | None:
        """How many of the day's scheduled doses the patient ticked, for the diary's dose question."""
        try:
            doses = doses_for(await s.store.list_medications(patient.id), day, await s.store.doses_taken(patient.id, day))
        except NotSupported:
            return None
        return {"due": len(doses), "taken": sum(d["taken"] for d in doses)} if doses else None

    async def medications_payload(patient: Patient, s: Services, day: date | None = None) -> dict:
        today = s.insights.today()
        day = day or today
        meds = await s.store.list_medications(patient.id)
        return {
            "items": [m.model_dump(mode="json") for m in meds],
            "today": today.isoformat(),
            "day": {"date": day.isoformat(), "doses": doses_for(meds, day, await s.store.doses_taken(patient.id, day))},
        }

    @app.get("/v1/medications")
    async def medications(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await medications_payload(patient, s)

    @app.post("/v1/medications", status_code=201)
    async def add_medication(body: MedicationIn, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        if len(await s.store.list_medications(patient.id)) >= MAX_MEDICATIONS:
            raise HTTPException(422, "too_many")
        med = MedicationOut(id=uuid.uuid4().hex[:12], **body.model_dump())
        await s.store.save_medication(patient.id, med)
        return med.model_dump(mode="json")

    @app.put("/v1/medications/{medication_id}")
    async def edit_medication(medication_id: str, body: MedicationIn, patient: Patient = Depends(current_patient),
                              s: Services = Depends(svc)) -> dict:
        if not any(m.id == medication_id for m in await s.store.list_medications(patient.id)):
            raise HTTPException(404, "not_found")
        med = MedicationOut(id=medication_id, **body.model_dump())
        await s.store.save_medication(patient.id, med)
        return med.model_dump(mode="json")

    @app.delete("/v1/medications/{medication_id}", status_code=204)
    async def delete_medication(medication_id: str, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> None:
        if not await s.store.delete_medication(patient.id, medication_id):
            raise HTTPException(404, "not_found")

    @app.put("/v1/doses/{day}")
    async def mark_dose(day: date, body: DoseIn, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        today = check_day(day, s)
        if (today - day).days > DIARY_EDIT_DAYS:
            raise HTTPException(422, "too_old")
        meds = await s.store.list_medications(patient.id)
        if not any(d["medication_id"] == body.medication_id and d["time"] == body.time for d in doses_for(meds, day, set())):
            raise HTTPException(404, "no_such_dose")
        await s.store.set_dose(patient.id, day, body.medication_id, body.time, body.taken)
        return await medications_payload(patient, s, day)

    @app.get("/v1/appointments")
    async def appointments(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return {"items": [a.model_dump(mode="json") for a in await s.store.list_appointments(patient.id)],
                "today": s.insights.today().isoformat()}

    @app.post("/v1/appointments", status_code=201)
    async def add_appointment(body: AppointmentIn, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        today = s.insights.today()
        if not -365 <= (body.date - today).days <= APPOINTMENT_HORIZON_DAYS:
            raise HTTPException(422, "bad_date")
        if len(await s.store.list_appointments(patient.id)) >= MAX_APPOINTMENTS:
            raise HTTPException(422, "too_many")
        item = AppointmentOut(id=uuid.uuid4().hex[:12], **body.model_dump())
        await s.store.add_appointment(patient.id, item)
        return item.model_dump(mode="json")

    @app.delete("/v1/appointments/{appointment_id}", status_code=204)
    async def delete_appointment(appointment_id: str, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> None:
        if not await s.store.delete_appointment(patient.id, appointment_id):
            raise HTTPException(404, "not_found")

    # ------------------------------------------------------------ weight

    @app.get("/v1/weights")
    async def weights(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await s.insights.weight(patient)

    @app.put("/v1/weights/{day}")
    async def save_weight(day: date, body: WeightIn, patient: Patient = Depends(current_patient),
                          s: Services = Depends(svc)) -> dict:
        today = check_day(day, s)
        if (today - day).days > WEIGHT_BACKFILL_DAYS:
            raise HTTPException(422, "too_old")
        await s.store.save_weight(patient.id, day, round(body.kg, 1))
        return await s.insights.weight(patient)

    @app.delete("/v1/weights/{day}", status_code=204)
    async def delete_weight(day: date, patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> None:
        if not await s.store.delete_weight(patient.id, day):
            raise HTTPException(404, "not_found")

    # ------------------------------------------------------------ scheduled jobs (n8n)

    def job_auth(authorization: str | None = Header(default=None), s: Services = Depends(svc)) -> Services:
        if not s.settings.jobs_token:
            raise HTTPException(404, "jobs_disabled")
        if not jobs.authorised(authorization, s.settings.jobs_token):
            raise HTTPException(401, "invalid_job_token")
        return s

    @app.post("/v1/jobs/nightly")
    async def job_nightly(s: Services = Depends(job_auth)) -> dict:
        return await jobs.nightly(s.store, s.insights)

    @app.post("/v1/jobs/selfcheck")
    async def job_selfcheck(s: Services = Depends(job_auth)) -> dict:
        if not isinstance(s.knowledge, MemoryKnowledge):
            raise HTTPException(501, "selfcheck_needs_seed_knowledge")
        return jobs.selfcheck(s.knowledge)

    @app.get("/v1/jobs/unknown-dishes")
    async def job_unknown_dishes(s: Services = Depends(job_auth)) -> dict:
        return await jobs.unknown_dishes(s.store)

    @app.get("/v1/insights/flare-risk")
    async def risk(patient: Patient = Depends(current_patient), s: Services = Depends(svc)) -> dict:
        return await s.insights.flare_risk(patient)

    @app.get("/v1/reports/previsit")
    async def previsit(days: int = Query(default=90, ge=14, le=180), patient: Patient = Depends(current_patient),
                       s: Services = Depends(svc)) -> dict:
        return await s.insights.report(patient, days)

    # ------------------------------------------------------------ live /docs page

    started_at = docs.now_utc()

    def docs_admin(authorization: str | None = Header(default=None), s: Services = Depends(svc)) -> Services:
        if not s.docs_admin.enabled:
            raise HTTPException(404, "docs_admin_disabled")
        if not s.docs_admin.check(authorization):
            raise HTTPException(401, "invalid_admin_token")
        return s

    async def live(s: Services) -> dict:
        now = docs.now_utc()
        card = docs.flare_model_card()
        models = s.models or {"perception": True, "explanation": True}
        index = docs.passage_index(s.flow.passages)
        routes = s.router.describe() if s.router else None
        assistant_models = bool(s.assistant and getattr(s.assistant, "models", None))
        return {
            "served_at": now.isoformat(), "started_at": started_at.isoformat(),
            "uptime_s": int((now - started_at).total_seconds()),
            "version": __version__, "engine_version": DEFAULT_CONFIG.version, "timezone": s.settings.timezone,
            "knowledge": {**s.knowledge.counts(), "reviewed_only": s.knowledge.reviewed_only},
            "models": models, "model_names": s.model_names or {}, "tracing": tracing.enabled(),
            "storage": type(s.store).__name__, "demo_mode": s.demo is not None,
            "accounts": [{"email": p.email, "role": p.role} for p in PERSONAS] if s.accounts else [],
            "usage": await s.store.usage(), "flare_model": card,
            "features": docs.features(models, tracing.enabled(), bool(s.settings.jobs_token), card is not None,
                                      routed=bool(routes), passages=index is not None, assistant_models=assistant_models,
                                      screen=s.flow.screener is not None, cache=s.flow.cache is not None,
                                      postgres=getattr(s.store, "persistent", False),
                                      estimates=s.flow.table is not None),
            "endpoints": docs.endpoints(app.routes),
            "routes": routes, "passage_index": index,
            "explanation_cache": s.flow.cache.stats() if s.flow.cache else None,
        }

    @app.get("/v1/docs/status")
    async def docs_status(s: Services = Depends(svc)) -> dict:
        available, reason = s.docs_state.status(docs.now_utc())
        return {"available": available, "reason": reason, **s.docs_state.window(), "admin": s.docs_admin.enabled}

    @app.get("/v1/docs")
    async def docs_page(authorization: str | None = Header(default=None), s: Services = Depends(svc)) -> dict:
        available, reason = s.docs_state.status(docs.now_utc())
        preview = s.docs_admin.check(authorization)
        if not available and not preview:
            raise HTTPException(403, "docs_unavailable")
        return {"available": available, "reason": reason, "preview": preview and not available, **s.docs_state.window(),
                **s.docs_state.content(), "live": await live(s)}

    @app.post("/v1/docs/admin/login")
    async def docs_login(body: docs.LoginIn, request: Request, s: Services = Depends(svc)) -> dict:
        if not s.docs_admin.enabled:
            raise HTTPException(404, "docs_admin_disabled")
        ip = client_ip(request)
        if s.docs_admin.locked(ip):
            raise HTTPException(429, "too_many_attempts")
        token = s.docs_admin.login(body.password, ip)
        if token is None:
            raise HTTPException(401, "invalid_credentials")
        return {"token": token, "expires_in": docs.ADMIN_TTL_S}

    @app.get("/v1/docs/admin")
    async def docs_admin_state(s: Services = Depends(docs_admin)) -> dict:
        available, reason = s.docs_state.status(docs.now_utc())
        return {"available": available, "reason": reason, **s.docs_state.export()}

    @app.put("/v1/docs/admin/settings")
    async def docs_settings(body: docs.DocsSettingsIn, s: Services = Depends(docs_admin)) -> dict:
        state = s.docs_state
        state.visible, state.starts_at, state.ends_at = body.visible, body.starts_at, body.ends_at
        state.record(f"visibility {'on' if body.visible else 'off'}, window {docs._iso(body.starts_at)} → {docs._iso(body.ends_at)}",
                     docs.now_utc())
        return await docs_admin_state(s)

    @app.put("/v1/docs/admin/sections/{section_id}")
    async def docs_section(section_id: str, body: docs.SectionIn, s: Services = Depends(docs_admin)) -> dict:
        if section_id not in docs.SECTION_IDS:
            raise HTTPException(404, "unknown_section")
        s.docs_state.sections[section_id] = {"en": body.en.strip(), "bn": body.bn.strip()}
        s.docs_state.record(f"text of '{section_id}' replaced", docs.now_utc())
        return await docs_admin_state(s)

    @app.delete("/v1/docs/admin/sections/{section_id}")
    async def docs_section_reset(section_id: str, s: Services = Depends(docs_admin)) -> dict:
        if s.docs_state.sections.pop(section_id, None) is None:
            raise HTTPException(404, "not_found")
        s.docs_state.record(f"text of '{section_id}' back to the default", docs.now_utc())
        return await docs_admin_state(s)

    @app.put("/v1/docs/admin/order")
    async def docs_order(body: docs.OrderIn, s: Services = Depends(docs_admin)) -> dict:
        s.docs_state.pitch_order, s.docs_state.tech_order = list(body.pitch), list(body.tech)
        s.docs_state.record("section order changed", docs.now_utc())
        return await docs_admin_state(s)

    @app.put("/v1/docs/admin/team")
    async def docs_team(body: docs.TeamIn, s: Services = Depends(docs_admin)) -> dict:
        s.docs_state.team_name = body.team_name.strip() or docs.TEAM_NAME
        s.docs_state.team = [m.model_dump() for m in body.members]
        s.docs_state.record(f"team updated ({len(body.members)} members)", docs.now_utc())
        return await docs_admin_state(s)

    return app


def _format(event: Event) -> str:
    return f"event: {event.name}\ndata: {json.dumps(event.data, ensure_ascii=False)}\n\n"


async def _sse(events: AsyncIterator[Event]) -> AsyncIterator[str]:
    try:
        async for event in events:
            yield _format(event)
    except Exception:  # never leak internals to the client; the flow already saved what it could
        log.exception("meal check failed")
        yield _format(Event("error", {"code": "internal_error"}))


def app() -> FastAPI:  # uvicorn --factory happygut_api.main:app
    return create_app()

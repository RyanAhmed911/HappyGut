"""The nightly diary (spec 003): request / response models and the rules that turn answers
into the clinical index, sleep facts and red flags."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from happygut_engine import DiaryItems, Diagnosis, check_red_flags, index_for, is_late_night, sleep_hours

TimeOfDay = Literal["morning", "noon", "afternoon", "evening", "night"]
Reaction = Literal["stomach_ache", "bloating", "urgency", "nausea"]
Portion = Literal["small", "normal", "large"]
# How a portion scales the dish's components in the day's total (the Pattern Finder's dose).
PORTION_FACTOR: dict[str, float] = {"small": 0.6, "normal": 1.0, "large": 1.5}
PeriodType = Literal["exam", "work", "family", "fasting", "travel", "menstruation", "other"]
CLOCK = r"^([01]\d|2[0-3]):[0-5]\d$"


def time_of_day_for(hour: int) -> TimeOfDay:
    """The diary's meal slot for a clock hour (the Pattern Finder groups foods by slot)."""
    if hour < 5 or hour >= 22:
        return "night"
    return "morning" if hour < 11 else "noon" if hour < 15 else "afternoon" if hour < 18 else "evening"


class DiaryFood(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12], max_length=40)
    name: str = Field(min_length=1, max_length=80)
    name_bn: str | None = Field(default=None, max_length=80)
    dish_id: str | None = Field(default=None, max_length=80)
    time_of_day: TimeOfDay = "noon"
    time: str | None = Field(default=None, pattern=CLOCK)  # when it was eaten (HH:MM); sets time_of_day
    source: Literal["meal_check", "diary"] = "diary"
    meal_check_id: str | None = None
    reactions: list[Reaction] = Field(default_factory=list, max_length=4)
    portion: Portion | None = None  # None = not given (counted as normal)

    @model_validator(mode="after")
    def _slot_from_time(self) -> "DiaryFood":
        if self.time:
            self.time_of_day = time_of_day_for(int(self.time[:2]))
        return self


class DiaryAddIn(BaseModel):
    """Add a meal check's dishes to a day's diary at a chosen time."""

    time: str = Field(pattern=CLOCK)
    day: date | None = None  # default: today


class Stool(BaseModel):
    count: int = Field(default=1, ge=0, le=30)
    night_count: int = Field(default=0, ge=0, le=30)
    bristol: int | None = Field(default=None, ge=1, le=7)
    blood: Literal["none", "streaks", "a_lot"] = "none"
    mucus: bool = False
    urgency: Literal["none", "hurry", "immediately", "incontinence"] = "none"


class Sleep(BaseModel):
    bedtime: str | None = Field(default=None, pattern=CLOCK)
    wake_time: str | None = Field(default=None, pattern=CLOCK)
    quality: Literal["good", "ok", "poor"] | None = None


class WarningSigns(BaseModel):
    fever: bool = False
    vomiting: bool = False
    no_stool_or_gas: bool = False
    dizzy_or_little_urine: bool = False


class DiaryIn(BaseModel):
    foods: list[DiaryFood] = Field(default_factory=list, max_length=40)
    stool: Stool = Field(default_factory=Stool)
    pain: int = Field(default=0, ge=0, le=3)
    wellbeing: int = Field(default=0, ge=0, le=4)
    medication: Literal["taken", "missed", "na"] = "na"
    notes: str = Field(default="", max_length=500)
    sleep: Sleep = Field(default_factory=Sleep)
    stress: int | None = Field(default=None, ge=0, le=4)
    signs: WarningSigns = Field(default_factory=WarningSigns)


class DiarySaveIn(DiaryIn):
    """What the diary form sends. ``shown_pending``: ids of the meals waiting from checks that the form had on screen.
    Only those stop waiting on a save, so a meal added while the form was open isn't lost. An older app that doesn't
    send it clears only the waiting meals it saved."""

    shown_pending: list[str] | None = Field(default=None, max_length=200, exclude=True)


class IndexOut(BaseModel):
    name: str
    score: int
    parts: dict[str, int]


class DiaryEntry(DiaryIn):
    """A stored diary day, with everything computed from the answers."""

    day: date
    completed_at: datetime
    completed_late: bool = False
    index: IndexOut
    sleep_hours: float | None = None
    late_night: bool | None = None
    red_flags: list[str] = Field(default_factory=list)
    is_synthetic: bool = False


class StressPeriodIn(BaseModel):
    type: PeriodType
    name: str = Field(min_length=1, max_length=60)
    start: date
    end: date


class StressPeriodOut(StressPeriodIn):
    id: str


def items_of(entry: DiaryIn) -> DiaryItems:
    stool = entry.stool
    return DiaryItems(
        stools=stool.count, night_stools=min(stool.night_count, stool.count), bristol=stool.bristol,
        blood=stool.blood, urgency=stool.urgency, pain=entry.pain, wellbeing=entry.wellbeing,
    )


def diary_red_flags(entry: DiaryIn) -> list[str]:
    """Structured answers first, then the same text sentinel as the meal check on the notes."""
    flags: list[str] = []
    if entry.stool.blood == "a_lot":
        flags.append("heavy_bleeding")
    if entry.signs.fever and entry.pain >= 1:
        flags.append("fever_with_abdominal_pain")
    if entry.signs.no_stool_or_gas and (entry.signs.vomiting or entry.pain >= 2):
        flags.append("possible_obstruction")
    if entry.signs.dizzy_or_little_urine:
        flags.append("severe_dehydration")
    for category in check_red_flags(entry.notes).categories:
        if category not in flags:
            flags.append(category)
    return flags


def build_entry(
    data: DiaryIn, day: date, diagnosis: Diagnosis, now: datetime, today: date,
    previous_bedtimes: list[str], is_synthetic: bool, scrubbed_notes: str,
) -> DiaryEntry:
    score = index_for(diagnosis, items_of(data))
    hours = late = None
    if data.sleep.bedtime:
        late = is_late_night(data.sleep.bedtime, previous_bedtimes)
        if data.sleep.wake_time:
            hours = sleep_hours(data.sleep.bedtime, data.sleep.wake_time)
    payload = data.model_dump()
    payload["notes"] = scrubbed_notes
    return DiaryEntry(
        **payload, day=day, completed_at=now, completed_late=day < today,
        index=IndexOut(name=score.name, score=score.score, parts=score.parts),
        sleep_hours=hours, late_night=late, red_flags=diary_red_flags(data), is_synthetic=is_synthetic,
    )


USUAL_FOOD_MIN_DAYS = 4  # a food logged on at least this many of the recent days is offered as a one-tap "usual"
USUAL_FOODS_SHOWN = 6


def usual_foods(entries: list["DiaryEntry"]) -> list[dict]:
    """Foods the person logs again and again (e.g. daily tea), most frequent first, each with its
    most common time. The diary offers them as one-tap additions so a habit isn't forgotten."""
    seen: dict[str, dict] = {}
    for entry in entries:
        counted: set[str] = set()
        for food in entry.foods:
            key = food.dish_id or food.name.strip().lower()
            if key in counted:
                continue
            counted.add(key)
            item = seen.setdefault(key, {"name": food.name, "name_bn": food.name_bn, "dish_id": food.dish_id, "days": 0, "times": {}})
            item["days"] += 1
            slot = (food.time_of_day, food.time)
            item["times"][slot] = item["times"].get(slot, 0) + 1
    usual = sorted((v for v in seen.values() if v["days"] >= USUAL_FOOD_MIN_DAYS), key=lambda v: (-v["days"], v["name"]))
    out = []
    for item in usual[:USUAL_FOODS_SHOWN]:
        (time_of_day, time), _ = max(item["times"].items(), key=lambda kv: kv[1])
        out.append({"name": item["name"], "name_bn": item["name_bn"], "dish_id": item["dish_id"], "days": item["days"],
                    "time_of_day": time_of_day, "time": time})
    return out

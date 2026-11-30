"""Structured prescription schema (domain models)."""
from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, Field

Food = Literal["before", "after", "with", "any", "unspecified"]
Severity = Literal["red", "amber"]
SLOTS = ("morning", "afternoon", "evening", "night")


class Vitals(BaseModel):
    bp_systolic: int | None = None
    bp_diastolic: int | None = None
    pulse: int | None = None
    temp: float | None = None
    spo2: int | None = None
    weight: float | None = None

    def is_empty(self) -> bool:
        return all(v is None for v in self.model_dump().values())


class Schedule(BaseModel):
    morning: int = 0
    afternoon: int = 0
    evening: int = 0
    night: int = 0

    def total(self) -> int:
        return self.morning + self.afternoon + self.evening + self.night

    def grid(self) -> list[int]:
        return [self.morning, self.afternoon, self.evening, self.night]

    def as_text(self) -> str:
        return "-".join(str(x) for x in self.grid())


class Medicine(BaseModel):
    raw_text: str = ""
    name_as_spoken: str
    catalog_id: str | None = None
    strength: str | None = None
    form: str | None = None
    dose_quantity: str = "1"
    schedule: Schedule = Field(default_factory=Schedule)
    as_needed: bool = False
    max_per_day: int | None = None
    food: Food = "unspecified"
    duration_days: int | None = None
    route: str | None = None
    # Set by the normaliser when "OD" had no time of day and morning was assumed.
    schedule_assumed: bool = False


class AdviceItem(BaseModel):
    raw_text: str
    library_key: str | None = None
    # For advice with no library key: the doctor chooses to omit it or print it in English.
    patient_copy: Literal["auto", "omit", "english"] = "auto"


class FollowUp(BaseModel):
    in_days: int | None = None
    date: dt.date | None = None
    raw_text: str = ""


class Prescription(BaseModel):
    vitals: Vitals = Field(default_factory=Vitals)
    diagnosis: str | None = None
    medicines: list[Medicine] = Field(default_factory=list)
    advice: list[AdviceItem] = Field(default_factory=list)
    follow_up: FollowUp | None = None


class Flag(BaseModel):
    id: str
    severity: Severity
    field: str
    message: str
    suggestions: list[dict[str, Any]] = Field(default_factory=list)


class IntakeFields(BaseModel):
    token: str | None = None
    patient_name: str | None = None
    patient_age: int | None = None
    patient_sex: Literal["male", "female", "other"] | None = None

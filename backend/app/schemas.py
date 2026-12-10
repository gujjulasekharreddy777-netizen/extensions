from typing import Optional
from pydantic import BaseModel, Field, field_validator

class ItemCreate(BaseModel):
    kind: str = Field(description="lost|found")
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    category: str = "other"
    brand: str = ""
    color: str = ""
    material: str = ""
    distinctive_marks: str = ""
    secret_details: list[str] = []   # "details only the owner would know"
    location_name: str = ""
    lat: float = 28.6139
    lng: float = 77.2090
    occurred_at: Optional[str] = None  # ISO time lost/found
    storage_location: str = ""
    reporter_name: str = ""
    reporter_email: str = ""
    reporter_phone: str = ""
    consent: bool = False
    image_url: str = ""
    image_note: str = ""

    @field_validator("kind")
    @classmethod
    def check_kind(cls, v):
        if v not in ("lost", "found"): raise ValueError("kind must be lost|found")
        return v
    @field_validator("reporter_email")
    @classmethod
    def check_email(cls, v):
        if v and "@" not in v: raise ValueError("invalid email")
        return v
    @field_validator("lat", "lng")
    @classmethod
    def check_geo(cls, v):
        return float(v)

class StatusUpdate(BaseModel):
    status: str

# ---- Agent I/O schemas ----
class VisionOut(BaseModel):
    category: str = "other"; brand: str = ""; color: str = ""; material: str = ""
    distinctive_marks: str = ""; visible_text_redacted: bool = False
    condition: str = "unknown"; embedding: list[float] = []; source: str = "mock"

class MatchOut(BaseModel):
    found_id: str; score: float; explanation: str; breakdown: dict

class VerificationStart(BaseModel):
    match_id: str; claimant_name: str = ""; claimant_email: str = ""

class VerificationAnswer(BaseModel):
    answers: list[str] = []

class ScheduleHandover(BaseModel):
    pickup_point: str = "Main Security Desk"
    slot: str = "Today 4–6 PM"

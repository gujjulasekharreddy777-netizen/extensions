import json, uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Float, Integer, DateTime, JSON, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()

# DB engine/session (SQLite MVP; DATABASE_URL can point to Postgres in prod)
import os as _os
from sqlalchemy import create_engine as _create_engine
from sqlalchemy.orm import sessionmaker as _sessionmaker
from .config import DATABASE_URL as _DB_URL
engine = _create_engine(_DB_URL, connect_args={"check_same_thread": False} if _DB_URL.startswith("sqlite") else {})
SessionLocal = _sessionmaker(autocommit=False, autoflush=False, bind=engine)

def new_id(prefix=""):
    return prefix + uuid.uuid4().hex[:12]

def now():
    return datetime.now(timezone.utc)

class Item(Base):
    __tablename__ = "items"
    id = Column(String, primary_key=True, default=lambda: new_id("itm_"))
    kind = Column(String, nullable=False, index=True)  # lost | found
    title = Column(String, nullable=False)
    description = Column(Text, default="")
    category = Column(String, default="other", index=True)
    brand = Column(String, default="")
    color = Column(String, default="")
    material = Column(String, default="")
    distinctive_marks = Column(Text, default="")  # public-safe marks
    secret_details = Column(JSON, default=list)   # owner-only answers — NEVER serialized publicly
    location_name = Column(String, default="")
    lat = Column(Float, default=28.6139)
    lng = Column(Float, default=77.2090)
    storage_location = Column(String, default="")  # found items: where kept now
    reporter_name = Column(String, default="")
    reporter_email = Column(String, default="", index=True)
    reporter_phone = Column(String, default="")
    consent = Column(Integer, default=0)
    image_url = Column(Text, default="")       # url or short data-url / emoji key
    image_note = Column(String, default="")    # e.g. emoji for placeholder rendering
    embedding = Column(JSON, default=list)
    attributes = Column(JSON, default=dict)
    status = Column(String, default="REPORTED", index=True)
    created_at = Column(DateTime(timezone=True), default=now, index=True)

    def public_dict(self, verified=False):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        d["created_at"] = self.created_at.isoformat() if self.created_at else None
        d.pop("secret_details", None)
        d.pop("embedding", None)
        if not verified:
            d["reporter_email"] = mask_email(self.reporter_email)
            d["reporter_phone"] = mask_phone(self.reporter_phone)
        return d

def mask_email(e):
    if not e or "@" not in e: return e or ""
    u, dom = e.split("@", 1)
    return (u[:2] + "***@" + dom) if len(u) > 2 else "***@" + dom

def mask_phone(p):
    if not p: return ""
    return "***" + p[-3:] if len(p) >= 3 else "***"

class Match(Base):
    __tablename__ = "matches"
    id = Column(String, primary_key=True, default=lambda: new_id("mat_"))
    lost_id = Column(String, ForeignKey("items.id"), index=True)
    found_id = Column(String, ForeignKey("items.id"), index=True)
    score = Column(Float, default=0)
    explanation = Column(Text, default="")
    breakdown = Column(JSON, default=dict)
    status = Column(String, default="MATCHED")
    created_at = Column(DateTime(timezone=True), default=now)

class Verification(Base):
    __tablename__ = "verifications"
    id = Column(String, primary_key=True, default=lambda: new_id("ver_"))
    match_id = Column(String, ForeignKey("matches.id"), index=True)
    claimant_name = Column(String, default="")
    claimant_email = Column(String, default="", index=True)
    questions = Column(JSON, default=list)  # [{id, text}]
    expected = Column(JSON, default=list)   # secret expected answers (server-only)
    answers = Column(JSON, default=list)
    score = Column(Float, default=0)
    verdict = Column(String, default="pending")  # verified | needs-review | rejected
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=now)

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(String, primary_key=True, default=lambda: new_id("not_"))
    recipient_email = Column(String, index=True)
    channel = Column(String, default="in-app")  # in-app | email
    subject = Column(String, default="")
    body = Column(Text, default="")
    is_read = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=now)

class AgentLog(Base):
    __tablename__ = "agent_logs"
    id = Column(String, primary_key=True, default=lambda: new_id("log_"))
    agent = Column(String, index=True)
    action = Column(String)
    detail = Column(Text, default="")
    item_id = Column(String, default="")
    match_id = Column(String, default="")
    created_at = Column(DateTime(timezone=True), default=now, index=True)

class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: new_id("usr_"))
    name = Column(String, default="")
    email = Column(String, unique=True, index=True)
    role = Column(String, default="student")  # student | security
    created_at = Column(DateTime(timezone=True), default=now)

class Handover(Base):
    __tablename__ = "handovers"
    id = Column(String, primary_key=True, default=lambda: new_id("han_"))
    match_id = Column(String, ForeignKey("matches.id"), index=True)
    pickup_point = Column(String, default="")
    slot = Column(String, default="")
    code = Column(String, index=True)
    status = Column(String, default="HANDOVER_SCHEDULED")
    created_at = Column(DateTime(timezone=True), default=now)

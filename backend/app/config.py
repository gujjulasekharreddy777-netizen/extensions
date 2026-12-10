import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'lostfound.db'}")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or "587")
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
# Generic campus centre (used for seed data + map default)
CAMPUS_LAT, CAMPUS_LNG = 28.6139, 77.2090
PICKUP_POINTS = ["Main Security Desk", "Central Library Help Desk", "Hostel Block A Warden Office", "Cafeteria Information Counter"]

import hashlib, math, re
from ..config import GEMINI_API_KEY
from ..schemas import VisionOut

KNOWN_BRANDS = ["dell","hp","lenovo","apple","samsung","oneplus","boat","sony","nike","adidas","casio","fossil","wildcraft","puma"]
KNOWN_COLORS = ["black","white","blue","red","green","silver","grey","gray","brown","pink","purple","yellow","orange"]
CATEGORIES = {
 "laptop": ["laptop","macbook","notebook computer"],
 "phone": ["phone","iphone","mobile","smartphone"],
 "wallet": ["wallet","purse"],
 "keys": ["key","keys"],
 "book": ["book","textbook","novel","notebook"],
 "earphones": ["earphone","earbuds","headphone","airpods"],
 "bottle": ["bottle","flask"],
 "id_card": ["id card","student id","identity card"],
 "bag": ["bag","backpack","tote"],
 "watch": ["watch"],
 "umbrella": ["umbrella"],
 "charger": ["charger","cable"],
 "glasses": ["glasses","spectacles"],
 "calculator": ["calculator"],
}
REDACT_PATTERNS = [r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b", r"\b[A-Z]{2,}\d{6,}\b", r"\b\d{10,}\b"]

def tokenize(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())

def embed_text(text, dim=64):
    """Deterministic hashing embedding — stand-in for CLIP/Gemini embeddings in mock mode."""
    vec = [0.0]*dim
    for tok in tokenize(text):
        h = int(hashlib.sha256(tok.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
        vec[(h >> 8) % dim] += 0.5
    n = math.sqrt(sum(x*x for x in vec)) or 1.0
    return [x/n for x in vec]

def cosine(a, b):
    if not a or not b: return 0.0
    n = min(len(a), len(b))
    return sum(a[i]*b[i] for i in range(n))

def redact(text):
    out, hit = text or "", False
    for pat in REDACT_PATTERNS:
        out2 = re.sub(pat, "[REDACTED]", out)
        hit = hit or (out2 != out); out = out2
    return out, hit

class VisionAgent:
    name = "VisionAgent"
    def analyze(self, title, description, image_url="", filename=""):
        src = "mock"
        attrs = self._mock_analyze(title, description, filename)
        if GEMINI_API_KEY:
            gem = self._gemini_analyze(title, description, image_url)
            if gem: attrs, src = gem, "gemini"
        text_for_embed = " ".join([title, description, attrs.get("brand",""), attrs.get("color",""),
                                   attrs.get("category",""), attrs.get("distinctive_marks","")])
        mark, red = redact(attrs.get("distinctive_marks","") + " " + (description or ""))
        if red: attrs["visible_text_redacted"] = True
        attrs["distinctive_marks"] = redact(attrs.get("distinctive_marks",""))[0]
        return VisionOut(**attrs, embedding=embed_text(text_for_embed), source=src)

    def _mock_analyze(self, title, description, filename=""):
        blob = f"{title} {description} {filename}".lower()
        cat = next((k for k, words in CATEGORIES.items() if any(w in blob for w in words)), "other")
        brand = next((b.title() for b in KNOWN_BRANDS if b in blob), "")
        color = next((c.title() for c in KNOWN_COLORS if c in blob), "")
        marks = ""
        for pat in [r"sticker[^\.,;]*", r"scratch[^\.,;]*", r"crack[^\.,;]*", r"engrav[^\.,;]*", r"photo[^\.,;]*", r"wallpaper[^\.,;]*"]:
            m = re.search(pat, blob)
            if m: marks = m.group(0).strip().title(); break
        return {"category": cat, "brand": brand, "color": color,
                "material": "", "distinctive_marks": marks,
                "visible_text_redacted": False, "condition": "good"}

    def _gemini_analyze(self, title, description, image_url):
        try:
            import httpx, json
            prompt = (f"Analyse this lost/found item photo context. Title:{title} Desc:{description}. "
                      "Return ONLY JSON with keys category,brand,color,material,distinctive_marks,condition. "
                      "Redact ID/card numbers. Categories: laptop,phone,wallet,keys,book,earphones,bottle,id_card,bag,watch,umbrella,charger,glasses,calculator,other.")
            r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}",
                           json={"contents":[{"parts":[{"text":prompt}]}]}, timeout=20)
            r.raise_for_status()
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(txt[txt.index("{"):txt.rindex("}")+1])
            return {k: str(data.get(k,"")) for k in ["category","brand","color","material","distinctive_marks","condition"]}
        except Exception:
            return None  # mock fallback — demo never breaks

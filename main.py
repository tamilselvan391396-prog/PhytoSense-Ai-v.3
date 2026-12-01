import os, json, base64, time
from typing import Any

import httpx
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

APP_NAME = "PhytoSense AI"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip()
DEEPSEEK_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/") + "/chat/completions"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

app = FastAPI(title=APP_NAME, version="2.0.0")
_requests: dict[str, list[float]] = {}
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv("ALLOWED_ORIGINS", "*").split(",") if x.strip()] or ["*"],
    allow_credentials=False, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["*"]
)

SYSTEM_PROMPT = """You are PhytoSense AI, a cautious plant disease screening assistant for farmers in Tamil Nadu and India.
Analyse the supplied plant photograph. This is a visual screening, NOT a laboratory diagnosis.
Return ONLY valid JSON with exactly these keys:
{
 "status":"...", "crop":"...", "diagnosis":"...", "disease_type":"fungal|bacterial|viral|pest|physiological|unknown",
 "confidence":0.0, "confidence_note":"...", "summary":"...",
 "visual_evidence":["..."], "possible_causes":["..."],
 "remedies":["..."], "traditional_tamil_practices":["..."],
 "traditional_medicine_note":"...", "prevention":["..."],
 "location_advice":["..."], "follow_up_checks":["..."],
 "needs_expert":true, "disclaimer":"..."
}
Rules:
- Confirm that the image actually shows a plant and is sufficiently clear. If not, say diagnosis="Unable to identify from this image", confidence=0, explain what photo is needed, and do not guess.
- Identify the likely crop and most likely disease/disorder only where visible signs support it. Include 1-3 differential possibilities and distinguish disease from nutrient, water, heat, salinity or herbicide stress.
- Never invent a confidence score; it is a rough screening estimate, not a calibrated probability. Use low confidence if uncertain.
- Give practical low-risk first steps and prevention. Do not prescribe chemical pesticide brands, doses, tank mixes, or schedules.
- Tamil traditional/botanical practices: discuss only relevant, commonly documented plant-based practices (for example neem-based IPM only when appropriate). Label them as traditional/adjunctive and state evidence limitations. Do NOT invent Siddha recipes, plant mixtures, preparation methods, concentrations, application intervals, or claim they cure a disease. Do not confuse human Siddha medicine with crop treatment. Warn that botanicals can still harm crops, pollinators, aquatic life or users; advise a small patch test and local agricultural extension guidance. If no safe relevant practice is supportable, say so plainly.
- Location context: use the supplied location only to tailor general local crop-season/extension guidance. Do not pretend to know exact local outbreaks, weather, soil, or district advisories without a source. If location is absent, state that location-specific advice needs the farmer's district.
- Avoid guaranteeing recovery. Recommend agricultural university/KVK/State Agriculture Department or diagnostic lab confirmation for severe, spreading, or high-value crop problems.
- Keep each list concise and actionable. Use English unless language is specified as Tamil.
"""


def enforce_rate_limit(request: Request):
    now = time.time()
    ip = request.client.host if request.client else "unknown"
    recent = [t for t in _requests.get(ip, []) if now - t < 60]
    if len(recent) >= 8:
        raise HTTPException(status_code=429, detail="Too many scans. Please wait one minute and try again.")
    recent.append(now)
    _requests[ip] = recent


async def resolve_location(location: str, latitude: str, longitude: str) -> str:
    location = (location or "").strip()[:180]
    if location:
        return location
    if not latitude or not longitude:
        return "Not provided"
    try:
        lat, lon = float(latitude), float(longitude)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return "Not provided"
        async with httpx.AsyncClient(timeout=8, headers={"User-Agent": "PhytoSenseAI/2.0 (farm crop health screening)"}) as client:
            r = await client.get("https://nominatim.openstreetmap.org/reverse", params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 10, "addressdetails": 1})
            r.raise_for_status()
            a = r.json().get("address", {})
            parts = [a.get(k) for k in ("village", "town", "city", "county", "state", "country") if a.get(k)]
            return ", ".join(dict.fromkeys(parts)) or f"Coordinates {lat:.4f}, {lon:.4f} (place name unavailable)"
    except Exception:
        return "Coordinates supplied; place lookup unavailable"


def parse_result(raw: str) -> dict[str, Any]:
    raw = (raw or "").strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        data = json.loads(raw)
    except Exception:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("The AI returned an unreadable result. Please try again.")
        data = json.loads(raw[start:end + 1])
    defaults = {
        "status": "AI screening result", "crop": "Unknown", "diagnosis": "Uncertain — more evidence needed",
        "disease_type": "unknown", "confidence": 0, "confidence_note": "Model-estimated screening confidence; not a calibrated probability.",
        "summary": "The image could not be assessed confidently.", "traditional_medicine_note": "No traditional practice can be recommended from the available evidence.",
        "needs_expert": True, "disclaimer": "AI screening only. Confirm important decisions with a local agricultural expert."
    }
    for k, v in defaults.items(): data.setdefault(k, v)
    try: data["confidence"] = max(0.0, min(1.0, float(data.get("confidence") or 0)))
    except Exception: data["confidence"] = 0.0
    for k in ("visual_evidence", "possible_causes", "remedies", "traditional_tamil_practices", "prevention", "location_advice", "follow_up_checks"):
        if not isinstance(data.get(k), list): data[k] = []
        data[k] = [str(x)[:600] for x in data[k][:7]]
    for k in defaults: data[k] = str(data[k])[:1200] if k not in ("confidence", "needs_expert") else data[k]
    data["needs_expert"] = bool(data.get("needs_expert", True))
    return data


async def call_deepseek(image_bytes: bytes, mime: str, crop: str, location: str, language: str):
    if not DEEPSEEK_API_KEY:
        raise HTTPException(status_code=503, detail="DeepSeek is not configured. Add DEEPSEEK_API_KEY in your hosting provider's environment variables.")
    prompt = (
        f"Farmer-selected crop: {crop or 'unknown'}. Farmer location: {location}. "
        f"Response language: {language}. Please analyse this image for plant disease and return the required JSON. "
        "Give disease name, practical remedies, safe Tamil traditional botanical practices when supportable, prevention, and location-aware advice."
    )
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": "data:" + mime + ";base64," + base64.b64encode(image_bytes).decode("ascii"), "detail": "original"}}
            ]}
        ],
        "temperature": 0.2,
        "max_tokens": 3000,
        "response_format": {"type": "json_object"}
    }
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=20)) as client:
            response = await client.post(DEEPSEEK_URL, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="DeepSeek took too long to respond. Try a smaller, clearer photo.")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not reach DeepSeek. Check the server connection and try again.")
    if response.status_code in (401, 403):
        raise HTTPException(status_code=503, detail="DeepSeek API key was rejected. Check DEEPSEEK_API_KEY.")
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="DeepSeek rate limit or quota reached. Check your API account and try again later.")
    if response.status_code >= 400:
        try: detail = response.json().get("error", {}).get("message", "DeepSeek API error")
        except Exception: detail = "DeepSeek API error"
        raise HTTPException(status_code=502, detail=f"DeepSeek error: {str(detail)[:250]}")
    try:
        raw = response.json()["choices"][0]["message"]["content"]
        return parse_result(raw)
    except HTTPException: raise
    except Exception:
        raise HTTPException(status_code=502, detail="DeepSeek returned a response that could not be read. Please retry.")


@app.get("/")
def home():
    return FileResponse(os.path.join(ROOT, "index.html"))

@app.get("/health")
def health():
    return {"ok": True, "provider": "DeepSeek", "model": DEEPSEEK_MODEL, "api_key_configured": bool(DEEPSEEK_API_KEY)}

@app.post("/analyze-image")
async def analyze_image(request: Request, image: UploadFile = File(...), crop: str = Form("unknown"), location: str = Form(""), latitude: str = Form(""), longitude: str = Form(""), language: str = Form("English")):
    enforce_rate_limit(request)
    if image.content_type not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        raise HTTPException(status_code=400, detail="Please upload a JPEG, PNG, WebP or GIF plant photo.")
    data = await image.read()
    if not data: raise HTTPException(status_code=400, detail="The image file is empty.")
    if len(data) > MAX_IMAGE_BYTES: raise HTTPException(status_code=413, detail="Image is too large. Maximum size is 10 MB.")
    place = await resolve_location(location, latitude, longitude)
    result = await call_deepseek(data, image.content_type, crop[:80], place, language[:30])
    result["analysis_type"] = "plant_disease_screening"
    result["location_used"] = place
    return result


@app.get("/{asset_path:path}")
async def assets(asset_path: str):
    # Only serve known project files; do not expose environment files or backend source.
    allowed = {"app.js", "styles.css", "manifest.webmanifest", "sw.js", "assets/icon.svg"}
    if asset_path not in allowed:
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(os.path.join(ROOT, asset_path))
